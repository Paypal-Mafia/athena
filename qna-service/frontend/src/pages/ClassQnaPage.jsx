import { useEffect, useState } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import { api, ApiError, flattenErrors } from "../api";
import Nav from "../Nav";
import QuestionList from "./QuestionList";
import PastQuestions from "./PastQuestions";

const WEEKS = Array.from({ length: 16 }, (_, i) => i + 1);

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
  const [showPast, setShowPast] = useState(false);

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

  const loadMore = async () => {
    const nextPage = new URL(page.next, "http://x").searchParams.get("page");
    const p = await api("GET", `/classes/${id}/questions?page=${nextPage}`);
    setPage(p);
    setQuestions((prev) => [...prev, ...p.results]);
  };

  const submit = async (event) => {
    event.preventDefault();
    setError("");
    setSending(true);
    try {
      const created = await api("POST", `/classes/${id}/questions`, { content, week });
      setQuestions((prev) => [created, ...prev]);
      setContent("");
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

        <div className="card" style={{ padding: 16 }}>
          <form onSubmit={submit}>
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
            {error && <p className="error">{error}</p>}
          </form>
        </div>

        <p style={{ marginTop: 16 }}>
          <button type="button" className="link" onClick={() => setShowPast((v) => !v)}>
            {showPast ? "지난 학기 질문 닫기" : "지난 학기 질문 보기"}
          </button>
        </p>
        {showPast && <PastQuestions classId={id} />}

        {page && page.count === 0
          ? <p className="muted">아직 질문이 없어요. 첫 질문을 남겨보세요.</p>
          : <div className="card"><QuestionList questions={questions} /></div>}
        {page?.next && (
          <p><button type="button" className="btn btn-sm" onClick={loadMore}>더 보기</button></p>
        )}
      </main>
    </>
  );
}
