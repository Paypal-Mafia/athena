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
  const [sejongPassword, setSejongPassword] = useState("");
  const [error, setError] = useState("");

  const signingUp = mode === "signup";

  const submit = async (event) => {
    event.preventDefault();
    setError("");
    try {
      if (signingUp) await signup(studentId, password, name, sejongPassword);
      else await login(studentId, password);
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
          <h1>{signingUp ? "가입" : "로그인"}</h1>
          <p className="muted">
            {signingUp
              ? "세종대 재학생인지 확인한 뒤 계정을 만들어요"
              : "학번과 비밀번호로 시작하세요"}
          </p>

          <form onSubmit={submit}>
            <label>
              학번
              <input value={studentId} onChange={(e) => setStudentId(e.target.value)}
                     autoComplete="username" required />
            </label>

            {/* 확인용 한 칸과 계정용 두 칸을 섞어 놓으면 어느 비밀번호를 넣는 칸인지
                헷갈린다. 세종대 쪽(학번·포털 비밀번호)을 위에 붙여 묶고, 우리 계정
                쪽(이름·비밀번호)을 아래에 둔다. */}
            {signingUp && (
              <>
                <label>
                  세종대 포털 비밀번호
                  <input type="password" value={sejongPassword}
                         onChange={(e) => setSejongPassword(e.target.value)}
                         autoComplete="off" required />
                </label>
                <p className="caption" style={{ margin: "-6px 0 14px" }}>
                  재학생인지 확인할 때만 쓰고 저장하지 않아요. 확인이 끝나면 사라집니다.
                </p>

                <label>
                  이름
                  <input value={name} onChange={(e) => setName(e.target.value)}
                         autoComplete="name" required />
                </label>
                <p className="caption" style={{ margin: "-6px 0 14px" }}>
                  세종대에서 이름을 확인해 주면 학교 기록의 이름으로 맞춰져요.
                </p>
              </>
            )}

            <label>
              비밀번호
              <input type="password" value={password}
                     onChange={(e) => setPassword(e.target.value)}
                     autoComplete={signingUp ? "new-password" : "current-password"} required />
            </label>
            {signingUp && (
              <p className="caption" style={{ margin: "-6px 0 14px" }}>
                이 서비스에 로그인할 때 쓸 비밀번호예요. 포털 비밀번호와 달라도 됩니다.
              </p>
            )}

            {error && <p className="error">{error}</p>}
            <p style={{ margin: "18px 0 0" }}>
              <button type="submit" className="btn btn-primary btn-block">
                {signingUp ? "가입" : "로그인"}
              </button>
            </p>
          </form>

          <p className="caption" style={{ textAlign: "center", marginTop: 12 }}>
            {signingUp ? "이미 계정이 있으면 " : "처음이면 "}
            <button type="button" className="link"
                    onClick={() => { setError(""); setMode(signingUp ? "login" : "signup"); }}>
              {signingUp ? "로그인" : "가입하기"}
            </button>
          </p>
        </div>
      </main>
    </>
  );
}
