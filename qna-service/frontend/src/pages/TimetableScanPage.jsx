import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, ApiError, flattenErrors } from "../api";
import Nav from "../Nav";
import { readAsText, review } from "./timetableReview";

// 시간표 캡처 → "제가 이렇게 읽었는데 맞나요?" → 사람이 고른 것만 등록.
//
// 읽기와 등록을 한 번에 하지 않는다. 잘못 붙은 강좌는 Enrollment를 지워도 그 아래
// 쌓인 질문·답변·자료를 데려가지 않아서, 되돌리기가 등록보다 훨씬 비싸다. 사람이
// 한 번 보는 값은 그보다 싸다.
//
// 등록은 새 API가 아니라 기존 `POST /classes/<id>/enroll`을 과목 수만큼 부른다.
// 그래야 화면에서 사람이 직접 고른 강좌도 그대로 등록된다 — 스캔 API의 apply는
// 자동 판정된 것만 등록하므로 사람의 선택을 반영하지 못한다.
export default function TimetableScanPage() {
  const navigate = useNavigate();
  const [file, setFile] = useState(null);
  const [rows, setRows] = useState(null); // null = 아직 안 읽음
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const scan = async (event) => {
    event.preventDefault();
    if (!file) return;
    setError("");
    setBusy(true);
    try {
      const form = new FormData();
      form.append("image", file);
      const data = await api("POST", "/classes/timetable-scan", form);
      setRows((data.courses || []).map((course) => {
        const verdict = review(course);
        return {
          course,
          verdict,
          checked: verdict.checked,
          pick: course.candidates?.[0]?.id ?? null,
        };
      }));
    } catch (err) {
      setError(err instanceof ApiError ? flattenErrors(err.data) : "서버에 연결할 수 없어요.");
    } finally {
      setBusy(false);
    }
  };

  const update = (index, patch) =>
    setRows((prev) => prev.map((row, i) => (i === index ? { ...row, ...patch } : row)));

  const picked = (rows || []).filter((row) => row.checked && row.pick != null);

  const enroll = async () => {
    setError("");
    setBusy(true);
    try {
      // 한 과목이 실패해도 나머지는 등록되어야 한다. 이미 등록된 수업을 다시 눌러도
      // 백엔드가 get_or_create라 터지지 않는다.
      for (const row of picked) await api("POST", `/classes/${row.pick}/enroll`);
      navigate("/");
    } catch (err) {
      setError(err instanceof ApiError ? flattenErrors(err.data) : "서버에 연결할 수 없어요.");
      setBusy(false);
    }
  };

  return (
    <>
      <Nav />
      <main>
        <p className="muted"><Link to="/enroll">← 수업 등록</Link></p>
        <h1>시간표 사진으로 등록</h1>
        <p className="muted">
          에브리타임 시간표를 캡처해서 올리면 수업을 찾아 드려요.
          <strong> 바로 등록하지 않고 먼저 보여 드립니다.</strong>
        </p>

        <form onSubmit={scan} className="card card-pad" style={{ marginTop: 16 }}>
          <label htmlFor="timetable-file">시간표 캡처</label>
          <input id="timetable-file" type="file" accept="image/*"
                 onChange={(e) => { setFile(e.target.files?.[0] ?? null); setRows(null); }} />
          <p className="caption" style={{ marginTop: 10 }}>
            사진은 읽는 동안에만 쓰고 저장하지 않아요.
          </p>
          <p style={{ margin: "14px 0 0" }}>
            <button type="submit" className="btn btn-primary" disabled={!file || busy}>
              {busy ? "읽는 중…" : "읽어 보기"}
            </button>
          </p>
        </form>

        {error && <p className="error">{error}</p>}

        {rows !== null && (rows.length === 0 ? (
          <p className="muted" style={{ marginTop: 16 }}>
            시간표를 찾지 못했어요. 시간표 화면 전체가 나오게 다시 캡처해 주세요.
          </p>
        ) : (
          <>
            <h2 style={{ marginTop: 28 }}>이렇게 읽었어요. 맞나요?</h2>
            <div className="card" style={{ marginTop: 12 }}>
              <ul className="list">
                {rows.map((row, index) => {
                  const { course, verdict } = row;
                  const chosen = course.candidates?.find((c) => c.id === row.pick);
                  return (
                    <li key={index} className="list-item">
                      <label className="row" style={{ gap: 10, alignItems: "flex-start" }}>
                        <input type="checkbox" checked={row.checked}
                               disabled={!course.candidates?.length}
                               onChange={(e) => update(index, { checked: e.target.checked })} />
                        <span>
                          <span style={{ fontWeight: 500 }}>{course.read.name}</span>{" "}
                          <span className="caption">{readAsText(course.read)}</span>
                        </span>
                      </label>

                      <p className="caption" style={{ margin: "8px 0 0", paddingLeft: 24 }}>
                        <span className={verdict.tone === "ok" ? "chip chip-success" : "chip chip-warning"}>
                          {verdict.tone === "ok" ? "확인됨" : "봐 주세요"}
                        </span>{" "}
                        {verdict.note}
                      </p>

                      {course.candidates?.length > 1 ? (
                        <div style={{ paddingLeft: 24, marginTop: 8 }}>
                          {course.candidates.map((c) => (
                            <label key={c.id} className="row" style={{ gap: 8, marginTop: 4 }}>
                              <input type="radio" name={`pick-${index}`} checked={row.pick === c.id}
                                     onChange={() => update(index, { pick: c.id, checked: true })} />
                              <span className="caption">
                                {c.professor} · {c.schedule || "시간 없음"} · {c.room || "강의실 없음"} · {c.dept}
                              </span>
                            </label>
                          ))}
                        </div>
                      ) : chosen ? (
                        <p className="caption" style={{ margin: "6px 0 0", paddingLeft: 24 }}>
                          → {chosen.name} · {chosen.professor} · {chosen.schedule || "시간 없음"}
                          {chosen.room ? ` · ${chosen.room}` : ""} · {chosen.dept}
                        </p>
                      ) : null}
                    </li>
                  );
                })}
              </ul>
            </div>

            <p style={{ marginTop: 16 }}>
              <button type="button" className="btn btn-primary" disabled={!picked.length || busy}
                      onClick={enroll}>
                {picked.length ? `${picked.length}개 등록하기` : "등록할 수업을 골라 주세요"}
              </button>
            </p>
          </>
        ))}
      </main>
    </>
  );
}
