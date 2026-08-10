import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, ApiError, flattenErrors } from "../api";
import Nav from "../Nav";

export default function HomePage() {
  const [classes, setClasses] = useState(null); // null = 불러오는 중
  const [error, setError] = useState("");

  useEffect(() => {
    api("GET", "/classes/mine")
      .then(setClasses)
      .catch((err) => {
        setClasses([]);
        setError(err instanceof ApiError ? flattenErrors(err.data) : "서버에 연결할 수 없어요.");
      });
  }, []);

  return (
    <>
      <Nav />
      <main>
        <header className="page-head">
          <h1>내 수업</h1>
          <Link to="/enroll" className="btn btn-sm">+ 수업 등록</Link>
        </header>

        {error && <p className="error">{error}</p>}

        {classes === null || error ? null : classes.length === 0 ? (
          <div className="card card-pad empty">
            <div className="title">등록한 수업이 없어요</div>
            <p className="caption" style={{ margin: "4px 0 14px" }}>
              시간표의 수업을 검색해서 추가하세요
            </p>
            <Link to="/enroll" className="btn btn-primary btn-sm">수업 등록하러 가기</Link>
          </div>
        ) : (
          <div className="card">
            <ul className="list">
              {classes.map((offering) => (
                <li key={offering.id} className="list-item">
                  <Link to={`/class/${offering.id}`} state={{ offering }}>
                    <div className="row between">
                      <span>{offering.name}</span>
                      <span className="chip">{offering.dept}</span>
                    </div>
                    <div className="caption">
                      {offering.section}분반 · {offering.professor} · {offering.schedule}
                    </div>
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        )}
      </main>
    </>
  );
}
