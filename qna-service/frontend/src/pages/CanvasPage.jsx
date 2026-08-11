/** 복습 화면 — 한 주차 전 페이지를 격자로 펼쳐 놓고, 쪽을 누르면 그 쪽에서
 *  나온 질문이 아래로 펼쳐진다.
 *
 * **읽기 전용이다.** 질문은 수업 모드에서만 하고 여기는 쌓인 것을 되짚는 자리다.
 *
 * 팬·줌 무대를 버리고 평범한 세로 스크롤로 돌아왔다. 무대는 슬라이드 **한 장**을
 * 놓고 돌려 보라고 만든 것인데 내용이 34쪽짜리 세로 문서가 되면서 손이 기대하는
 * 것과 어긋났다 — 휠이 확대에 잡혀 아래로 못 내려가고, 좌우로도 자유로워 지금
 * 몇 쪽인지 감각을 잃었다. 스크롤은 그 셋을 한 번에 없앤다.
 *
 * 줌 아웃으로 밀도를 보던 것은 격자가 대신한다. 오히려 낫다 — 줌 아웃은
 * 슬라이드를 읽을 수 없게 만드는데, 격자는 쪽마다 건수 배지를 달고도 읽힌다.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";

import { api } from "../api";
import Nav from "../Nav";
import AnswerSources from "./AnswerSources";
import { groupQuestionsByPage } from "./reviewCards";
import { fetchSeniorQuestions } from "./seniorArchive";
import SlideBoard from "./SlideBoard";
import { pathWithWeek, weekFromSearch } from "./weekParam";
import "./canvas.css";

const WEEKS = Array.from({ length: 16 }, (_, i) => i + 1);

/** 한 줄에 몇 쪽. 배율 슬라이더 대신 이걸 고른다 — 격자에서 "크게 보기"는 곧
 *  "한 줄에 적게"이고, 열 수가 정해져 있어야 펼침 줄을 어디 끼울지 셀 수 있다. */
const SIZES = [
  { key: "small", label: "작게", columns: 6 },
  { key: "medium", label: "보통", columns: 4 },
  { key: "large", label: "크게", columns: 2 },
];
const GRID_GAP = 16;
/** 실제 비율이 오기 전 자리를 잡아 둘 값(16:9). 요즘 강의 PPT의 대다수다. */
const FALLBACK_ASPECT = 9 / 16;
/** 이만큼 넘게 끌었으면 누른 것이 아니라 끈 것이다. */
const DRAG_SLOP = 5;

