import { Link } from "react-router-dom";
import { useAuth } from "./auth";

export default function Nav() {
  const { me, logout } = useAuth();
  return (
    <nav className="top">
      <Link to="/" className="logo">수업 Q&A<span className="logo-dot">.</span></Link>
      {me && (
        <span className="nav-right">
          <span className="avatar">{me.name ? me.name[0] : "?"}</span>
          <button type="button" className="link" onClick={logout}>로그아웃</button>
        </span>
      )}
    </nav>
  );
}
