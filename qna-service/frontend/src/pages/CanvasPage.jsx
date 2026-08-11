/** 캔버스 작업공간 — 슬라이드 위의 한 지점을 가리키며 묻는다.
 *
 * 기존 /class/:id를 대체하지 않고 옆에 선다(스펙 결정 4). 캔버스가 서면 그때
 * 갈아끼운다 — 학술제 데모 직전이라 되돌릴 길을 남긴다.
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { api, ApiError, flattenErrors } from "../api";
import Nav from "../Nav";
import { anchorTextFor } from "./anchorText";
import BottomDock from "./BottomDock";
import { canvasFit } from "./canvasGeometry";
import CanvasStage from "./CanvasStage";
import MemoCard from "./MemoCard";
import SlideBoard from "./SlideBoard";
import { weekFromFilename } from "./materialWeek";
import "./canvas.css";

/** 슬라이드 폭·메모 자리·초기 뷰는 무대 크기가 정한다 — canvasGeometry.canvasFit.
 *
 * 예전에는 폭이 900 고정이고 뷰가 zoom 0.8로 열려, 1440px 화면에서 PDF가 720px로
 * 떴다(무대의 절반이 빈 회색). 고정값을 하나 지우는 대신 계산을 순수 함수로 빼는
 * 쪽을 택한 이유는, 폭을 바꾸면 **메모 자리가 함께 움직여야 하기 때문이다** —
 * 두 계산이 서로를 모르는 순간 카드가 슬라이드 안쪽에 떨어져 가리킨 줄을 덮는다.
 */
// 인출선이 카드 왼쪽 변에 닿는 높이. 0이면 모서리 꼭짓점에 꽂혀 선이 카드
// 테두리와 겹쳐 보인다.
const LEADER_DROP = 14;

let memoSeq = 0;
const nextMemoId = () => `memo-${(memoSeq += 1)}`;

