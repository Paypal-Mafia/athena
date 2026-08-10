import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, ApiError, flattenErrors } from "../api";
import Nav from "../Nav";

export default function EnrollPage() {
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const [results, setResults] = useState(null); // null = 검색 전
  const [error, setError] = useState("");

  const search = async (event) => {
    event.preventDefault();
    setError("");
    try {
      setResults(await api("GET", `/classes/search?q=${encodeURIComponent(query)}`));
    } catch (err) {
      setError(err instanceof ApiError ? flattenErrors(err.data) : "서버에 연결할 수 없어요.");
    }
  };

  const enroll = async (offering) => {
    setError("");
    try {
      await api("POST", `/classes/${offering.id}/enroll`);
      navigate("/");
    } catch (err) {
      setError(err instanceof ApiError ? flattenErrors(err.data) : "서버에 연결할 수 없어요.");
    }
  };

  return (
    <>
      <Nav />
      <main>
        <p className="muted"><Link to="/">← 내 수업</Link></p>
        <h1>수업 등록</h1>
        <p className="caption" style={{ marginTop: -4 }}>
          한 과목씩 찾기 번거로우면{" "}
          <Link to="/enroll/timetable">시간표 사진으로 한 번에</Link> 등록할 수 있어요.
        </p>

        <form onSubmit={search} className="search">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#9C9C9C"
               strokeWidth="2.4" strokeLinecap="round" aria-hidden="true">
            <circle cx="11" cy="11" r="7" />
            <line x1="21" y1="21" x2="16.6" y2="16.6" />
          </svg>
          {/* placeholder만으로는 이름이 없는 입력이다. 화면에서는 돋보기와 옆의
              "검색" 버튼이 무엇을 하는 칸인지 말해주지만, 스크린리더로 오면
              "편집" 한 마디뿐이고 글자를 넣는 순간 placeholder마저 사라진다. */}
          <input aria-label="과목명 또는 학수번호"
                 placeholder="과목명 또는 학수번호" value={query}
                 onChange={(e) => setQuery(e.target.value)} required />
          <button type="submit" className="btn btn-sm">검색</button>
        </form>
        {error && <p className="error">{error}</p>}

        {results !== null && (results.length === 0 ? (
          <p className="muted" style={{ marginTop: 16 }}>찾는 과목이 없어요.</p>
        ) : (
          <div className="card">
            <ul className="list">
              {results.map((offering) => (
                <li key={offering.id} className="list-item row between">
                  <div>
                    <div style={{ fontWeight: 500 }}>
                      {offering.name}{" "}
                      <span className="caption">{offering.course_code}-{offering.section}</span>
                    </div>
                    <div className="caption">
                      {offering.professor} · {offering.schedule} · {offering.room}
                    </div>
                    <div style={{ marginTop: 6 }}>
                      <span className="chip">{offering.dept}</span>
                    </div>
                  </div>
                  <button type="button" className="btn btn-sm" onClick={() => enroll(offering)}>
                    등록
                  </button>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </main>
    </>
  );
}
