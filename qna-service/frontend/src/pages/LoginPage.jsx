import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { ApiError, flattenErrors } from "../api";
import { useAuth } from "../auth";
import Nav from "../Nav";

export default function LoginPage() {
  const { login, signup } = useAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState("login");
  const [studentId, setStudentId] = useState("");
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  const submit = async (event) => {
    event.preventDefault();
    setError("");
    try {
      if (mode === "login") await login(studentId, password);
      else await signup(studentId, password, name);
      navigate("/");
    } catch (err) {
      setError(err instanceof ApiError ? flattenErrors(err.data) : "서버에 연결할 수 없어요.");
    }
  };

  return (
    <>
      <Nav />
      <main>
        <div className="card card-pad" style={{ marginTop: 32 }}>
          <h1>{mode === "login" ? "로그인" : "가입"}</h1>
          <p className="muted">학번과 비밀번호로 시작하세요</p>

          <form onSubmit={submit}>
            <label>
              학번
              <input value={studentId} onChange={(e) => setStudentId(e.target.value)} required />
            </label>
            {mode === "signup" && (
              <label>
                이름
                <input value={name} onChange={(e) => setName(e.target.value)} required />
              </label>
            )}
            <label>
              비밀번호
              <input type="password" value={password}
                     onChange={(e) => setPassword(e.target.value)} required />
            </label>
            {error && <p className="error">{error}</p>}
            <p style={{ margin: "18px 0 0" }}>
              <button type="submit" className="btn btn-primary btn-block">
                {mode === "login" ? "로그인" : "가입"}
              </button>
            </p>
          </form>

          <p className="caption" style={{ textAlign: "center", marginTop: 12 }}>
            {mode === "login" ? "처음이면 " : "이미 계정이 있으면 "}
            <button type="button" className="link"
                    onClick={() => { setError(""); setMode(mode === "login" ? "signup" : "login"); }}>
              {mode === "login" ? "가입하기" : "로그인"}
            </button>
          </p>
        </div>
      </main>
    </>
  );
}