export default function CanvasPage() {
  const { id } = useParams();
  const [offering, setOffering] = useState(null);
  const [week, setWeek] = useState(1);
  const [weeks, setWeeks] = useState([]);
  const [material, setMaterial] = useState(null);
  const [page, setPage] = useState(1);
  // 무대(.canvas-stage)의 크기. CanvasStage가 onMeasure로 준다. 레이아웃 전에는
  // 0이고, canvasFit이 그것을 "아직 못 쟀다"로 받아 예전 고정폭으로 접는다.
  const [stage, setStage] = useState({ width: 0, height: 0 });
  /** 슬라이드 한 장의 높이 ÷ 폭. SlideBoard의 onReady가 **렌더 뒤에** 준다.
   *
   * 그래서 폭 맞추기가 2-pass다: 첫 프레임은 폭 축만 보고 그리고(canvasFit이
   * aspect 0을 그렇게 접는다), onReady가 오면 높이 축까지 보고 다시 맞춘다.
   * 4:3 자료에서 첫 프레임이 무대보다 높게 잡혀 한 번 줄어드는 것이 대가다.
   * 없애려면 그리기 전에 page 1의 viewport만 미리 재야 한다 — SlideBoard에
   * 로딩 단계가 하나 늘어난다.
   */
  const [aspect, setAspect] = useState(0);
  const [view, setView] = useState(() =>
    canvasFit({ stageWidth: 0, stageHeight: 0, aspect: 0 }).view);
  const [memos, setMemos] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");

  // 슬라이드의 텍스트 아이템. 앵커 추출이 쓴다 — 상태로 두면 매번 다시 그린다.
  const slideRef = useRef({ items: [], viewport: null });
  const slideElRef = useRef(null);
  // 주차를 바꾸면 아래 effect가 자료를 다시 불러오면서 1쪽으로 되돌린다. 크로스위크
  // 근거로 갈 때는 그게 정확히 방해가 된다 — "3주차 12쪽"을 눌렀는데 3주차 1쪽이
  // 열린다(setWeek·setPage가 한 배치로 커밋된 뒤 effect가 뒤이어 돌며 덮는다).
  // 열어야 할 쪽을 여기 실어 보내면 effect가 그걸 존중한다.
  const pendingPageRef = useRef(null);

  const fit = canvasFit({ stageWidth: stage.width, stageHeight: stage.height, aspect });

  /** 무대 크기·자료 비율이 바뀌면 카메라를 다시 맞춘다.
   *
   * 쪽 넘김은 여기 없다 — 확대해서 읽던 중에 다음 쪽으로 가면 카메라가 튀어
   * 방금 보던 배율을 잃는다. 같은 문서 안에서는 카메라를 학생 손에 남긴다.
   */
  useEffect(() => {
    setView(canvasFit({ stageWidth: stage.width, stageHeight: stage.height, aspect }).view);
  }, [stage.width, stage.height, aspect]);

  /** 같은 크기를 다시 담지 않는다 — ResizeObserver가 소수점 떨림으로 통지할 때
   *  매번 새 객체를 넣으면 화면이 계속 다시 그려진다. */
  const measure = useCallback(({ width, height }) => {
    setStage((prev) => (prev.width === width && prev.height === height
      ? prev
      : { width, height }));
  }, []);

  useEffect(() => {
    api("GET", "/classes/mine")
      .then((mine) => setOffering(mine.find((c) => String(c.id) === id) ?? null))
      .catch(() => {});
    api("GET", "/semester/current").then((s) => setWeek(s.week)).catch(() => {});
    api("GET", `/classes/${id}/materials`)
      .then((rows) => setWeeks((rows ?? []).map((row) => row.week).sort((a, b) => a - b)))
      .catch(() => setWeeks([]));
  }, [id]);

  useEffect(() => {
    let ignore = false;
    // 평소에는 1쪽부터. 근거를 눌러 온 것이면 그 쪽을 연다.
    setPage(pendingPageRef.current ?? 1);
    // 쓰고 나면 반드시 비운다. 안 비우면 다음에 주차를 그냥 바꿀 때 옛 근거의
    // 쪽수가 되살아나 엉뚱한 쪽이 열린다.
    pendingPageRef.current = null;
    api("GET", `/classes/${id}/materials/${week}`)
      .then((m) => { if (!ignore) setMaterial(m); })
      .catch(() => { if (!ignore) setMaterial(null); });
    return () => { ignore = true; };
  }, [id, week]);

  /** 쪽·주차가 바뀌는 순간 앵커 원본을 비운다.
   *
   * SlideBoard가 다음 쪽을 다 그려 onReady를 부르기 전까지 slideRef는 **이전
   * 쪽의 items**를 들고 있다. 그 사이에 클릭하면 anchor.page는 새 쪽인데
   * anchor.text는 옛 쪽 문장이라, 서버가 엉뚱한 맥락을 받는다.
   * 비어 있으면 anchorTextFor를 부르지 않아 text가 빈 문자열이 되는데, 그것은
   * 정의된 동작이다(글자 없는 자리를 가리킨 것과 같다).
   */
  useEffect(() => {
    slideRef.current = { items: [], viewport: null };
  }, [week, page]);

  /** 슬라이드 위의 화면 좌표 → 페이지 정규화 좌표.
   *
   * canvasGeometry의 screenToWorld를 거치지 않는다. 클릭 좌표와 슬라이드
   * 사각형이 **둘 다 변환 후 화면 좌표**라, 그 비율은 배율·이동에 무관하게
   * 그대로 정규화 좌표가 된다. world를 거치면 같은 답을 더 돌아서 얻는다.
   */
  function pointAt(event) {
    const box = slideElRef.current?.getBoundingClientRect();
    if (!box || !(box.width > 0)) return { u: 0.5, v: 0.5 };
    return {
      u: (event.clientX - box.left) / box.width,
      v: (event.clientY - box.top) / box.height,
    };
  }

  function addMemo(event) {
    event.preventDefault();
    const at = pointAt(event);
    const { items, viewport } = slideRef.current;
    setMemos((prev) => [
      // 쓰다 만 메모는 하나만 있으면 된다. 두 개가 열려 있으면 어느 쪽에 쓰는지 모른다.
      ...prev.filter((memo) => memo.status !== "editing"),
      {
        id: nextMemoId(),
        status: "editing",
        content: "",
        anchor: {
          week, page, u: Math.min(1, Math.max(0, at.u)), v: Math.min(1, Math.max(0, at.v)),
          text: viewport ? anchorTextFor(items, viewport, at) : "",
          // 만든 순간의 카드 자리. 화면이 바뀌면 아래 렌더가 fit.memoOffsetU로
          // 다시 놓으므로 이 값은 기록용이다 — 창을 줄인 뒤에도 카드가 슬라이드
          // 밖에 남아야 한다.
          at: { u: fit.memoOffsetU, v: at.v },
        },
      },
    ]);
  }

  /** 안 쓴 메모는 남기지 않는다 — 클릭이 곧 생성이라 쓰레기가 금방 쌓인다. */
  const dropEmpty = () =>
    setMemos((prev) => prev.filter((memo) => memo.status !== "editing"));

  const patch = (memoId, changes) =>
    setMemos((prev) => prev.map((memo) =>
      (memo.id === memoId ? { ...memo, ...changes } : memo)));

  async function ask(memo, text) {
    patch(memo.id, { status: "sending", content: text, error: "" });
    try {
      const created = await api("POST", `/classes/${id}/questions`,
                                { content: text, week, anchor: memo.anchor });
      patch(memo.id, {
        status: "answered",
        answer: created.answer,
        evidence: created.evidence,
        source: created.source,
        sources: created.sources,
      });
    } catch (err) {
      patch(memo.id, {
        status: "failed",
        error: err instanceof ApiError ? flattenErrors(err.data) : "서버에 연결할 수 없어요.",
      });
    }
  }

  /** 근거 슬라이드로 데려간다. 칠하지 않고 가리킨다(스펙 결정 6). */
  function showSource(evidence) {
    if (evidence.week && evidence.week !== week) {
      // 다른 주차다. 여기서 setPage를 불러봐야 자료 로딩 effect의 setPage(1)에
      // 덮인다 — 열 쪽을 ref로 넘겨 그 effect가 직접 열게 한다.
      pendingPageRef.current = evidence.page;
      setWeek(evidence.week);
      return;
    }
    setPage(evidence.page);
  }

  async function upload(event) {
    const file = event.target.files?.[0];
    if (!file) return;
    setError("");
    setUploading(true);
    const target = weekFromFilename(file.name) ?? week;
    try {
      const form = new FormData();
      form.append("week", String(target));
      form.append("file", file);
      await api("POST", `/classes/${id}/materials`, form);
      setWeek(target);
      setMaterial(await api("GET", `/classes/${id}/materials/${target}`));
      setWeeks((prev) => (prev.includes(target) ? prev : [...prev, target].sort((a, b) => a - b)));
      setPage(1);
    } catch (err) {
      setError(err instanceof ApiError ? flattenErrors(err.data) : "자료를 올리지 못했어요.");
    } finally {
      setUploading(false);
      event.target.value = "";
    }
  }

  /** 지금 보고 있는 슬라이드에 꽂힌 메모만 그린다.
   *
   * 전부 그리면 5주차 1쪽에 꽂은 메모가 3주차 12쪽 슬라이드 위에 그대로 떠서,
   * 이 화면의 전제("메모는 꽂힌 자리에 있다")가 바로 무너진다. 쓰다 만 메모도
   * 같은 규칙을 따른다 — 예외를 두면 주차를 옮긴 뒤 남의 슬라이드 위에서
   * 질문을 쓰게 된다.
   */
  const visibleMemos = memos.filter(
    (memo) => memo.anchor.week === week && memo.anchor.page === page);

  /* 화면 높이를 여기서 한 번만 나눈다. 예전에는 무대가
     `height: calc(100vh - 112px)`로 스스로 잘랐는데, 112 = nav 48 + dock 64에
     `.canvas-head`(41px)가 빠져 있어 페이지가 늘 41px 스크롤됐다 — 자를 값을
     아는 곳과 높이를 가진 곳이 달랐기 때문이다. Nav까지 한 flex 열에 넣으면
     무대는 `flex: 1`로 남은 것을 받고, 더할 숫자가 없으니 틀릴 숫자도 없다. */
  return (
    <div className="canvas-shell">
      <Nav />
      <div className="canvas-page">
        <div className="canvas-head">
          <Link to="/" className="caption">← 내 수업</Link>
          <span className="canvas-title">{offering?.name ?? "수업"}</span>
          <Link to={`/class/${id}`} className="caption">목록으로 보기</Link>
        </div>
        {error && <p className="error canvas-error">{error}</p>}

        <CanvasStage
          view={view}
          onViewChange={setView}
          onBackgroundPointerDown={dropEmpty}
          onMeasure={measure}
        >
          {material?.has_file ? (
            <div
              ref={slideElRef}
              className="canvas-slide"
              style={{ width: fit.slideWidth }}
              onClick={addMemo}
              onContextMenu={addMemo}
            >
              <SlideBoard
                fileUrl={material.file_url}
                page={page}
                width={fit.slideWidth}
                onReady={(ready) => {
                  slideRef.current = ready;
                  // 비율을 여기서 처음 안다. 반영하지 않으면 16:9 자료를 4:3
                  // 좌표계로 재게 되어 v가 1에 가까운 메모가 슬라이드 아래로
                  // 170px쯤 벗어나고, 높이 축을 못 봐 4:3 자료가 무대를 넘친다.
                  // 폭이 아니라 **비율**을 담는 이유: 폭은 우리가 정한 값이라
                  // 되돌려 받을 필요가 없고, 비율만이 자료가 가진 사실이다.
                  const { width, height } = ready.viewport ?? {};
                  if (width > 0 && height > 0) setAspect(height / width);
                }}
                onError={() => setError("자료를 불러오지 못했어요.")}
              />
            </div>
          ) : (
            <div className="canvas-empty card card-pad" style={{ width: 420 }}>
              <p>{week}주차 강의자료를 올리면 슬라이드 위에 바로 물어볼 수 있어요.</p>
              <p className="caption">🔒 올린 자료는 본인만 봅니다. 공유되는 것은 질문과 답변뿐입니다.</p>
            </div>
          )}

          {/* 핀과 인출선. 학생이 **자기가 어디를 찍었는지** 볼 수 있어야 한다 —
              안 그리면 가리켜서 묻는다는 이 화면의 조작이 화면에 나타나지 않는다.
              근거 상자와 같은 호박색(--evidence-line)을 쓴다: 둘 다 "여기가 그
              자리"라는 같은 역할이다. 슬라이드 위에 얹히는 것이라 움직이지
              않는다 — 애니메이션·글로우는 UI처럼 보여서 종이 위의 표식이라는
              은유를 깬다. 클릭은 아래 슬라이드가 받아야 하므로 pointer-events는
              CSS에서 끈다. */}
          {visibleMemos.length > 0 && (
            <svg className="canvas-leaders" width={fit.slideWidth} height={fit.slideHeight}
                 aria-hidden="true">
              {visibleMemos.map((memo) => (
                <line
                  key={memo.id}
                  x1={memo.anchor.u * fit.slideWidth}
                  y1={memo.anchor.v * fit.slideHeight}
                  x2={fit.memoOffsetU * fit.slideWidth}
                  y2={memo.anchor.at.v * fit.slideHeight + LEADER_DROP}
                />
              ))}
            </svg>
          )}
          {visibleMemos.map((memo) => (
            <div
              key={`pin-${memo.id}`}
              className="canvas-pin"
              aria-hidden="true"
              style={{
                left: memo.anchor.u * fit.slideWidth,
                top: memo.anchor.v * fit.slideHeight,
              }}
            />
          ))}

          {/* 카드의 가로 자리는 저장된 at.u가 아니라 **지금의** fit.memoOffsetU가
              정한다. 창을 줄여 레인이 사라진 뒤에도 옛 값을 쓰면 카드가 화면
              밖에 남고, 반대로 넓힌 뒤에는 슬라이드 안쪽에 떨어져 가리킨 줄을
              덮는다. 세로는 앵커가 정한다 — 그건 가리킨 자리 그 자체다. */}
          {visibleMemos.map((memo) => (
            <div
              key={memo.id}
              className={`canvas-memo${fit.memoOverlay ? " is-overlay" : ""}`}
              style={{
                left: fit.memoOffsetU * fit.slideWidth,
                top: memo.anchor.at.v * fit.slideHeight,
              }}
            >
              <MemoCard
                memo={{ ...memo, at: memo.anchor.at }}
                onSubmit={(text) => ask(memo, text)}
                onCancel={() => setMemos((prev) => prev.filter((m) => m.id !== memo.id))}
                onShowSource={showSource}
              />
            </div>
          ))}
        </CanvasStage>

        <BottomDock
          weeks={weeks}
          week={week}
          onWeekChange={setWeek}
          pageCount={material?.page_count ?? 0}
          page={page}
          onPageChange={setPage}
          uploading={uploading}
          onUpload={upload}
          onFitView={() => setView(fit.view)}
        />
      </div>
    </div>
  );
}
