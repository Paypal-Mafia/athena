import { useEffect, useState } from "react";
import { api } from "../api";
import QuestionList from "./QuestionList";

const WEEKS = Array.from({ length: 16 }, (_, i) => i + 1);

// 고정 모드는 좁은 칸에 들어간다. 다 그리면 질문 입력이 첫 화면 밖으로 밀려난다.
const COMPACT_LIMIT = 5;

/** 같은 과목 지난 학기의 질문. 읽기 전용.
 *
 * week를 받으면 "주차 고정 모드"가 된다 — 학기를 스스로 가장 최근 것으로 고르고
 * 주차 선택기를 감춘다. 작업 공간에서는 자료를 보다 막힌 순간 선배 질문이 이미
 * 떠 있어야 의미가 있어서, 손으로 고르게 하지 않는다.
 */
export default function PastQuestions({ classId, week: lockedWeek, onSelect }) {
  const locked = lockedWeek !== undefined;
  const [offerings, setOfferings] = useState(null); // null = 불러오는 중
  const [selectedId, setSelectedId] = useState("");
  const [week, setWeek] = useState(""); // "" = 전체
  const [page, setPage] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let ignore = false;
    api("GET", `/classes/${classId}/related-offerings`)
      .then((data) => {
        if (ignore) return;
        setOfferings(data);
        // 고정 모드에서는 가장 최근 학기를 스스로 고른다 (목록은 최신순으로 온다)
        if (locked && data.length > 0) setSelectedId(String(data[0].id));
      })
      .catch(() => { if (!ignore) { setOfferings([]); setError("지난 학기 기록을 불러오지 못했어요."); } });
    return () => { ignore = true; };
  }, [classId, locked]);

  const askedWeek = locked ? lockedWeek : week;

  useEffect(() => {
    if (!selectedId) { setPage(null); return; }
    let ignore = false;
    setError("");
    const suffix = askedWeek ? `?week=${askedWeek}` : "";
    api("GET", `/classes/${selectedId}/related-questions${suffix}`)
      .then((p) => { if (!ignore) setPage(p); })
      .catch(() => { if (!ignore) setError("지난 학기 질문을 불러오지 못했어요."); });
    return () => { ignore = true; };
  }, [selectedId, askedWeek]);

  if (offerings === null) return null;
  if (error && offerings.length === 0)
    return <p className="error">{error}</p>;
  if (offerings.length === 0)
    return <p className="muted">이전 학기 기록이 없어요.</p>;

  return (
    <section style={{ marginTop: 4 }}>
      {!locked && <span className="overline">지난 학기 · 읽기 전용</span>}
      <div className="row" style={{ marginTop: 10 }}>
        <label style={{ margin: 0 }}>
          학기{" "}
          <select value={selectedId} onChange={(e) => setSelectedId(e.target.value)}>
            {!locked && <option value="">학기 선택</option>}
            {offerings.map((o) => (
              <option key={o.id} value={o.id}>
                {o.year}-{o.semester} {o.section}분반 {o.professor}
              </option>
            ))}
          </select>
        </label>
        {!locked && (
          <label style={{ margin: 0 }}>
            주차{" "}
            <select value={week} onChange={(e) => setWeek(e.target.value)}>
              <option value="">전체</option>
              {WEEKS.map((w) => <option key={w} value={w}>{w}주차</option>)}
            </select>
          </label>
        )}
      </div>

      {error && <p className="error">{error}</p>}

      {page && (page.count === 0
        ? <p className="muted" style={{ marginTop: 12 }}>
            {locked ? "이 주차에 쌓인 선배 질문이 아직 없어요." : "해당하는 질문이 없어요."}
          </p>
        : <div className="card">
            <QuestionList
              questions={locked ? page.results.slice(0, COMPACT_LIMIT) : page.results}
              compact={locked}
              onSelect={onSelect}
            />
            {locked && page.count > COMPACT_LIMIT && (
              <p className="caption">외 {page.count - COMPACT_LIMIT}건</p>
            )}
          </div>)}
    </section>
  );
}