export default function CanvasPage() {
  const { id } = useParams();
  const [params, setParams] = useSearchParams();
  const week = weekFromSearch(`?${params}`) ?? 1;
  const setWeek = (next) => setParams({ week: String(next) }, { replace: true });

  const [offering, setOffering] = useState(null);
  const [weeks, setWeeks] = useState([]);
  const [material, setMaterial] = useState(null);
  const [mine, setMine] = useState([]);
  const [seniors, setSeniors] = useState([]);
  const [size, setSize] = useState(SIZES[1]);
  const [aspect, setAspect] = useState(0);
  const [openPage, setOpenPage] = useState(null);
  const [error, setError] = useState("");

  const scrollRef = useRef(null);
  const [gridWidth, gridRef] = useMeasuredWidth();

  const pageCount = material?.page_count ?? 0;
  const cellWidth = gridWidth > 0
    ? Math.floor((gridWidth - GRID_GAP * (size.columns - 1)) / size.columns)
    : 0;
  const cellHeight = Math.round(cellWidth * (aspect || FALLBACK_ASPECT));

  useEffect(() => {
    api("GET", "/classes/mine")
      .then((rows) => setOffering(rows.find((c) => String(c.id) === id) ?? null))
      .catch(() => {});
    if (weekFromSearch(`?${params}`) === null) {
      api("GET", "/semester/current").then((s) => setWeek(s.week)).catch(() => {});
    }
    api("GET", `/classes/${id}/materials`)
      .then((rows) => setWeeks((rows ?? []).map((row) => row.week).sort((a, b) => a - b)))
      .catch(() => setWeeks([]));
  }, [id]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    let ignore = false;
    setOpenPage(null);
    setError("");
    api("GET", `/classes/${id}/materials/${week}`)
      .then((m) => { if (!ignore) setMaterial(m); })
      .catch(() => { if (!ignore) setMaterial(null); });
    // 주차로 좁혀 부른다. 좁히지 않으면 페이지네이션 20건에 옛 질문이 묻힌다.
    api("GET", `/classes/${id}/questions?week=${week}`)
      .then((page) => { if (!ignore) setMine(page?.results ?? []); })
      .catch(() => { if (!ignore) setMine([]); });
    fetchSeniorQuestions(api, id, week)
      .then((rows) => { if (!ignore) setSeniors(rows); })
      .catch(() => { if (!ignore) setSeniors([]); });
    return () => { ignore = true; };
  }, [id, week]);

  const { byPage, unplaced, unplacedSeniors } = useMemo(
    () => groupQuestionsByPage({ mine, seniors, week }), [mine, seniors, week]);

  const pages = Array.from({ length: pageCount }, (_, i) => i + 1);

  /** 펼침 줄을 어느 칸 뒤에 끼울까.
   *
   * 격자는 왼쪽에서 오른쪽으로 채우다 줄을 바꾸므로, 고른 쪽이 속한 **줄의 끝**
   * 뒤에 끼워야 그 줄 바로 아래에 펼쳐진다. 칸 바로 뒤에 넣으면 줄 가운데가
   * 갈라져 나머지 칸이 다음 줄로 밀린다.
   */
  const detailOrder = openPage
    ? Math.min(Math.ceil(openPage / size.columns) * size.columns, pageCount) * 2 + 1
    : null;

  return (
    <div className="canvas-shell">
      <Nav />
      <div className="canvas-page">
        <div className="classbar">
          <Link to="/" className="classbar-back" aria-label="내 수업으로">‹</Link>
          <span className="classbar-name">{offering?.name ?? "수업"}</span>
          {offering && (
            <>
              <span className="chip">{offering.section}분반</span>
              <span className="chip">{offering.professor}</span>
              <span className="caption classbar-when">{offering.schedule}</span>
            </>
          )}
          <span className="classbar-gap" />
          <label className="classbar-week">
            <span className="sr-only">주차</span>
            <select value={week} onChange={(e) => setWeek(Number(e.target.value))}>
              {WEEKS.map((w) => (
                <option key={w} value={w}>
                  {w}주차{weeks.includes(w) ? "" : " (자료 없음)"}
                </option>
              ))}
            </select>
          </label>
          <div className="size-pick" role="group" aria-label="쪽 크기">
            {SIZES.map((option) => (
              <button key={option.key} type="button"
                      className={`size-pick-btn${option.key === size.key ? " is-current" : ""}`}
                      aria-pressed={option.key === size.key}
                      onClick={() => setSize(option)}>{option.label}</button>
            ))}
          </div>
          {/* 보던 주차를 들고 건너간다 — 5주차를 보다 넘어가 다시 5주차를 고르게
              하지 않는다. */}
          <Link to={pathWithWeek(`/class/${id}`, week)}
                className="classbar-link">수업 모드 ›</Link>
        </div>

        {error && <p className="error canvas-error">{error}</p>}

        <DragScroll boxRef={scrollRef} className="review-scroll">
          {pageCount > 0 && material?.has_file ? (
              <div ref={gridRef} className="review-grid"
                   style={{ gridTemplateColumns: `repeat(${size.columns}, minmax(0, 1fr))` }}>
                {pages.map((number) => (
                  <PageCell
                    key={number}
                    number={number}
                    order={number * 2}
                    fileUrl={material.file_url}
                    width={cellWidth}
                    height={cellHeight}
                    cards={byPage[number]}
                    open={openPage === number}
                    scrollRef={scrollRef}
                    onOpen={() => setOpenPage((prev) => (prev === number ? null : number))}
                    onAspect={setAspect}
                    onError={() => setError("자료를 불러오지 못했어요.")}
                  />
                ))}

                {openPage && (
                  <PageDetail
                    page={openPage}
                    cards={byPage[openPage]}
                    order={detailOrder}
                    onClose={() => setOpenPage(null)}
                  />
                )}
              </div>
          ) : (
            <div className="canvas-empty card card-pad">
              <p>{week}주차 강의자료가 아직 없어요.</p>
              <p className="caption">
                자료는 수업 모드에서 올립니다. 여기는 쌓인 것을 되짚는 화면이에요.
              </p>
              <Link to={pathWithWeek(`/class/${id}`, week)} className="btn btn-sm">
                수업 모드로 가기
              </Link>
            </div>
          )}
            {unplaced.length > 0 && (
              <section className="review-unplaced">
                <span className="overline">자리를 못 찾은 질문 {unplaced.length}건</span>
                {/* 근거가 없거나 다른 주차를 근거로 답한 내 질문들이다. 버리면
                    물어본 적 있는 질문이 사라져 자기가 안 물어봤다고 믿는다. */}
                <ul className="list">
                  {unplaced.map((question) => (
                    <li key={question.id} className="list-item">
                      <p className="q">{question.content}</p>
                      {question.answer && <p className="caption">{question.answer}</p>}
                    </li>
                  ))}
                </ul>
              </section>
            )}

            {/* 선배가 물었지만 이 자료의 어느 쪽인지 못 찾은 것들.
                버리지 않는다 — 막아야 하는 것은 "다른 PDF의 쪽 번호를 내
                슬라이드에 붙이는 일"이고, 쪽 없이 목록으로 두는 것은 그 실패가
                아니다. 아무 쪽도 주장하지 않는다.

                대신 **모른다는 사실을 적는다.** 적지 않으면 학생은 이것을
                "이 자료 어딘가"로 읽고, 그것이 곧 우리가 막으려던 오해다.
                이 목록은 복습 화면에만 있다: 수업 화면에 같은 것을 두면 그게
                폐기한 주차 토글이다. */}
            {unplacedSeniors.length > 0 && (
              <section className="review-unplaced review-unplaced-senior">
                <span className="overline">
                  선배 질문 {unplacedSeniors.length}건 · 자료의 어느 쪽인지 못 찾았어요
                </span>
                <p className="caption">
                  선배와 지금 자료가 다른 판일 수 있어요. 쪽을 짐작해 붙이지 않고
                  목록으로만 둡니다.
                </p>
                <div className="review-detail-cards">
                  {unplacedSeniors.map((question) => (
                    <article key={question.id} className="review-card review-card-senior">
                      <div className="review-card-head">
                        <span className="review-card-q">{question.content}</span>
                        <span className="review-card-who">
                          선배 · {question.semester ?? "지난 학기"}
                        </span>
                      </div>
                      {question.answer && (
                        <div className="review-card-body">
                          <p className="review-card-a">{question.answer}</p>
                        </div>
                      )}
                    </article>
                  ))}
                </div>
              </section>
            )}
        </DragScroll>
      </div>
    </div>
  );
}

