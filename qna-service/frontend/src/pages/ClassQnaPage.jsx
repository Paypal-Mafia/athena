import { useEffect, useMemo, useState } from "react";
import { Link, useLocation, useParams, useSearchParams } from "react-router-dom";
import { api, ApiError, flattenErrors } from "../api";
import Nav from "../Nav";
import ConversationPanel from "./ConversationPanel";
import MaterialViewer from "./MaterialViewer";
import { weekFromFilename } from "./materialWeek";
import { pathWithWeek, weekFromSearch } from "./weekParam";
import { groupQuestionsByPage } from "./reviewCards";
import { fetchSeniorQuestions } from "./seniorArchive";

const WEEKS = Array.from({ length: 16 }, (_, i) => i + 1);

/** 선배 질문 한 줄. 쪽에 붙은 것과 못 붙은 것이 같은 모양이어야 한다 —
 * 다르게 그리면 차이가 "쪽을 못 찾았다"가 아니라 "덜 중요하다"로 읽힌다.
 * 어느 무리에 속하는지는 위에 붙은 제목이 말한다.
 */
function SeniorItem({ question }) {
  return (
    <li className="list-item senior-item">
      <p className="q">{question.content}</p>
      {/* 인용문을 글자로 보여준다. 이 문장이 내 자료에서 실제로 찾아졌다는 것이
          이 질문이 여기 있는 이유 전부다 — 근거를 말하지 않으면 왜 이 쪽인지
          알 수 없다. 쪽을 못 찾은 질문에는 인용문도 없어 이 줄이 빠진다. */}
      {question.evidence?.quote && <p className="hint">“{question.evidence.quote}”</p>}
      {question.answer && <p className="caption">{question.answer}</p>}
      <span className="caption senior-when">
        선배 · {question.semester ?? "지난 학기"}
      </span>
    </li>
  );
}

/** 수업용 화면 — 수업을 듣는 중에 묻고 답을 받는다.
 *
 * 왼쪽은 이 주차 강의자료, 오른쪽은 오늘 대화와 질문 입력이다. 답변이 도착하면
 * 왼쪽이 근거 페이지로 옮겨 가고 그 구간이 강조된다 — 화면을 옮기지 않고 보던
 * 맥락에서 묻고 답을 확인한다.
 *
 * **스크롤이 없다.** 수업 중에 쓰는 화면이라 무엇을 찾으러 굴릴 시간이 없다.
 * 자리를 만들려고 두 가지를 뺐다: 지난 문답 목록과 선배 기록 주차 토글이다.
 * 둘 다 "지금 이 회차"가 아니라 "쌓인 것"을 보는 물건이고, 그건 복습 화면
 * (/class/:id/canvas)이 하는 일이다. 머리띠 오른쪽 「복습 보기」가 그 문이다.
 *
 * 다만 스크롤 없음은 **데스크톱 폭의 약속**이다. 좁은 화면에서는 자료와 대화가
 * 세로로 쌓이므로 페이지 스크롤에 맡긴다(styles.css의 860px 분기).
 */
