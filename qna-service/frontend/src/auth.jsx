import { createContext, useContext, useEffect, useState } from "react";
import { api, setUnauthorizedHandler } from "./api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  // undefined = 세션 확인 중, null = 비로그인, 객체 = 로그인됨
  const [me, setMe] = useState(undefined);

  // SPA가 떠 있는 동안 세션이 끊기면(만료, 다른 탭 로그아웃, 서버 재배포로
  // 세션 초기화) 이후 어떤 화면에서 어떤 API를 부르다 401/403을 받든 여기서
  // me를 지운다. RequireAuth가 me===null을 보고 /login으로 보낸다.
  useEffect(() => {
    setUnauthorizedHandler(() => setMe(null));
    return () => setUnauthorizedHandler(null);
  }, []);

  useEffect(() => {
    api("GET", "/auth/me").then(setMe).catch(() => setMe(null));
  }, []);

  const login = async (studentId, password) => {
    const user = await api("POST", "/auth/login", {
      student_id: studentId, password,
    });
    setMe(user);
    return user;
  };

  // sejongPassword는 세종대 재학생 확인에만 쓰인다. 서버가 한 번 써 보고 버리고,
  // 여기서도 상태로 붙들지 않는다 — 인자로 지나갈 뿐이다.
  const signup = async (studentId, password, name, sejongPassword) => {
    await api("POST", "/auth/signup", {
      student_id: studentId, password, name,
      ...(sejongPassword ? { sejong_password: sejongPassword } : {}),
    });
    return login(studentId, password); // 가입 직후 자동 로그인
  };

  const logout = async () => {
    await api("POST", "/auth/logout");
    setMe(null);
  };

  return (
    <AuthContext.Provider value={{ me, login, signup, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
