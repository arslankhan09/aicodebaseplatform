import { NavLink, useNavigate } from "react-router-dom";
import { clearAuth } from "../services/api";

export default function Sidebar() {
  const navigate = useNavigate();

  function logout() {
    clearAuth();
    navigate("/login", { replace: true });
  }

  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-mark">&lt;/&gt;</div>
        <div>
          <strong>Codebase AI</strong>
          <span>Intelligence Platform</span>
        </div>
      </div>

      <nav className="sidebar-nav">
        <div className="nav-label">WORKSPACE</div>

        <NavLink
          to="/dashboard"
          className={({ isActive }) =>
            `nav-item ${isActive ? "active" : ""}`
          }
        >
          <span>▦</span>
          Dashboard
        </NavLink>

        <NavLink
          to="/chat"
          className={({ isActive }) =>
            `nav-item ${isActive ? "active" : ""}`
          }
        >
          <span>⌘</span>
          Codebase Chat
        </NavLink>
      </nav>

      <div className="sidebar-bottom">
        <div className="status-card">
          <span className="status-dot" />
          Backend connected
        </div>

        <button className="nav-item logout-item" onClick={logout}>
          <span>↪</span>
          Logout
        </button>
      </div>
    </aside>
  );
}
