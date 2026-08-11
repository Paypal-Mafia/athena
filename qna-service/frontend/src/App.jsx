import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./auth";
import CanvasPage from "./pages/CanvasPage";
import ClassQnaPage from "./pages/ClassQnaPage";
import EnrollPage from "./pages/EnrollPage";
import HomePage from "./pages/HomePage";
import LoginPage from "./pages/LoginPage";
import TimetableScanPage from "./pages/TimetableScanPage";

// 랜딩은 lazy — 다크 테마·폰트·애니메이션이 든 첫-도달 전용 화면이라
// 로그인한 사용자의 앱 번들에 얹지 않는다.
const LandingPage = lazy(() => import("./pages/LandingPage"));

function RequireAuth({ children }) {
  const { me } = useAuth();
  if (me === undefined) return null; // 세션 확인 중 — 깜빡임 방지
  if (me === null) return <Navigate to="/login" replace />;
  return children;
}

// "/"는 첫 도달 지점이다. 비로그인이면 로그인으로 튕기는 대신 서비스를
// 소개하는 랜딩을 보여준다 — 다른 경로의 RequireAuth 동작은 그대로다.
function RootRoute() {
  const { me } = useAuth();
  if (me === undefined) return null; // 세션 확인 중 — 깜빡임 방지
  if (me === null) {
    return (
      <Suspense fallback={null}>
        <LandingPage />
      </Suspense>
    );
  }
  return <HomePage />;
}

export default function App() {
  return (
    <AuthProvider>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/" element={<RootRoute />} />
        <Route path="/enroll" element={<RequireAuth><EnrollPage /></RequireAuth>} />
        <Route path="/enroll/timetable"
               element={<RequireAuth><TimetableScanPage /></RequireAuth>} />
        <Route path="/class/:id" element={<RequireAuth><ClassQnaPage /></RequireAuth>} />
        <Route path="/class/:id/canvas" element={<RequireAuth><CanvasPage /></RequireAuth>} />
      </Routes>
    </AuthProvider>
  );
}
