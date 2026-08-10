/** 강의자료 뷰어 — 실제 PDF 페이지를 그리고, 답변의 근거 구간을 그 위에 칠한다.
 *
 * 백엔드가 이제 PDF 원본을 보관한다(has_file/file_url, pdf-backend-report.md).
 * material.has_file이 true면 pdf.js로 원본 페이지를 캔버스에 그리고, 그 위에
 * 투명한 텍스트 레이어를 얹어 근거 인용문이 걸리는 부분에 <mark>를 씌운다.
 *
 * has_file이 false이거나(원본 없이 텍스트만 있는 옛 자료) PDF 로딩이
 * 실패하면 예전 방식 — 추출된 텍스트를 그대로 그리고 문자 구간(spans)으로
 * 하이라이트하는 방식 — 으로 되돌아간다. spans는 서버가 material.pages[page]
 * 기준으로 계산해 내려주는 [시작, 끝] 목록이라, 그 텍스트 위에서는 슬라이스만
 * 하면 되므로 여전히 가장 단순하고 정확하다.
 *
 * PDF 경로에서는 이야기가 다르다: pdf.js가 뽑는 텍스트는 서버가 pypdf로 뽑은
 * material.pages[page]와 추출기가 달라 띄어쓰기·조각 경계가 다르게 깨진다.
 * 그래서 spans로 얻은 인용문 문자열(material.pages[page].slice(start, end))을
 * materialEvidence.js의 공백 무시 매칭으로 다시 찾는다. 자세한 알고리즘은
 * qna-service/qna/services/material.py의 locate_evidence와 그 문서화를 보라 —
 * 이 파일의 로직은 그것을 텍스트 레이어 아이템 배열 위에서 그대로 반복한다.
 */
import { useEffect, useRef, useState } from "react";

import { groupEvidenceByItem } from "./materialEvidence";
import loadPdfjs from "./pdfWorker";
import { fitScale, mergeRects } from "./viewerLayout";
import "./materialViewer.css";

function segments(text, spans) {
  const ordered = [...spans].sort((a, b) => a[0] - b[0]);
  const out = [];
  let at = 0;
  for (const [start, end] of ordered) {
    if (start > at) out.push({ text: text.slice(at, start), mark: false });
    out.push({ text: text.slice(start, end), mark: true });
    at = end;
  }
  if (at < text.length) out.push({ text: text.slice(at), mark: false });
  return out;
}

// 렌더된 텍스트 레이어의 아이템 span(div) 하나에 부분 강조를 입힌다.
// pdf.js가 이미 위치·글꼴을 style 속성에 박아 둔 채로 만들어 준 div이므로,
// 그 div는 그대로 두고 자식(텍스트 노드/mark)만 다시 채운다.
function paintItemHighlight(div, ranges) {
  const str = div.textContent;
  div.innerHTML = "";
  for (const part of segments(str, ranges)) {
    if (!part.text) continue;
    if (part.mark) {
      const mark = document.createElement("mark");
      mark.textContent = part.text;
      div.append(mark);
    } else {
      div.append(document.createTextNode(part.text));
    }
  }
}

/** 칠해진 <mark>들의 화면 위치를 읽어 캔버스 위에 상자로 다시 그린다.
 *
 * 왜 상자인가: pdf.js는 한 문장을 여러 아이템으로 쪼개 각각 절대배치하고, 우리는
 * 아이템마다 따로 칠한다. 그래서 한 문장의 근거가 "끊긴 노란 덩어리와 빈 틈"으로
 * 보였다. 같은 줄에서 이어지는 사각형을 합쳐 한 번에 그으면 사람이 형광펜을 그은
 * 모양이 된다.
 *
 * 왜 <mark>를 그대로 두는가: 무엇을 칠할지는 여전히 materialEvidence.js가 정하고,
 * 이 함수는 이미 정해진 것을 다시 그리기만 한다. 근거를 찾는 경로에 손대지 않으므로
 * 성립률과 무관하고, 상자를 하나도 못 그린 환경(레이아웃이 없는 jsdom, 폰트 로딩 전)
 * 에서는 mark 배경이 그대로 남아 근거가 화면에서 사라지지 않는다.
 *
 * 그린 상자 수를 돌려준다. 0이면 예전 방식(mark 배경)이 그대로 보인다.
 */
