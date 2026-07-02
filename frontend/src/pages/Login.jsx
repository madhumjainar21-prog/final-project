import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { login as apiLogin } from "../api/client";
import { useAuth } from "../context/AuthContext";

// Single login page (PRD v4.0 Sec 22.1). NOTE: no password verification and no
// token — /auth/login only looks up the user's role. Client-side validation of
// the 6-digit + corporate-domain User ID format is retained for UX parity.
const USER_ID_RE = /^\d{6}@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$/;

export default function Login() {
  const [userId, setUserId] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const { login } = useAuth();
  const navigate = useNavigate();

  const fillDemo = (id) => {
    setUserId(id);
    setPassword("demo1234");
    setError("");
  };

  const handleLogin = async () => {
    setError("");
    const id = userId.trim();
    if (!USER_ID_RE.test(id)) {
      setError("Enter a valid User ID, e.g. 123456@cognizant.com.");
      return;
    }
    setBusy(true);
    try {
      const data = await apiLogin(id, password);
      login(data);
      navigate(data.role === "hr" ? "/hr" : "/employee");
    } catch (e) {
      setError(e.code === "USER_NOT_FOUND" ? "No user found for that User ID." : e.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="login-screen">
      <div className="login-card">
        <div className="login-brand">
          <div className="mark">
            <i className="ti ti-users-group" />
          </div>
          <span>Resume-to-Job Matching Engine</span>
        </div>
        <h1>Sign in</h1>
        <p className="sub">
          One login for everyone. We'll take you to the right place based on your role.
        </p>

        {error && (
          <div className="login-error">
            <i className="ti ti-alert-circle" />
            <span>{error}</span>
          </div>
        )}

        <div className="field">
          <label htmlFor="user-id">User ID</label>
          <input
            id="user-id"
            type="text"
            placeholder="123456@cognizant.com"
            autoComplete="off"
            value={userId}
            onChange={(e) => setUserId(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleLogin()}
          />
        </div>
        <div className="field">
          <label htmlFor="password">Password</label>
          <input
            id="password"
            type="password"
            placeholder="Enter your password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleLogin()}
          />
        </div>
        <button className="btn btn-primary" onClick={handleLogin} disabled={busy}>
          {busy ? <span className="spinner" /> : <i className="ti ti-login-2" />}
          {busy ? "Signing in…" : "Log in"}
        </button>

        <div className="demo-box">
          <p>Demo accounts — click to autofill</p>
          <div className="demo-row" onClick={() => fillDemo("123456@cognizant.com")}>
            <span className="id">123456@cognizant.com</span>
            <span className="role-tag employee">Employee</span>
          </div>
          <div className="demo-row" onClick={() => fillDemo("900142@cognizant.com")}>
            <span className="id">900142@cognizant.com</span>
            <span className="role-tag hr">HR</span>
          </div>
        </div>
      </div>
    </div>
  );
}
