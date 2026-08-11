import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import { api, ApiError, flattenErrors } from "../api";
import Nav from "../Nav";
import ConversationPanel from "./ConversationPanel";
import MaterialViewer from "./MaterialViewer";
import { weekFromFilename } from "./materialWeek";
import PastQuestions from "./PastQuestions";
import QuestionList from "./QuestionList";

const WEEKS = Array.from({ length: 16 }, (_, i) => i + 1);

/** 자료·질문·답변이 한 화면에 있는 작업 공간.
 *
 * 왼쪽은 이 주차 강의자료, 오른쪽은 선배 질문·답변·질문 입력이다. 답변이
 * 도착하면 왼쪽이 근거 페이지로 옮겨 가고 그 구간이 강조된다 — 화면을
 * 옮기지 않고 보던 맥락에서 묻고 답을 확인한다.
 */
export default function ClassQnaPage() {
  const { id } = useParams();
  const location = useLocation();
  const [offering, setOffering] = useState(location.state?.offering ?? null);
  const [page, setPage] = useState(null);
  const [questions, setQuestions] = useState([]);
  const [content, setContent] = useState("");
  const [week, setWeek] = useState(1);
  const [error, setError] = useState("");
  const [sending, setSending] = useState(false);

  const [material, setMaterial] = useState(null);
  const [viewerPage, setViewerPage] = useState(1);
  const [spans, setSpans] = useState([]);
  const [conversation, setConversation] = useState(null);
  const [uploading, setUploading] = useState(false);
  // 파일명에서 주차를 읽어 올렸을 때, 무엇을 근거로 그랬는지 화면에 남긴다.
  const [weekNotice, setWeekNotice] = useState("");
  const materialRef = useRef(null);

  useEffect(() => {
    if (!location.state?.offering) {
      // 새로고침으로 들어오면 state가 없다 — 내 수업 목록에서 되찾는다
      api("GET", "/classes/mine").then((mine) =>
        setOffering(mine.find((c) => String(c.id) === id) ?? null)).catch(() => {});
    }
    api("GET", "/semester/current").then((s) => setWeek(s.week)).catch(() => {});
    api("GET", `/classes/${id}/questions`)
      .then((p) => {
        setPage(p);
        setQuestions(p.results);
      })
      .catch((err) => {
        setError(err instanceof ApiError ? flattenErrors(err.data) : "질문을 불러오지 못했어요.");
      });
  }, [id]); // eslint-disable-line react-hooks/exhaustive-deps

  // 주차가 바뀌면 그 주차 자료와 대화로 갈아끼운다. 근거 강조는 지난 답변의
  // 것이므로 지운다.
  useEffect(() => {
    let ignore = false;
    setSpans([]);
    setViewerPage(1);
    api("GET", `/classes/${id}/materials/${week}`)
      .then((m) => { if (!ignore) setMaterial(m); })
      .catch(() => { if (!ignore) setMaterial(null); });
    // 목록은 최신순이라 첫 번째가 지금 이어가는 대화다.
    api("GET", `/classes/${id}/conversations?week=${week}`)
      .then((rows) => { if (!ignore) setConversation(rows?.[0] ?? null); })
      .catch(() => { if (!ignore) setConversation(null); });
    return () => { ignore = true; };
  }, [id, week]);

  const loadMore = async () => {
    const nextPage = new URL(page.next, "http://x").searchParams.get("page");
    const p = await api("GET", `/classes/${id}/questions?page=${nextPage}`);
    setPage(p);
    setQuestions((prev) => [...prev, ...p.results]);
  };

  const upload = async (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    setError("");
    setWeekNotice("");
    setUploading(true);

    // 파일명에 주차 표식이 있으면 그걸 따른다 — "강의05-…"를 골라놓고 주차를
    // 안 바꿔 1주차에 들어가는 일이 실제로 있었다. 표식이 없으면 고른 주차를 쓴다.
    const guessed = weekFromFilename(file.name);
    const target = guessed ?? week;

    try {
      const form = new FormData();
      form.append("week", String(target));
      form.append("file", file);
      await api("POST", `/classes/${id}/materials`, form);
      if (target !== week) setWeek(target);   // 주차 변경이 자료·대화를 다시 불러온다
      setMaterial(await api("GET", `/classes/${id}/materials/${target}`));
      setViewerPage(1);
      setSpans([]);
      if (guessed) {
        setWeekNotice(`파일명에서 ${guessed}주차로 읽었어요. 아니면 주차를 바꿔 다시 올려주세요.`);
      }
    } catch (err) {
      setError(err instanceof ApiError ? flattenErrors(err.data) : "자료를 올리지 못했어요.");
    } finally {
      setUploading(false);
      event.target.value = "";   // 같은 파일을 다시 고를 수 있게 비운다
    }
  };

  /** 답변의 근거를 왼쪽 자료 위로 옮긴다.
   *
   * 근거가 없으면 페이지는 그대로 두되 강조는 지운다. 앞선 답변의 강조가 남아
   * 있으면 "자료에 없습니다"라고 답해놓고 왼쪽에 근거가 켜져 있는 꼴이 되고,
   * 보는 사람은 그 강조를 새 답변의 근거로 읽는다.
   */
  const showEvidence = (question) => {
    if (question.evidence?.page) {
      setViewerPage(question.evidence.page);
      setSpans(question.evidence.spans ?? []);
    } else {
      setSpans([]);
    }
    // 아래쪽 질문 목록에서 눌렀을 때 자료가 화면 밖이면, 근거로 옮겨놓고도
    // 아무 일도 안 일어난 것처럼 보인다. 자료를 시야로 끌어온다.
    materialRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  const submit = async (event) => {
    event.preventDefault();
    setError("");
    setSending(true);
    try {
      const created = await api("POST", `/classes/${id}/questions`, { content, week });
      setQuestions((prev) => [created, ...prev]);
      setContent("");
      // 서버를 다시 부르지 않고 이어 붙인다 — 대화가 끊겨 보이면 안 된다.
      setConversation((prev) => ({
        ...(prev ?? { id: null, week, is_over: false, summary: "" }),
        questions: [...(prev?.questions ?? []), created],
      }));
      showEvidence(created);
    } catch (err) {
      setError(err instanceof ApiError ? flattenErrors(err.data) : "서버에 연결할 수 없어요.");
    } finally {
      setSending(false);
    }
  };

  return (
    <>
      <Nav />
      <main>
        <p className="muted"><Link to="/">← 내 수업</Link></p>
        <h1>{offering?.name ?? "수업"}</h1>
        {offering && (
          <p className="muted">
            {offering.section}분반 · {offering.professor} · {offering.schedule}
          </p>
        )}

        <div className="workspace">
          <section className="card workspace-material" ref={materialRef}>
            <span className="overline">{week}주차 강의자료</span>
            {weekNotice && <p className="caption notice">{weekNotice}</p>}
            {material ? (
              <MaterialViewer material={material} page={viewerPage}
                              onPageChange={setViewerPage} spans={spans} />
            ) : (
              <div className="upload">
                <p>{week}주차 강의자료를 올리면 그 내용을 근거로 답해요.</p>
                <label className="btn btn-sm" htmlFor="material-file">
                  {uploading ? "읽는 중…" : "강의자료 PDF 고르기"}
                </label>
                <input id="material-file" type="file" accept="application/pdf"
                       onChange={upload} disabled={uploading} />
                <p className="caption">🔒 올린 자료는 본인만 봅니다. 공유되는 것은 질문과 답변뿐입니다.</p>
              </div>
            )}
          </section>

          <section className="workspace-side">
            {/* 접힌 채로 시작한다 — 이 자리를 대화가 쓴다. 제목·건수는 토글이 그린다. */}
            <div className="past-mini">
              <PastQuestions classId={id} week={week} collapsible onSelect={showEvidence} />
            </div>

            <div className="card">
              <ConversationPanel conversation={conversation} onSelect={showEvidence} />
            </div>

            <form className="card" onSubmit={submit}>
              <textarea placeholder="수업 중 궁금했던 것을 물어보세요" value={content}
                        maxLength={2000} onChange={(e) => setContent(e.target.value)} required />
              <div className="row between" style={{ marginTop: 10 }}>
                <label style={{ margin: 0 }}>
                  주차{" "}
                  <select value={week} onChange={(e) => setWeek(Number(e.target.value))}>
                    {WEEKS.map((w) => <option key={w} value={w}>{w}주차</option>)}
                  </select>
                </label>
                <button type="submit" className="btn btn-primary" disabled={sending}>
                  {sending ? "답변 기다리는 중…" : "질문하기"}
                </button>
              </div>
            </form>
            {error && <p className="error">{error}</p>}
          </section>
        </div>

        {/* 이 목록은 작업 공간 아래에 늘 펼쳐져 있어서, 스크롤을 내리면 화면이
            통째로 지난 문답에 잡아먹혔다. 선배 기록을 접은 것과 같은 이유로
            접어 둔다(D-35) — 다만 몇 건인지는 접힌 채로도 보여야 펼칠 이유를 안다.
            비어 있으면 토글을 아예 그리지 않는다. 영영 빈 토글은 자리만 먹는다. */}
        {page && page.count === 0 && questions.length === 0 ? (
          <>
            <span className="overline">이 수업의 질문</span>
            <p className="muted">아직 질문이 없어요. 첫 질문을 남겨보세요.</p>
          </>
        ) : (
          <details className="card class-questions past-toggle">
            <summary>
              <span className="overline">이 수업의 질문</span>
              <span className="caption">{page?.count ?? questions.length}건</span>
            </summary>
            <div className="class-questions-body">
              <QuestionList questions={questions} onSelect={showEvidence} />
              {page?.next && (
                <p><button type="button" className="btn btn-sm" onClick={loadMore}>더 보기</button></p>
              )}
            </div>
          </details>
        )}
      </main>
    </>
  );
}