/** element의 폭을 잰다. **콜백 ref**여야 한다.
 *
 * useRef + mount effect로 짰다가 조용히 안 되는 것을 테스트가 잡았다: 격자는
 * 자료가 도착한 **뒤에** 생기는데 effect는 마운트 때 한 번만 돌아 ref가 아직
 * null이었고, 그대로 빠져나가 관찰자를 영영 안 붙였다. 폭이 0으로 남으면 칸
 * 폭도 0이라 슬라이드가 한 장도 안 그려진다.
 *
 * 콜백 ref는 node가 **실제로 붙는 순간** 불린다 — 언제 생기든 그때 잰다.
 */
function useMeasuredWidth() {
  const [width, setWidth] = useState(0);
  const observerRef = useRef(null);

  const ref = useCallback((node) => {
    observerRef.current?.disconnect();
    observerRef.current = null;
    if (!node) return;
    const report = () => setWidth(node.clientWidth);
    report();
    if (typeof ResizeObserver === "undefined") return;
    observerRef.current = new ResizeObserver(report);
    observerRef.current.observe(node);
  }, []);

  return [width, ref];
}

/** 끌어서 굴리는 스크롤 통.
 *
 * 예전 무대는 배경에서만 끌 수 있었고, 그마저 내용 층이 덮은 자리에서는 안 먹었다
 * (target이 무대 자신인지 보고 걸렀는데, .canvas-world가 내용 크기만큼 무대를
 * 덮고 있어 눈에 배경인 틈이 실제로는 world였다). 여기서는 **어디를 끌든** 굴린다
 * — 읽기 전용이라 슬라이드 위에서 따로 할 일이 없기 때문이다.
 *
 * 끌고 나서 손을 떼면 클릭이 함께 일어나 쪽이 펼쳐진다. 움직인 거리를 재서
 * 문턱을 넘었으면 그 클릭을 삼킨다.
 */
function DragScroll({ className, boxRef, children }) {
  const dragRef = useRef(null);
  const movedRef = useRef(false);

  const onPointerDown = (event) => {
    if (!event.isPrimary || event.button !== 0) return;
    dragRef.current = {
      x: event.clientX, y: event.clientY,
      left: boxRef.current.scrollLeft, top: boxRef.current.scrollTop,
    };
    movedRef.current = false;
  };

  const onPointerMove = (event) => {
    const from = dragRef.current;
    if (!from) return;
    const dx = event.clientX - from.x;
    const dy = event.clientY - from.y;
    if (Math.abs(dx) > DRAG_SLOP || Math.abs(dy) > DRAG_SLOP) {
      if (!movedRef.current) {
        movedRef.current = true;
        // 포인터를 잡는 것은 **문턱을 넘은 뒤**다. 누르자마자 잡으면 셀 위에서
        // 그냥 누른 것도 캡처에 걸려 클릭이 안 간다.
        boxRef.current.setPointerCapture?.(event.pointerId);
      }
      boxRef.current.scrollLeft = from.left - dx;
      boxRef.current.scrollTop = from.top - dy;
    }
  };

  const endDrag = (event) => {
    if (!dragRef.current) return;
    dragRef.current = null;
    boxRef.current?.releasePointerCapture?.(event.pointerId);
  };

  // 끈 뒤의 클릭은 펼치라는 뜻이 아니다.
  const onClickCapture = (event) => {
    if (!movedRef.current) return;
    movedRef.current = false;
    event.stopPropagation();
    event.preventDefault();
  };

  return (
    <div ref={boxRef} className={className}
         onPointerDown={onPointerDown} onPointerMove={onPointerMove}
         onPointerUp={endDrag} onPointerCancel={endDrag}
         onClickCapture={onClickCapture}>
      {children}
    </div>
  );
}

