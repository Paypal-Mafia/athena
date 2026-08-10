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
 *
 * collapsible을 주면 접힌 채로 시작한다. 작업 공간 오른쪽 열은 화면 높이에
 * 묶여 있어서, 여기가 5건 펼쳐져 있으면 그만큼을 대화가 잃는다 — 정작 학생이
 * 오래 머무는 곳은 대화 쪽이다. 몇 건 있는지는 접힌 채로도 보여준다. 펼칠
 * 이유를 모르면 아무도 펼치지 않는다.
 */
export default function PastQuestions({ classId, week: lockedWeek, onSelect,
                                        collapsible = false }) {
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
  // 접는 모드에서 보여줄 게 없으면 아무것도 그리지 않는다. 영영 빈 토글은
  // 40px을 먹고 아무것도 주지 않는다 — 그 자리는 대화가 쓴다.
  if (collapsible && (offerings.length === 0 || page?.count === 0)) return null;
  if (error && offerings.length === 0)
    return <p className="error">{error}</p>;
  if (offerings.length === 0)
    return <p className="muted">이전 학기 기록이 없어요.</p>;

  const inner = (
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

  if (!collapsible) return inner;

  return (
    <details className="card past-toggle">
      <summary>
        <span className="overline">선배들이 이 주차에 많이 한 질문</span>
        {page && <span className="chip">{page.count}건</span>}
      </summary>
      <div className="past-toggle-body">{inner}</div>
    </details>
  );
}
