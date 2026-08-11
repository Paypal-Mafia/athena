import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { api, ApiError, flattenErrors } from "../api";
import Nav from "../Nav";

// 막대 길이는 그 주차에서 가장 많이 막힌 개념을 기준으로 잡는다. 전체 수강생 수로
// 잡으면 대부분의 막대가 눌려 붙어 순위가 눈에 안 들어온다 — 이 화면이 답하려는
// 질문은 "몇 %가 막혔나"가 아니라 "어디가 제일 막혔나"다.
function barWidth(count, top) {
  if (!top) return "0%";
  return `${Math.max(6, Math.round((count / top) * 100))}%`;
}

export default function ReportPage() {
  const { id } = useParams();
  const [weeks, setWeeks] = useState(null); // null = 불러오는 중
  const [week, setWeek] = useState(null);
  const [report, setReport] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let alive = true;
    api("GET", `/classes/${id}/week-reports`)
      .then((rows) => {
        if (!alive) return;
        setWeeks(rows);
        // 첫 주차를 자동으로 연다. 고르라고 시키면 교수는 "무엇을 골라야 하는지"를
        // 먼저 묻게 되는데, 이 화면에는 기본값이 있다 — 질문이 있는 첫 주차.
        if (rows.length) setWeek(rows[0].week);
      })
      .catch((err) => {
        if (!alive) return;
        setWeeks([]);
        setError(err instanceof ApiError ? flattenErrors(err.data)
                                         : "서버에 연결할 수 없어요.");
      });
    return () => { alive = false; };
  }, [id]);

  useEffect(() => {
    if (week === null) return;
    let alive = true;
    setReport(null);
    setError("");
    api("GET", `/classes/${id}/week-reports/${week}`)
      .then((data) => { if (alive) setReport(data); })
      .catch((err) => {
        if (!alive) return;
        setError(err instanceof ApiError ? flattenErrors(err.data)
                                        : "서버에 연결할 수 없어요.");
      });
    return () => { alive = false; };
  }, [id, week]);

  const top = report?.concepts?.[0]?.student_count || 0;

  return (
    <>
      <Nav />
      <main>
        <header className="page-head">
          <h1>주차별 리포트</h1>
          {report?.built_at && (
            <span className="caption">
              {new Date(report.built_at).toLocaleString("ko-KR")} 기준
            </span>
          )}
        </header>

        {error && <p className="error">{error}</p>}

        {weeks !== null && weeks.length === 0 && !error && (
          <div className="card card-pad empty">
            <div className="title">아직 질문이 없어요</div>
            <p className="caption" style={{ margin: "4px 0 0" }}>
              학생이 질문을 남기면 주차별로 어디서 막혔는지 여기 모입니다
            </p>
          </div>
        )}

        {weeks !== null && weeks.length > 0 && (
          <div className="week-tabs">
            {weeks.map((row) => (
              <button
                key={row.week}
                type="button"
                className={`btn btn-sm${row.week === week ? " btn-primary" : ""}`}
                onClick={() => setWeek(row.week)}
              >
                {row.week}주차 · {row.question_count}
              </button>
            ))}
          </div>
        )}

        {/* 리포트가 없는 주차는 이 자리에서 만들어진다. 모델을 부르므로 몇 초가
            걸리고, 그동안 빈 화면을 두면 교수는 고장으로 읽는다. */}
        {week !== null && report === null && !error && (
          <div className="card card-pad empty">
            <div className="title">리포트를 만들고 있어요</div>
            <p className="caption" style={{ margin: "4px 0 0" }}>
              {week}주차 질문을 개념별로 묶는 중입니다
            </p>
          </div>
        )}

        {report && (
          <>
            {/* 요약문은 집계 위에 얹는 한 문단이다. 없으면 이 블록만 사라진다. */}
            {report.summary && (
              <div className="card card-pad report-summary">
                <p>{report.summary}</p>
              </div>
            )}

            <div className="card">
              <div className="card-pad report-head">
                <strong>{report.week}주차</strong>
                <span className="caption">질문 {report.question_count}건</span>
              </div>
              {report.concepts.length === 0 ? (
                <p className="card-pad caption">
                  개념으로 묶지 못했습니다. 아래에 질문을 그대로 보여드립니다.
                </p>
              ) : (
                <ul className="list">
                  {report.concepts.map((concept) => (
                    <li key={concept.name} className="list-item concept-row">
                      <div className="row between">
                        <span className="concept-name" data-testid="concept-name">
                          {concept.name}
                        </span>
                        <span className="caption">
                          {concept.student_count}명 · 질문 {concept.question_count}건
                        </span>
                      </div>
                      <div className="concept-bar">
                        <span style={{ width: barWidth(concept.student_count, top) }} />
                      </div>
                      <ul className="concept-questions">
                        {concept.questions.map((text, index) => (
                          <li key={index} className="caption">{text}</li>
                        ))}
                      </ul>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            {/* 개념에 안 붙은 질문을 감추면 "분류가 다 됐다"로 읽힌다. */}
            {report.untagged.length > 0 && (
              <div className="card">
                <div className="card-pad report-head">
                  <strong>개념으로 묶이지 않은 질문</strong>
                  <span className="caption">{report.untagged.length}건</span>
                </div>
                <ul className="list">
                  {report.untagged.map((text, index) => (
                    <li key={index} className="list-item caption">{text}</li>
                  ))}
                </ul>
              </div>
            )}
          </>
        )}
      </main>
    </>
  );
}