function paintHighlightBoxes(textLayerDiv, boxLayerDiv) {
  boxLayerDiv.innerHTML = "";
  const origin = boxLayerDiv.getBoundingClientRect();
  const rects = [];
  for (const mark of textLayerDiv.querySelectorAll("mark")) {
    for (const rect of mark.getClientRects()) {
      rects.push({
        left: rect.left - origin.left,
        top: rect.top - origin.top,
        width: rect.width,
        height: rect.height,
      });
    }
  }

  // 상자를 채우지 않고 테두리만 두르게 되면서 여백이 전보다 중요해졌다. 전역
  // box-sizing이 border-box라 2px 테두리가 이 폭 **안쪽**을 먹는다 — 예전 값(2)
  // 그대로면 테두리가 글자 획에 그대로 얹혀 글자를 지운다. 5로 넓혀야 테두리와
  // 글자 사이에 3px이 남아 "감싼" 모양이 된다.
  const PAD = 5;
  for (const box of mergeRects(rects)) {
    const div = document.createElement("div");
    div.className = "pdf-highlight-box";
    div.style.left = `${box.left - PAD}px`;
    div.style.top = `${box.top - PAD}px`;
    div.style.width = `${box.width + PAD * 2}px`;
    div.style.height = `${box.height + PAD * 2}px`;
    boxLayerDiv.append(div);
  }

  const drawn = boxLayerDiv.childElementCount;
  textLayerDiv.classList.toggle("boxed", drawn > 0);
  return drawn;
}

// 실제 PDF 페이지를 캔버스에 그리고, 그 위에 근거 하이라이트가 입혀진 투명
// 텍스트 레이어를 얹는다. jsdom은 canvas 래스터화를 못 하므로 테스트에서는
// pdfWorker(=pdfjsLib)를 통째로 모킹한다 — 여기 로직 자체는 실제 렌더 여부와
// 무관하게(모킹된 promise만으로도) 끝까지 실행된다.
function PdfPage({ fileUrl, page, quotes, onError }) {
  const containerRef = useRef(null);
  const canvasRef = useRef(null);
  const textLayerRef = useRef(null);
  const boxLayerRef = useRef(null);
  const pdfCacheRef = useRef({ url: null, promise: null });
  const [status, setStatus] = useState("loading"); // loading | ready
  const [sizeTick, setSizeTick] = useState(0);
  // 구분자는 NUL이다. 인용문에 절대 나타나지 않아 서로 다른 인용문 묶음이
  // 같은 키로 뭉치는 일이 없다. 소스에 날바이트로 박으면 git이 이 파일을
  // 바이너리로 취급해 diff를 못 읽으므로 이스케이프로 적는다.
  const quotesKey = quotes.join("\u0000");

  // 통 크기가 바뀌면 배율이 바뀌고, 배율이 바뀌면 하이라이트 좌표가 함께 움직인다.
  // 예전에는 가로만 맞춰서 창을 줄여도 텍스트 레이어가 안 따라와 강조가 글자에서
  // 떨어졌다. 높이까지 보게 되면서 그 어긋남이 더 자주 생기므로 여기서 막는다.
  useEffect(() => {
    const box = containerRef.current;
    if (!box || typeof ResizeObserver === "undefined") return undefined;
    let last = { width: box.clientWidth, height: box.clientHeight };
    const observer = new ResizeObserver(() => {
      const now = { width: box.clientWidth, height: box.clientHeight };
      // 1px 미만의 떨림으로 PDF를 다시 그리면 화면이 튄다.
      if (Math.abs(now.width - last.width) < 1 && Math.abs(now.height - last.height) < 1) return;
      last = now;
      setSizeTick((tick) => tick + 1);
    });
    observer.observe(box);
    return () => observer.disconnect();
  }, []);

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

        // 한 장이 통째로 보여야 한다. 가로만 맞추면 4:3 슬라이드나 A4 세로가
        // 아래로 넘쳐 통 안에서 스크롤이 생긴다. 페이지 넘김은 원래 페이저 버튼이
        // 하는 일이라, 한 장 안에서 굴리는 조작은 없는 편이 맞다.
        const containerWidth = containerRef.current?.clientWidth || 760;
        const containerHeight = containerRef.current?.clientHeight || 0;
        const unscaled = pdfPage.getViewport({ scale: 1 });
        const scale = fitScale({
          containerWidth,
          containerHeight,
          pageWidth: unscaled.width,
          pageHeight: unscaled.height,
        });
        const viewport = pdfPage.getViewport({ scale });

        const canvas = canvasRef.current;
        canvas.width = viewport.width;
        canvas.height = viewport.height;
        const canvasContext = canvas.getContext("2d");
        await pdfPage.render({ canvasContext, viewport }).promise;
        if (cancelled) return;

        const textContent = await pdfPage.getTextContent();
        if (cancelled) return;
        const items = textContent.items.filter((item) => item.str !== undefined);
        const itemStrings = items.map((item) => item.str);

        const textLayerDiv = textLayerRef.current;
        textLayerDiv.innerHTML = "";
        // pdf.js는 글자 위치를 이 CSS 변수 기준으로 계산한다. 없으면 모든 글자가
        // 좌상단에 뭉쳐서 하이라이트가 엉뚱한 곳에 찍힌다.
        textLayerDiv.style.setProperty("--total-scale-factor", String(scale));
        const textLayer = new pdfjsLib.TextLayer({
          textContentSource: textContent,
          container: textLayerDiv,
          viewport,
        });
        await textLayer.render();
        if (cancelled) return;

        const byItem = groupEvidenceByItem(itemStrings, quotes);
        textLayer.textDivs.forEach((div, i) => {
          const ranges = byItem.get(i);
          if (ranges?.length) paintItemHighlight(div, ranges);
        });
        // 무엇을 칠할지는 위에서 이미 정해졌다. 아래는 그걸 상자로 다시 그릴 뿐이다.
        paintHighlightBoxes(textLayerDiv, boxLayerRef.current);

        // 근거가 페이지 아래쪽에 있으면, 페이지를 옮겨놓고도 화면에는 위쪽만
        // 보여 "하이라이트가 안 됐다"로 읽힌다. 첫 하이라이트를 시야로 끌어온다.
        scrollToFirstMark(textLayerDiv);

        setStatus("ready");
      } catch (err) {
        // 원인 없이 텍스트로 되돌아가면 진단이 불가능하다 — 콘솔에는 남긴다.
        console.error("강의자료 PDF 렌더 실패:", err);
        if (!cancelled) onError(err);
      }
    })();

    return () => {
      cancelled = true;
    };
    // quotes는 매 렌더 새 배열이라 참조로 비교하면 안 되므로 내용(quotesKey)만 본다.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fileUrl, page, quotesKey, sizeTick]);

  return (
    <div className="viewer-page viewer-page-pdf" ref={containerRef}>
      {status === "loading" && <p className="muted" style={{ padding: 16, margin: 0 }}>자료를 불러오는 중…</p>}
      {/* 캔버스에 width:100%를 주면 브라우저가 픽셀만 늘여, 높이 기준으로 잡은
          배율이 무시되고 텍스트 레이어 좌표와 어긋난다. 크기는 viewport가 정한다. */}
      <div className="pdf-stage" style={{ display: status === "loading" ? "none" : "block" }}>
        <canvas ref={canvasRef} style={{ display: "block" }} />
        <div ref={boxLayerRef} className="pdf-highlight-layer" />
        <div ref={textLayerRef} className="pdf-text-layer" />
      </div>
    </div>
  );
}

