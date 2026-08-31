import { useNavigate } from "react-router-dom";
import { clearAuth, getStoredUser } from "../services/api";

export default function Navbar({ title = "AI Codebase Intelligence" }) {
  const navigate = useNavigate();
  const user = getStoredUser();

  function logout() {
    clearAuth();
    navigate("/login", { replace: true });
  }

  return (
    <header className="navbar">
      <div>
        <div className="navbar-title">{title}</div>
        <div className="navbar-subtitle">AI-powered code understanding</div>
      </div>

      <div className="navbar-right">
        <div className="user-badge">
          <span className="avatar">
            {(user?.name || user?.email || "U").charAt(0).toUpperCase()}
          </span>
          <span>{user?.name || user?.email || "User"}</span>
        </div>

        <button className="ghost-button" onClick={logout}>
          Logout
        </button>
      </div>
    </header>
  );
}
