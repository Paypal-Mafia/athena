/** 강의자료 뷰어 — 페이지 본문을 그리고, 답변의 근거 구간을 그 위에 칠한다.
 *
 * PDF를 그대로 그리지 않고 추출된 텍스트를 그린다. 좌표를 계산할 필요가 없어
 * 근거 하이라이트가 문자열 구간 문제로 단순해진다. spans는 서버가 읽는 사람
 * 본인의 자료에서 계산해 내려준 [시작, 끝] 목록이다.
 */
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

export default function MaterialViewer({ material, page, onPageChange, spans = [] }) {
  const pageCount = material.page_count;
  const text = material.pages[page] ?? "";

  return (
    <div className="viewer">
      <div className="viewer-page">
        {segments(text, spans).map((part, i) =>
          part.mark
            ? <mark key={i}>{part.text}</mark>
            : <span key={i}>{part.text}</span>)}
      </div>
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
