/** 하단 독 — 어느 주차 자료가 이 수업에 있고 지금 무엇을 보고 있는지.
 *
 * transform **밖**에 있다. 안에 두면 줌할 때 UI가 함께 커져서, 슬라이드를 키워
 * 보려던 조작이 버튼까지 키운다.
 *
 * "크로스위크가 뒤지는 중인 주차를 켠다"는 표시는 **뺐다.** 서버 응답에 어느
 * 주차를 뒤졌는지가 실려 오지 않아서 채울 값이 없었고, 호출부가 빈 배열을
 * 넘겨 그 분기가 한 번도 참이 되지 않았다. 채울 수 없는 것을 남겨두면 다음
 * 사람이 동작하는 줄 안다. 서버가 그 값을 싣게 되면 그때 되살린다.
 */
export default function BottomDock({
  weeks, week, onWeekChange, pageCount, page, onPageChange, uploading, onUpload, onFitView,
}) {
  return (
    <div className="dock">
      <span className="overline">수업자료</span>

      <div className="dock-weeks" role="group" aria-label="주차 고르기">
        {weeks.map((number) => (
          <button
            key={number}
            type="button"
            className={`dock-week${number === week ? " is-current" : ""}`}
            aria-pressed={number === week}
            onClick={() => onWeekChange(number)}
          >
            {number}주차
          </button>
        ))}
        {weeks.length === 0 && <span className="caption">아직 올린 자료가 없어요</span>}
      </div>

      {/* 슬라이드가 열릴 때 무대에 꽉 맞으므로, 한 번 확대하면 종이가 화면보다
          커진다 — 예전(zoom 0.8 시작)에는 없던 상황이라 돌아올 자리가 필요하다.
          팬·줌은 손에 남기고 복구만 버튼으로 준다: 자동으로 되돌리면 확대해서
          읽던 중에 화면이 튄다. */}
      {pageCount > 0 && (
        <button type="button" className="btn btn-sm dock-fit" onClick={onFitView}>
          화면 맞추기
        </button>
      )}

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
