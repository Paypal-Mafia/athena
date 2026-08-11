/** 하단 독 — 어느 주차 자료가 이 수업에 있고 지금 무엇을 보고 있는지.
 *
 * transform **밖**에 있다. 안에 두면 줌할 때 UI가 함께 커져서, 슬라이드를 키워
 * 보려던 조작이 버튼까지 키운다.
 *
 * 크로스위크가 도는 동안 뒤진 주차를 켠다 — 에이전트가 일하는 것이 눈에 보여야
 * "다른 주차까지 찾아봤다"가 학생에게 전달된다.
 */
export default function BottomDock({
  weeks, week, onWeekChange, pageCount, page, onPageChange, searching, uploading, onUpload,
}) {
  return (
    <div className="dock">
      <span className="overline">수업자료</span>

      <div className="dock-weeks" role="group" aria-label="주차 고르기">
        {weeks.map((number) => (
          <button
            key={number}
            type="button"
            className={`dock-week${number === week ? " is-current" : ""}`
                       + (searching.includes(number) ? " is-searching" : "")}
            aria-pressed={number === week}
            onClick={() => onWeekChange(number)}
          >
            {number}주차
          </button>
        ))}
        {weeks.length === 0 && <span className="caption">아직 올린 자료가 없어요</span>}
      </div>

      {pageCount > 0 && (
        <div className="dock-pager">
          <button type="button" className="btn btn-sm" aria-label="이전 쪽"
                  disabled={page <= 1} onClick={() => onPageChange(page - 1)}>‹</button>
          <span className="caption">{page} / {pageCount}</span>
          <button type="button" className="btn btn-sm" aria-label="다음 쪽"
                  disabled={page >= pageCount} onClick={() => onPageChange(page + 1)}>›</button>
        </div>
      )}

      <label className="btn btn-sm dock-upload" htmlFor="dock-file">
        {uploading ? "읽는 중…" : "자료 올리기"}
      </label>
      <input id="dock-file" type="file" accept="application/pdf"
             className="dock-file" onChange={onUpload} disabled={uploading} />
    </div>
  );
}
