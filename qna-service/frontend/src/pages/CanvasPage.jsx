/** 복습 화면 — 한 주차 전 페이지를 세로로 이어 놓고, 각 쪽 옆에 그 쪽에서
 *  나온 질문을 세운다.
 *
 * **읽기 전용이다.** 슬라이드를 눌러 메모를 다는 조작은 없앴다. 질문은 수업용
 * 화면(/class/:id)에서만 하고, 여기는 쌓인 것을 되짚는 자리다. 그 결과 앵커
 * 추출·메모 상태기계·전송 실패 처리가 통째로 사라졌고, 슬라이드에 텍스트
 * 레이어가 필요 없어져 34쪽을 한 화면에 늘어놓는 일이 감당 가능해졌다.
 *
 * 카드가 쌓인 높이가 곧 그 쪽에서 막힌 사람 수다. 줌을 빼면 학기 어디에서
 * 질문이 몰렸는지가 한눈에 보인다 — 한 장씩 넘겨서는 볼 수 없던 것이다.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { api } from "../api";
import Nav from "../Nav";
import AnswerSources from "./AnswerSources";
import { canvasFit } from "./canvasGeometry";
import CanvasStage from "./CanvasStage";
import { groupQuestionsByPage } from "./reviewCards";
import { fetchSeniorQuestions } from "./seniorArchive";
import SlideBoard from "./SlideBoard";
import "./canvas.css";

const WEEKS = Array.from({ length: 16 }, (_, i) => i + 1);

/** 슬라이드 사이 간격과 카드 열의 폭(world 좌표). */
const ROW_GAP = 48;
const CARD_COLUMN = 260;
const CARD_GAP = 24;

