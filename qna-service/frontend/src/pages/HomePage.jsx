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
                <li key={offering.id} className="list-item class-row">
                  <div className="row between">
                    {/* 수업 이름 자체가 문이다. 아래 버튼 둘 중 하나를 반드시
                        골라야 들어갈 수 있으면, 그냥 들어가고 싶은 사람에게
                        고르라고 시키는 꼴이 된다. 이름을 누르면 수업 모드로
                        간다 — 둘 중 자주 쓰는 쪽이고, 거기서 복습으로 한 번에
                        건너갈 수 있다. */}
                    <Link to={`/class/${offering.id}`} state={{ offering }}
                          className="class-name">{offering.name}</Link>
                    <span className="chip">{offering.dept}</span>
                  </div>
                  <div className="caption">
                    {offering.section}분반 · {offering.professor} · {offering.schedule}
                  </div>
                  {/* 한 수업으로 들어가는 문이 둘이다. 수업 중에는 묻고, 수업이
                      끝나면 되짚는다 — 화면이 하는 일이 달라서 문도 다르다.
                      자동으로 골라주지 않는다: 시간표가 빈 강좌가 5% 있고,
                      판정이 틀리면 원하지 않은 화면에 떨어진다. 배지로 알려만
                      주고 고르는 것은 학생이 한다. */}
                  <div className="class-actions">
                    {offering.in_session && (
                      <span className="chip chip-now">지금 수업 중</span>
                    )}
                    <Link to={`/class/${offering.id}`} state={{ offering }}
                          className="btn btn-sm">질문하기</Link>
                    <Link to={`/class/${offering.id}/canvas`} state={{ offering }}
                          className="btn btn-sm">복습하기</Link>
                  </div>
                </li>
              ))}
            </ul>
          </div>
        )}
      </main>
    </>
  );
}
