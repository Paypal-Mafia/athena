/** 캔버스 위의 슬라이드 한 장.
 *
 * MaterialViewer.jsx의 PdfPage는 캔버스 + 투명 텍스트 레이어 + <mark> + 상자
 * 레이어의 4층이다. 여기는 두 가지만 한다.
 *
 *   1. 캔버스에 페이지를 그린다
 *   2. textContent.items와 viewport를 onReady로 넘긴다 — 앵커 추출용
 *
 * **투명 텍스트 레이어를 만들지 않는다.** 앵커 추출에 필요한 것은 DOM이 아니라
 * 아이템 배열과 뷰포트라는 데이터뿐이다. 그 결과 --total-scale-factor 의존도,
 * 화면 좌표를 되읽는 코드도 이 경로에는 없다 — 줌에서 하이라이트 좌표가 어긋나던
 * 문제가 코드 자체로 사라진다.
 *
 * 대가: 슬라이드 위 텍스트를 드래그해 복사할 수 없다. 이 화면의 조작은
 * "가리켜서 묻기"이고 복사는 원래 흐름에 없으므로 받아들인다.
 */
import { useEffect, useRef, useState } from "react";

import loadPdfjs from "./pdfWorker";

export default function SlideBoard({ fileUrl, page, width, onReady, onError }) {
  const canvasRef = useRef(null);
  const pdfCacheRef = useRef({ url: null, promise: null });
  const [status, setStatus] = useState("loading"); // loading | ready

  useEffect(() => {
    let cancelled = false;
    setStatus("loading");

    (async () => {
      try {
        const pdfjsLib = await loadPdfjs();
        if (cancelled) return;

        if (pdfCacheRef.current.url !== fileUrl) {
          // pdf.js 6부터 getDocument는 문자열 URL을 받지 않는다 —
          // { url } / { data } / { range } 중 하나를 가진 객체여야 한다.
          pdfCacheRef.current = {
            url: fileUrl,
            promise: pdfjsLib.getDocument({ url: fileUrl }).promise,
          };
        }
        const pdf = await pdfCacheRef.current.promise;
        if (cancelled) return;

        const pdfPage = await pdf.getPage(page);
        if (cancelled) return;

        // 캔버스에서는 배율을 **폭 하나로** 정한다. 통 높이에 맞추던 fitScale의
        // 두 번째 축이 여기서는 의미가 없다 — 화면 밖으로 나간 부분은 팬으로 보면
        // 되고, 통에 맞추면 줌이 할 일을 배율이 미리 해버린다.
        const unscaled = pdfPage.getViewport({ scale: 1 });
        const viewport = pdfPage.getViewport({ scale: width / unscaled.width });

        const canvas = canvasRef.current;
        canvas.width = viewport.width;
        canvas.height = viewport.height;
        await pdfPage.render({ canvasContext: canvas.getContext("2d"), viewport }).promise;
        if (cancelled) return;

        const textContent = await pdfPage.getTextContent();
        if (cancelled) return;

        setStatus("ready");
        onReady({
          items: textContent.items.filter((item) => item.str !== undefined),
          // pdf.js viewport 객체를 통째로 넘기지 않는다. anchorText.js가 쓰는
          // 네 값만 넘겨야 그쪽이 pdf.js를 몰라도 되고, 테스트에서 가짜를 만들 수 있다.
          viewport: {
            transform: viewport.transform,
            scale: viewport.scale,
            width: viewport.width,
            height: viewport.height,
          },
        });
      } catch (err) {
        // 원인 없이 실패하면 진단이 불가능하다 — 콘솔에는 남긴다.
        console.error("캔버스 슬라이드 렌더 실패:", err);
        if (!cancelled) onError(err);
      }
    })();

    return () => { cancelled = true; };
    // onReady/onError는 매 렌더 새 함수라 참조로 비교하면 무한 루프가 된다.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fileUrl, page, width]);

  return (
    <div className="slide-board">
      {status === "loading" && <p className="muted slide-board-status">자료를 불러오는 중…</p>}
      <canvas ref={canvasRef} style={{ display: "block" }} />
    </div>
  );
}
