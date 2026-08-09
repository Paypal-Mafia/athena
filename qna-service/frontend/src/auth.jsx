import { createContext, useContext, useEffect, useState } from "react";
import { api } from "./api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  // undefined = 세션 확인 중, null = 비로그인, 객체 = 로그인됨
  const [me, setMe] = useState(undefined);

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

  const signup = async (studentId, password, name) => {
    await api("POST", "/auth/signup", { student_id: studentId, password, name });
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
