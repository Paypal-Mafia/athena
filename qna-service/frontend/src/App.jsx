import { Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./auth";
import CanvasPage from "./pages/CanvasPage";
import ClassQnaPage from "./pages/ClassQnaPage";
import EnrollPage from "./pages/EnrollPage";
import HomePage from "./pages/HomePage";
import LoginPage from "./pages/LoginPage";
import ReportPage from "./pages/ReportPage";
import TimetableScanPage from "./pages/TimetableScanPage";

function RequireAuth({ children }) {
  const { me } = useAuth();
  if (me === undefined) return null; // 세션 확인 중 — 깜빡임 방지
  if (me === null) return <Navigate to="/login" replace />;
  return children;
}

export default function App() {
  return (
    <AuthProvider>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/" element={<RequireAuth><HomePage /></RequireAuth>} />
        <Route path="/enroll" element={<RequireAuth><EnrollPage /></RequireAuth>} />
        <Route path="/enroll/timetable"
               element={<RequireAuth><TimetableScanPage /></RequireAuth>} />
        <Route path="/class/:id" element={<RequireAuth><ClassQnaPage /></RequireAuth>} />
        <Route path="/class/:id/canvas" element={<RequireAuth><CanvasPage /></RequireAuth>} />
        {/* 교수 전용 화면. 문은 서버가 지킨다(require_teaching) - 학생이 주소를
            직접 쳐도 403이 오고, 화면은 그 이유를 그대로 보여준다. */}
        <Route path="/class/:id/report" element={<RequireAuth><ReportPage /></RequireAuth>} />
      </Routes>
    </AuthProvider>
  );
}