/** 격자 한 칸 — 슬라이드 하나와 그 쪽에서 나온 질문 수.
 *
 * 보이는 칸만 실제로 그린다. pdf.js는 페이지마다 캔버스를 만들어서, 34쪽을
 * 한꺼번에 그리면 브라우저가 메모리로 죽는다. 안 보이는 칸은 같은 크기의 빈
 * 종이가 자리를 잡으므로 격자가 처음부터 제 모양이다.
 */
function PageCell({ number, order, fileUrl, width, height, cards, open, scrollRef,
                    onOpen, onAspect, onError }) {
  const cellRef = useRef(null);
  // 1쪽은 처음부터 그린다 — 비율을 아는 길이 이것뿐이고, 늦추면 격자 전체가
  // 임시 비율로 한 번 그려졌다가 통째로 튄다.
  const [visible, setVisible] = useState(number === 1);

  useEffect(() => {
    const cell = cellRef.current;
    if (!cell || visible || typeof IntersectionObserver === "undefined") return undefined;
    const observer = new IntersectionObserver((entries) => {
      // 한 번 보이면 계속 그려 둔다. 되돌리면 오갈 때마다 다시 그려 깜빡이고,
      // 그 비용이 아끼려던 메모리보다 크다.
      if (entries.some((entry) => entry.isIntersecting)) setVisible(true);
    }, { root: scrollRef?.current ?? null, rootMargin: "300px" });
    observer.observe(cell);
    return () => observer.disconnect();
  }, [visible, scrollRef]);

  return (
    <button type="button" ref={cellRef} style={{ order }}
            className={`review-cell${open ? " is-open" : ""}`}
            aria-expanded={open}
            aria-label={`${number}쪽${cards?.total ? `, 질문 ${cards.total}건` : ""}`}
            onClick={onOpen}>
      <span className="review-cell-slide" style={{ height: height || undefined }}>
        {visible && width > 0 ? (
          <SlideBoard
            fileUrl={fileUrl}
            page={number}
            width={width}
            onReady={(ready) => {
              if (ready.viewport?.width > 0) {
                onAspect(ready.viewport.height / ready.viewport.width);
              }
            }}
            onError={onError}
          />
        ) : (
          <span className="review-cell-blank" aria-hidden="true" />
        )}
      </span>
      <span className="review-cell-foot">
        <span className="review-cell-num">{number}</span>
        {cards?.total > 0 && <span className="stream-count">{cards.total}건</span>}
      </span>
    </button>
  );
}

/** 고른 쪽의 질문들 — 격자 그 줄 아래에 전폭으로 펼쳐진다. */
function PageDetail({ page, cards, order, onClose }) {
  const list = cards?.cards ?? [];
  return (
    <section className="review-detail" style={{ order }}>
      <div className="review-detail-head">
        <span className="overline">{page}쪽에서 나온 질문 {cards?.total ?? 0}건</span>
        <button type="button" className="senior-sheet-close" onClick={onClose}>닫기 ✕</button>
      </div>
      {list.length === 0 ? (
        <p className="muted">이 쪽에는 아직 질문이 없어요.</p>
      ) : (
        <div className="review-detail-cards">
          {list.map((card) => (
            <article key={`${card.kind}-${card.id}`}
                     className={`review-card${card.kind === "senior" ? " review-card-senior" : ""}`}>
              <div className="review-card-head">
                <span className="review-card-q">{card.content}</span>
                <span className="review-card-who">
                  {card.kind === "senior" ? `선배 · ${card.semester ?? "지난 학기"}` : "나"}
                </span>
              </div>
              <div className="review-card-body">
                {card.answer
                  ? <p className="review-card-a">{card.answer}</p>
                  : <p className="muted">답변을 만들지 못했어요.</p>}
                <AnswerSources source={card.source} sources={card.sources} />
              </div>
            </article>
          ))}
          {cards?.hidden > 0 && (
            <p className="stream-more">외 {cards.hidden}건은 이 쪽 목록에서 접혀 있어요.</p>
          )}
        </div>
      )}
    </section>
  );
}
