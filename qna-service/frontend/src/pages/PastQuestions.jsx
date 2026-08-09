import { useEffect, useState } from "react";
import { api } from "../api";
import QuestionList from "./QuestionList";

const WEEKS = Array.from({ length: 16 }, (_, i) => i + 1);

export default function PastQuestions({ classId }) {
  const [offerings, setOfferings] = useState(null); // null = 불러오는 중
  const [selectedId, setSelectedId] = useState("");
  const [week, setWeek] = useState(""); // "" = 전체
  const [page, setPage] = useState(null);

  useEffect(() => {
    api("GET", `/classes/${classId}/related-offerings`).then(setOfferings);
  }, [classId]);

  useEffect(() => {
    if (!selectedId) { setPage(null); return; }
    const suffix = week ? `?week=${week}` : "";
    api("GET", `/classes/${selectedId}/related-questions${suffix}`).then(setPage);
  }, [selectedId, week]);

  if (offerings === null) return null;
  if (offerings.length === 0)
    return <p className="muted">이전 학기 기록이 없어요.</p>;

  return (
    <section style={{ marginTop: 4 }}>
      <span className="overline">지난 학기 · 읽기 전용</span>
      <div className="row" style={{ marginTop: 10 }}>
        <label style={{ margin: 0 }}>
          학기{" "}
          <select value={selectedId} onChange={(e) => setSelectedId(e.target.value)}>
            <option value="">학기 선택</option>
            {offerings.map((o) => (
              <option key={o.id} value={o.id}>
                {o.year}-{o.semester} {o.section}분반 {o.professor}
              </option>
            ))}
          </select>
        </label>
        <label style={{ margin: 0 }}>
          주차{" "}
          <select value={week} onChange={(e) => setWeek(e.target.value)}>
            <option value="">전체</option>
            {WEEKS.map((w) => <option key={w} value={w}>{w}주차</option>)}
          </select>
        </label>
      </div>

      {page && (page.count === 0
        ? <p className="muted" style={{ marginTop: 12 }}>해당하는 질문이 없어요.</p>
        : <div className="card"><QuestionList questions={page.results} /></div>)}
    </section>
  );
}