export default function ClassQnaPage() {
  const { id } = useParams();
  const location = useLocation();
  const [offering, setOffering] = useState(location.state?.offering ?? null);
  const [content, setContent] = useState("");
  const [params, setParams] = useSearchParams();
  // 주소가 주차를 들고 있다. 복습 모드에서 5주차를 보다 건너오면 여기도 5주차다.
  const week = weekFromSearch(`?${params}`) ?? 1;
  const setWeek = (next) => setParams({ week: String(next) }, { replace: true });
  const [error, setError] = useState("");
  const [sending, setSending] = useState(false);

  const [material, setMaterial] = useState(null);
  const [viewerPage, setViewerPage] = useState(1);
  const [conversation, setConversation] = useState(null);
  const [uploading, setUploading] = useState(false);
  // 파일명에서 주차를 읽어 올렸을 때, 무엇을 근거로 그랬는지 화면에 남긴다.
  const [weekNotice, setWeekNotice] = useState("");
  const [seniors, setSeniors] = useState([]);
  const [sheetOpen, setSheetOpen] = useState(false);

  useEffect(() => {
    if (!location.state?.offering) {
      // 새로고침으로 들어오면 state가 없다 — 내 수업 목록에서 되찾는다
      api("GET", "/classes/mine").then((mine) =>
        setOffering(mine.find((c) => String(c.id) === id) ?? null)).catch(() => {});
    }
    // 주소에 주차가 있으면 그것이 이긴다 — 사람이 고른 것이 서버의 짐작보다 앞선다.
    if (weekFromSearch(`?${params}`) === null) {
      api("GET", "/semester/current").then((s) => setWeek(s.week)).catch(() => {});
    }
  }, [id]); // eslint-disable-line react-hooks/exhaustive-deps

  // 주차가 바뀌면 그 주차 자료와 대화로 갈아끼운다. 근거 강조는 지난 답변의
  // 것이므로 지운다.
  useEffect(() => {
    let ignore = false;
    setViewerPage(1);
    api("GET", `/classes/${id}/materials/${week}`)
      .then((m) => { if (!ignore) setMaterial(m); })
      .catch(() => { if (!ignore) setMaterial(null); });
    // 목록은 최신순이라 첫 번째가 지금 이어가는 대화다.
    api("GET", `/classes/${id}/conversations?week=${week}`)
      .then((rows) => { if (!ignore) setConversation(rows?.[0] ?? null); })
      .catch(() => { if (!ignore) setConversation(null); });
    // 선배 문답. 자리는 서버가 인용문으로 되찾아 **내 쪽 번호**로 바꿔 준다.
    setSheetOpen(false);
    fetchSeniorQuestions(api, id, week)
      .then((rows) => { if (!ignore) setSeniors(rows); })
      .catch(() => { if (!ignore) setSeniors([]); });
    return () => { ignore = true; };
  }, [id, week]);

  /** 이 주차 선배 질문을 둘로 가른다 — 지금 쪽에 붙는 것과 쪽을 못 찾은 것.
   *
   * `here`는 쪽 단위다. 예전 「선배들이 이 주차에 많이 한 질문」 토글은 주차
   * 단위였고, 그래서 12쪽에서 막힌 학생에게 아무 관계 없는 5건을 보여줬다.
   * 지금 보는 자리로 좁혀야 값을 한다.
   *
   * `lost`는 서버가 인용문을 내 자료에서 못 찾은 것이다(evidence: null). 이것도
   * **버리지 않는다.** 한동안 버렸는데, 실제 데이터에서 지난 학기 답변 대부분이
   * 인용문 없이 쌓여 있어서(계보 개설 6건 전부) 선배 기록이 화면에서 통째로
   * 사라졌다. 막아야 하는 것은 "다른 PDF의 쪽 번호를 내 슬라이드에 붙이는 일"인데
   * 쪽 없이 목록으로 두는 것은 그 실패가 아니다 — 아무 쪽도 주장하지 않는다.
   *
   * 폐기한 주차 토글로 돌아가는 것도 아니다. 그 토글은 화면의 자리를 상시로
   * 차지하면서 지금 쪽과 무관한 목록을 들이밀었다. 여기서는 개수 하나로 접혀
   * 있고, 열면 지금 쪽에 붙는 것이 먼저 나오고, 쪽을 못 찾았다는 사실이 적힌다.
   */
  const { here: seniorsHere, lost: seniorsLost } = useMemo(() => {
    const { byPage, unplacedSeniors } = groupQuestionsByPage({ seniors, week });
    return { here: byPage[viewerPage]?.cards ?? [], lost: unplacedSeniors };
  }, [seniors, week, viewerPage]);
  const seniorCount = seniorsHere.length + seniorsLost.length;

  // 쪽이 바뀌면 시트를 접는다. 안 접으면 3쪽 질문 목록이 열린 채로 7쪽 위에
  // 떠서, 보는 사람은 그것을 7쪽의 질문으로 읽는다.
  useEffect(() => { setSheetOpen(false); }, [viewerPage]);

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

  /** 답변이 근거로 삼은 쪽으로 자료를 옮긴다.
   *
   * 근거가 없으면 보던 쪽을 그대로 둔다 — 자료에 없다고 답해놓고 화면이 어딘가로
   * 움직이면, 보는 사람은 그 움직임을 "찾았다"로 읽는다.
   *
   * 예전에는 그 쪽의 구간까지 칠했다. 상자를 걷어낸 지금은 쪽 이동만 남는데,
   * 답이 도착하며 왼쪽이 그 쪽으로 넘어가는 것이 "찾았다"를 보여주는 장면이고
   * 근거 문장 자체는 답변 말풍선이 인용문으로 말한다.
   */
  const showEvidence = (question) => {
    if (question.evidence?.page) setViewerPage(question.evidence.page);
  };

  const submit = async (event) => {
    event.preventDefault();
    if (!content.trim() || sending) return;
    setError("");
    setSending(true);
    // 보낸 글은 즉시 비운다 — 답을 기다리는 동안 입력창에 남아 있으면 학생이
    // 안 보내진 줄 알고 다시 누른다. 대화에는 이미 그 질문이 서 있다.
    const asked = content;
    setContent("");
    try {
      const created = await api("POST", `/classes/${id}/questions`,
                                { content: asked, week });
      // 서버를 다시 부르지 않고 이어 붙인다 — 대화가 끊겨 보이면 안 된다.
      setConversation((prev) => ({
        ...(prev ?? { id: null, week, is_over: false, summary: "" }),
        questions: [...(prev?.questions ?? []), created],
      }));
      showEvidence(created);
    } catch (err) {
      setError(err instanceof ApiError ? flattenErrors(err.data) : "서버에 연결할 수 없어요.");
      setContent(asked);   // 실패했으면 쓴 글을 돌려준다
    } finally {
      setSending(false);
    }
  };

  return (
    <>
      <Nav />
      <main className="workspace-main">
        {/* 머리띠 한 줄. 예전에는 빵가루·제목·메타가 세 줄(약 80px)이었고,
            그 높이가 정확히 질문 입력을 화면 밖으로 밀어내던 것이다. 주차와
            업로드도 여기 올라온다 — 조작은 조작끼리 한 줄에 모인다. */}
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
              {WEEKS.map((w) => <option key={w} value={w}>{w}주차</option>)}
            </select>
          </label>
          <label className="btn btn-sm classbar-upload" htmlFor="material-file">
            {uploading ? "읽는 중…" : "PDF 올리기"}
          </label>
          <input id="material-file" type="file" accept="application/pdf"
                 onChange={upload} disabled={uploading} />
          <Link to={pathWithWeek(`/class/${id}/canvas`, week)}
                className="classbar-link">복습 보기 ›</Link>
        </div>

        {error && <p className="error classbar-error">{error}</p>}
        {weekNotice && <p className="caption notice classbar-error">{weekNotice}</p>}

        <div className="workspace">
          <section className="card workspace-material">
            <div className="material-head">
              <span className="overline">{week}주차 강의자료</span>
              {/* 선배가 이 쪽에서 막혔다는 신호. **개수만** 떠 있고 질문은 눌러야
                  나온다 — 실측상 쪽의 3/4가 0건이라, 자리를 상시로 잡아두면
                  대부분 빈 칸이 되고 정작 있을 때의 신호가 묻힌다.
                  0건일 때는 아무 말도 하지 않는다. */}
              {seniorCount > 0 && (
                <button type="button"
                        className={`senior-chip${sheetOpen ? " is-open" : ""}`}
                        aria-expanded={sheetOpen}
                        onClick={() => setSheetOpen((open) => !open)}>
                  선배 {seniorCount}건
                </button>
              )}
            </div>
            {/* spans를 넘기지 않는다. 자료 위에 근거 상자를 그리던 것을 걷어냈다 —
                교수님 슬라이드 위에 얹히는 모양이 지저분했고, 근거는 답변 말풍선이
                인용문으로 말한다. 쪽 이동은 그대로 남는다: 답이 도착하며 왼쪽이
                그 쪽으로 넘어가는 것이 "찾았다"를 보여주는 장면이다. */}
            {material ? (
              <MaterialViewer material={material} page={viewerPage}
                              onPageChange={setViewerPage} spans={[]} />
            ) : (
              <div className="upload">
                <p>{week}주차 강의자료를 올리면 그 내용을 근거로 답해요.</p>
                <label className="btn btn-sm" htmlFor="material-file">
                  {uploading ? "읽는 중…" : "강의자료 PDF 고르기"}
                </label>
                <p className="caption">🔒 올린 자료는 본인만 봅니다. 공유되는 것은 질문과 답변뿐입니다.</p>
              </div>
            )}

            {/* 아래에서 올라오는 시트. 자료 위쪽은 계속 보인다 — 선배가 무엇을
                물었는지 읽는 동안에도 자기가 보던 슬라이드가 눈에 있어야 한다. */}
            {sheetOpen && seniorCount > 0 && (
              <div className="senior-sheet">
                <div className="senior-sheet-head">
                  <span className="overline">
                    {seniorsHere.length > 0 ? "이 쪽에서 선배들이 막힌 곳" : "선배 질문"}
                  </span>
                  <button type="button" className="senior-sheet-close"
                          onClick={() => setSheetOpen(false)}>닫기 ✕</button>
                </div>
                {seniorsHere.length > 0 && (
                  <ul className="list">
                    {seniorsHere.map((question) => (
                      <SeniorItem key={question.id} question={question} />
                    ))}
                  </ul>
                )}
                {/* 쪽을 못 찾은 것은 **아래에, 그 사실을 적어서** 둔다. 위에 섞으면
                    보는 사람이 지금 쪽의 질문으로 읽고, 그게 막으려던 오해다. */}
                {seniorsLost.length > 0 && (
                  <div className="senior-lost">
                    <span className="overline">쪽을 못 찾은 질문 {seniorsLost.length}건</span>
                    <p className="caption">
                      선배와 지금 자료가 다른 판일 수 있어요. 쪽을 짐작해 붙이지 않습니다.
                    </p>
                    <ul className="list">
                      {seniorsLost.map((question) => (
                        <SeniorItem key={question.id} question={question} />
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )}
          </section>

          <section className="card workspace-side">
            <ConversationPanel conversation={conversation} onSelect={showEvidence}
                               classId={id} sending={sending} />

            {/* 대화 아래에 붙박이로 선다. 턴이 아무리 쌓여도 이 자리는 안 밀린다 —
                밀리면 수업 중에 물어볼 방법이 사라진다. */}
            <form className="composer" onSubmit={submit}>
              <textarea className="composer-field"
                        placeholder="수업 중 궁금했던 것을 물어보세요"
                        value={content} maxLength={2000} required
                        onChange={(e) => setContent(e.target.value)}
                        onKeyDown={(e) => {
                          // 줄바꿈보다 보내기가 훨씬 잦다. Shift+Enter가 줄바꿈이다.
                          if (e.key === "Enter" && !e.shiftKey) submit(e);
                        }} />
              <button type="submit" className="composer-send" disabled={sending}
                      aria-label={sending ? "답변 기다리는 중" : "질문 보내기"}>
                ↑
              </button>
            </form>
          </section>
        </div>
      </main>
    </>
  );
}