/** 근거의 첫 강조를 스크롤 컨테이너 안에서 시야로 끌어온다.
 *
 * scrollIntoView를 그대로 쓰면 페이지 전체가 함께 움직여 작업 공간이 흔들린다.
 * 그래서 강조와 컨테이너의 위치 차이만큼 컨테이너 안에서만 스크롤한다.
 */
function scrollToFirstMark(root) {
  const mark = root?.querySelector("mark");
  if (!mark) return;
  const box = root.closest(".viewer-page") ?? root;
  const top = mark.getBoundingClientRect().top - box.getBoundingClientRect().top;
  // 위쪽에 한 줄 정도 여유를 둔다 — 딱 붙으면 문맥이 안 보인다.
  box.scrollTo({ top: Math.max(box.scrollTop + top - 40, 0), behavior: "smooth" });
}

export default function MaterialViewer({ material, page, onPageChange, spans = [] }) {
  const pageCount = material.page_count;
  const text = material.pages[page] ?? "";
  const quotes = spans.map(([start, end]) => text.slice(start, end)).filter(Boolean);

  const [pdfFailed, setPdfFailed] = useState(false);
  const textPageRef = useRef(null);

  // 자료(파일)가 바뀌면 이전 실패 기록은 더 이상 의미가 없다.
  useEffect(() => {
    setPdfFailed(false);
  }, [material.file_url]);

  // 텍스트로 그릴 때도 근거를 시야로 끌어온다. PDF 경로와 같은 이유다 —
  // 페이지만 옮기면 "하이라이트가 안 됐다"로 읽힌다.
  // (spans는 매 렌더 새 배열이라 내용으로 비교한다.)
  const spansKey = JSON.stringify(spans);
  useEffect(() => {
    scrollToFirstMark(textPageRef.current);
  }, [spansKey, page]);

  const showPdf = Boolean(material.has_file && material.file_url) && !pdfFailed;

  return (
    <div className="viewer">
      {showPdf ? (
        <PdfPage
          key={material.file_url}
          fileUrl={material.file_url}
          page={page}
          quotes={quotes}
          onError={() => setPdfFailed(true)}
        />
      ) : (
        <>
          {material.has_file && pdfFailed && (
            <p className="muted">원본 PDF를 불러오지 못해 텍스트로 보여드려요.</p>
          )}
          <div className="viewer-page" ref={textPageRef}>
            {segments(text, spans).map((part, i) =>
              part.mark
                ? <mark key={i}>{part.text}</mark>
                : <span key={i}>{part.text}</span>)}
          </div>
        </>
      )}
      <div className="viewer-pager">
        <button type="button" className="btn btn-sm" aria-label="이전 페이지"
                disabled={page <= 1} onClick={() => onPageChange(page - 1)}>‹</button>
        <span className="caption">{`${page} / ${pageCount}`}</span>
        <button type="button" className="btn btn-sm" aria-label="다음 페이지"
                disabled={page >= pageCount} onClick={() => onPageChange(page + 1)}>›</button>
      </div>
    </div>
  );
}
