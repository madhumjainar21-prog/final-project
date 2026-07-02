import { createContext, useContext, useState } from "react";

// In-memory session context (PRD v4.0 Sec 11). Holds { role, employee_id,
// user_name } returned by /auth/login. NOTE: this is a UX convenience only —
// there is no token and no security behind it (auth intentionally omitted).
const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [session, setSession] = useState(null);

  const value = {
    session,
    login: (data) => setSession(data),
    logout: () => setSession(null),
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
