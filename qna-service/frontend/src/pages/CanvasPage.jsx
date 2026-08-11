/** 캔버스 작업공간 — 슬라이드 위의 한 지점을 가리키며 묻는다.
 *
 * 기존 /class/:id를 대체하지 않고 옆에 선다(스펙 결정 4). 캔버스가 서면 그때
 * 갈아끼운다 — 학술제 데모 직전이라 되돌릴 길을 남긴다.
 */
import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { api, ApiError, flattenErrors } from "../api";
import Nav from "../Nav";
import { anchorTextFor } from "./anchorText";
import BottomDock from "./BottomDock";
import CanvasStage from "./CanvasStage";
import MemoCard from "./MemoCard";
import SlideBoard from "./SlideBoard";
import { weekFromFilename } from "./materialWeek";
import "./canvas.css";

// 슬라이드가 world에서 차지하는 폭. 줌은 이 위에서 논다.
const SLIDE_WIDTH = 900;
// 메모는 슬라이드 오른쪽에 뜬다. 핀 위에 겹치면 가리킨 것을 메모가 가린다.
const MEMO_OFFSET_U = 0.06;

let memoSeq = 0;
const nextMemoId = () => `memo-${(memoSeq += 1)}`;

export default function CanvasPage() {
  const { id } = useParams();
  const [offering, setOffering] = useState(null);
  const [week, setWeek] = useState(1);
  const [weeks, setWeeks] = useState([]);
  const [material, setMaterial] = useState(null);
  const [page, setPage] = useState(1);
  const [view, setView] = useState({ x: 80, y: 40, zoom: 0.8 });
  const [memos, setMemos] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");

  // 슬라이드의 텍스트 아이템. 앵커 추출이 쓴다 — 상태로 두면 매번 다시 그린다.
  const slideRef = useRef({ items: [], viewport: null });
  const slideElRef = useRef(null);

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
    setPage(1);
    api("GET", `/classes/${id}/materials/${week}`)
      .then((m) => { if (!ignore) setMaterial(m); })
      .catch(() => { if (!ignore) setMaterial(null); });
    return () => { ignore = true; };
  }, [id, week]);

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
          at: { u: at.u + MEMO_OFFSET_U, v: at.v },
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
    if (evidence.week && evidence.week !== week) setWeek(evidence.week);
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

  const slideHeight = SLIDE_WIDTH * 0.75;

  return (
    <>
      <Nav />
      <div className="canvas-page">
        <div className="canvas-head">
          <Link to="/" className="caption">← 내 수업</Link>
          <span className="canvas-title">{offering?.name ?? "수업"}</span>
          <Link to={`/class/${id}`} className="caption">목록으로 보기</Link>
        </div>
        {error && <p className="error canvas-error">{error}</p>}

        <CanvasStage view={view} onViewChange={setView} onBackgroundPointerDown={dropEmpty}>
          {material?.has_file ? (
            <div
              ref={slideElRef}
              className="canvas-slide"
              style={{ width: SLIDE_WIDTH }}
              onClick={addMemo}
              onContextMenu={addMemo}
            >
              <SlideBoard
                fileUrl={material.file_url}
                page={page}
                width={SLIDE_WIDTH}
                onReady={(ready) => { slideRef.current = ready; }}
                onError={() => setError("자료를 불러오지 못했어요.")}
              />
            </div>
          ) : (
            <div className="canvas-empty card card-pad" style={{ width: 420 }}>
              <p>{week}주차 강의자료를 올리면 슬라이드 위에 바로 물어볼 수 있어요.</p>
              <p className="caption">🔒 올린 자료는 본인만 봅니다. 공유되는 것은 질문과 답변뿐입니다.</p>
            </div>
          )}

          {memos.map((memo) => (
            <div
              key={memo.id}
              className="canvas-memo"
              style={{
                left: memo.anchor.at.u * SLIDE_WIDTH,
                top: memo.anchor.at.v * slideHeight,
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
          searching={[]}
          uploading={uploading}
          onUpload={upload}
        />
      </div>
    </>
  );
}
