import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { initials } from "./common";

// App shell: top bar + role-based sidebar, reused by both portals.
export default function Shell({ navItems, restricted, active, onNavigate, children }) {
  const { session, logout } = useAuth();
  const navigate = useNavigate();

  const doLogout = () => {
    logout();
    navigate("/");
  };

  const roleLabel = session?.role === "hr" ? "HR" : "Employee";

  return (
    <div className="screen">
      <div className="app-shell">
        <div className="topbar">
          <div className="brand">
            <div className="mark">
              <i className="ti ti-users-group" />
            </div>
            Resume-to-Job Matching Engine
          </div>
          <div className="right">
            <div className="user-chip">
              <div
                className="avatar"
                style={session?.role === "hr" ? { background: "var(--teal)" } : undefined}
              >
                {initials(session?.user_name)}
              </div>
              <div>
                <div className="name">{session?.user_name}</div>
                <div className="role">{roleLabel}</div>
              </div>
            </div>
            <button className="btn btn-ghost" style={{ color: "#fff" }} onClick={doLogout}>
              <i className="ti ti-logout" />
            </button>
          </div>
        </div>
        <div className="body-wrap">
          <div className="sidebar">
            {navItems.map((item) => (
              <div
                key={item.key}
                className={`nav-item${active === item.key ? " active" : ""}`}
                onClick={() => onNavigate(item.key)}
              >
                <i className={`ti ${item.icon}`} />
                {item.label}
              </div>
            ))}
            {restricted && restricted.length > 0 && (
              <>
                <div className="nav-section-label">Restricted</div>
                {restricted.map((item) => (
                  <div className="nav-disabled" key={item.label} title={item.title}>
                    <i className="ti ti-lock" />
                    {item.label}
                  </div>
                ))}
              </>
            )}
          </div>
          <div className="main">{children}</div>
        </div>
      </div>
    </div>
  );
}