export default function CanvasPage() {
  const { id } = useParams();
  const [offering, setOffering] = useState(null);
  const [week, setWeek] = useState(1);
  const [weeks, setWeeks] = useState([]);
  const [material, setMaterial] = useState(null);
  const [mine, setMine] = useState([]);
  const [seniors, setSeniors] = useState([]);
  const [stage, setStage] = useState({ width: 0, height: 0 });
  const [aspect, setAspect] = useState(0);
  const [view, setView] = useState(() =>
    canvasFit({ stageWidth: 0, stageHeight: 0, aspect: 0 }).view);
  // 펼쳐 놓은 카드. 한 번에 하나다 — 여럿이 열려 있으면 어느 답이 어느 질문의
  // 것인지 줄이 꼬인다.
  const [openCard, setOpenCard] = useState(null);
  const [error, setError] = useState("");

  const fit = canvasFit({ stageWidth: stage.width, stageHeight: stage.height, aspect });
  // 비율을 모를 때의 가정도 canvasFit이 들고 있다 — 여기서 다시 정하면 두 곳이
  // 어긋나 빈 종이와 실제 슬라이드의 높이가 달라지고, 그리는 순간 줄이 밀린다.
  const { slideWidth, slideHeight } = fit;
  const pageCount = material?.page_count ?? 0;

  useEffect(() => {
    setView(canvasFit({ stageWidth: stage.width, stageHeight: stage.height, aspect }).view);
  }, [stage.width, stage.height, aspect]);

  const measure = useCallback(({ width, height }) => {
    setStage((prev) => (prev.width === width && prev.height === height
      ? prev
      : { width, height }));
  }, []);

  useEffect(() => {
    api("GET", "/classes/mine")
      .then((rows) => setOffering(rows.find((c) => String(c.id) === id) ?? null))
      .catch(() => {});
    api("GET", "/semester/current").then((s) => setWeek(s.week)).catch(() => {});
    api("GET", `/classes/${id}/materials`)
      .then((rows) => setWeeks((rows ?? []).map((row) => row.week).sort((a, b) => a - b)))
      .catch(() => setWeeks([]));
  }, [id]);

  useEffect(() => {
    let ignore = false;
    setOpenCard(null);
    setError("");
    api("GET", `/classes/${id}/materials/${week}`)
      .then((m) => { if (!ignore) setMaterial(m); })
      .catch(() => { if (!ignore) setMaterial(null); });

    // 주차로 좁혀 부른다. 좁히지 않으면 페이지네이션 20건에 옛 질문이 묻혀
    // 이 주차의 절반만 그려진다.
    api("GET", `/classes/${id}/questions?week=${week}`)
      .then((page) => { if (!ignore) setMine(page?.results ?? []); })
      .catch(() => { if (!ignore) setMine([]); });

    fetchSeniorQuestions(api, id, week)
      .then((rows) => { if (!ignore) setSeniors(rows); })
      .catch(() => { if (!ignore) setSeniors([]); });

    return () => { ignore = true; };
  }, [id, week]);

  const { byPage, unplaced } = useMemo(
    () => groupQuestionsByPage({ mine, seniors, week }), [mine, seniors, week]);

  return (
    // .canvas-shell이 화면 높이를 나누는 유일한 자리다 — Nav까지 이 열 안에
    // 들어와야 무대가 빼기 없이 남은 것을 받는다.
    <div className="canvas-shell">
      <Nav />
      <div className="canvas-page">
        {/* 수업용 화면과 같은 머리띠를 쓴다. 하단 독은 없앴다 — 쪽 넘김이
            사라지면서 남는 것이 주차 하나뿐이라, 조작 하나만 든 띠를 화면
            아래에 따로 두는 것이 자리를 더 먹었다. */}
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
          <button type="button" className="btn btn-sm"
                  onClick={() => setView(fit.view)}>화면 맞추기</button>
          <Link to={`/class/${id}`} className="classbar-link">수업 모드 ›</Link>
        </div>

        {error && <p className="error canvas-error">{error}</p>}

        <CanvasStage view={view} onViewChange={setView} onMeasure={measure}
                     onBackgroundPointerDown={() => setOpenCard(null)}>
          {pageCount > 0 && material?.has_file ? (
            <div className="stream" style={{ width: slideWidth + CARD_GAP + CARD_COLUMN }}>
              {Array.from({ length: pageCount }, (_, i) => i + 1).map((number) => (
                <PageRow
                  key={number}
                  number={number}
                  fileUrl={material.file_url}
                  width={slideWidth}
                  height={slideHeight}
                  gap={ROW_GAP}
                  cards={byPage[number]}
                  openCard={openCard}
                  onOpenCard={setOpenCard}
                  onAspect={setAspect}
                  onError={() => setError("자료를 불러오지 못했어요.")}
                />
              ))}

              {unplaced.length > 0 && (
                <section className="stream-unplaced" style={{ width: slideWidth }}>
                  <span className="overline">자리를 못 찾은 질문 {unplaced.length}건</span>
                  {/* 근거가 없거나 다른 주차를 근거로 답한 내 질문들이다. 버리면
                      물어본 적 있는 질문이 사라져, 자기가 안 물어봤다고 믿는다. */}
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
            </div>
          ) : (
            <div className="canvas-empty card card-pad" style={{ width: 420 }}>
              <p>{week}주차 강의자료가 아직 없어요.</p>
              <p className="caption">
                자료는 수업 모드에서 올립니다. 여기는 쌓인 것을 되짚는 화면이에요.
              </p>
              <Link to={`/class/${id}`} className="btn btn-sm">수업 모드로 가기</Link>
            </div>
          )}
        </CanvasStage>
      </div>
    </div>
  );
}

/** 한 쪽 — 쪽 번호, 슬라이드, 그 쪽에서 나온 질문 카드.
 *
 * 보이는 쪽만 실제로 그린다. pdf.js는 페이지마다 캔버스를 만들어서, 34쪽을
 * 한꺼번에 그리면 브라우저가 메모리로 죽는다. 안 보이는 쪽은 같은 크기의 빈
 * 종이가 자리를 잡아 두므로 스크롤 길이는 처음부터 정확하다.
 */
function PageRow({ number, fileUrl, width, height, gap, cards, openCard, onOpenCard,
                   onAspect, onError }) {
  const rowRef = useRef(null);
  // 1쪽은 처음부터 그린다. 비율(aspect)을 아는 길이 이것뿐이라, 이걸 늦추면
  // 전체 배치가 임시 비율로 한 번 그려졌다가 통째로 튄다.
  const [visible, setVisible] = useState(number === 1);

  useEffect(() => {
    const row = rowRef.current;
    if (!row || visible || typeof IntersectionObserver === "undefined") return undefined;
    const observer = new IntersectionObserver((entries) => {
      // 한 번 보이면 계속 그려 둔다. 되돌리면 스크롤을 오갈 때마다 다시 그려
      // 화면이 깜빡이고, 그 비용이 아끼려던 메모리보다 크다.
      if (entries.some((entry) => entry.isIntersecting)) setVisible(true);
    }, { root: row.closest(".canvas-stage"), rootMargin: "400px" });
    observer.observe(row);
    return () => observer.disconnect();
  }, [visible]);

  return (
    <div className="stream-row" ref={rowRef} style={{ marginBottom: gap }}>
      <div className="stream-num">
        <span>{number}</span>
        {cards?.total > 0 && <span className="stream-count">{cards.total}건</span>}
      </div>

      <div className="stream-slide" style={{ width, height }}>
        {visible ? (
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
          <div className="stream-blank" aria-hidden="true" />
        )}
      </div>

      <div className="stream-cards" style={{ width: 260 }}>
        {(cards?.cards ?? []).map((card) => (
          <ReviewCard key={`${card.kind}-${card.id}`} card={card}
                      open={openCard === `${card.kind}-${card.id}`}
                      onToggle={() => onOpenCard(
                        openCard === `${card.kind}-${card.id}`
                          ? null
                          : `${card.kind}-${card.id}`)} />
        ))}
        {cards?.hidden > 0 && (
          <span className="stream-more">외 {cards.hidden}건</span>
        )}
      </div>
    </div>
  );
}

/** 질문 카드. 접힌 채로 서고, 누르면 답이 펼쳐진다.
 *
 * 답까지 늘 펼쳐 두면 한 쪽이 카드로 뒤덮여, 무엇이 몰렸는지 보려던 이 화면의
 * 목적이 사라진다. 접힌 상태에서 읽히는 것은 **무엇을 물었나**뿐이고, 그것만으로
 * "여기서 나도 막혔던가"를 판단할 수 있다.
 */
function ReviewCard({ card, open, onToggle }) {
  const senior = card.kind === "senior";
  return (
    <div className={`review-card${senior ? " review-card-senior" : ""}`}>
      <button type="button" className="review-card-head" onClick={onToggle}
              aria-expanded={open}>
        <span className="review-card-q">{card.content}</span>
        <span className="review-card-who">
          {senior ? `선배 · ${card.semester ?? "지난 학기"}` : "나"}
        </span>
      </button>
      {open && (
        <div className="review-card-body">
          {card.answer
            ? <p className="review-card-a">{card.answer}</p>
            : <p className="muted">답변을 만들지 못했어요.</p>}
          <AnswerSources source={card.source} sources={card.sources} />
        </div>
      )}
    </div>
  );
}
