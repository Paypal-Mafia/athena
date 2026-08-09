// pdf.js는 파싱을 Worker 스레드에서 한다. CDN에서 워커 스크립트를 받아오면
// 배포 환경(외부 네트워크 접근 없음)에서 조용히 깨지므로, Vite의 `?url` import로
// node_modules에 이미 있는 워커 파일을 번들에 포함시켜 경로만 문자열로 받는다.
// (참고: https://vitejs.dev/guide/assets.html#explicit-url-imports)
//
// import()를 동적으로 하는 이유는 성능이 아니라 정확성이다: pdfjs-dist는
// 모듈을 불러오는 시점에 이미 DOMMatrix 등 브라우저 전용 전역을 참조한다.
// MaterialViewer는 has_file이 없는 자료(원본 PDF 미보관)에서도 쓰이고,
// 그런 화면을 그리는 다른 테스트(ClassQnaPage 등)는 pdfjs-dist를 모킹하지
// 않는다 — 최상단에서 정적으로 import하면 PDF를 전혀 쓰지 않는 화면까지도
// import 시점에 깨진다. 그래서 "실제로 PDF를 그려야 할 때"(PdfPage 이펙트
// 안, try/catch로 감싸진 곳)에만 불러오고, 실패하면 여느 로딩 실패처럼
// 텍스트 폴백으로 넘어가게 한다.
let cached = null;

export default function loadPdfjs() {
  cached ??= (async () => {
    const [pdfjsLib, { default: workerUrl }] = await Promise.all([
      import("pdfjs-dist"),
      import("pdfjs-dist/build/pdf.worker.min.mjs?url"),
    ]);
    pdfjsLib.GlobalWorkerOptions.workerSrc = workerUrl;
    return pdfjsLib;
  })();
  return cached;
}
