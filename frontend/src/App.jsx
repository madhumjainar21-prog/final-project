import { Navigate, Route, Routes } from "react-router-dom";
import Login from "./pages/Login";
import EmployeePortal from "./pages/EmployeePortal";
import HRPortal from "./pages/HRPortal";
import { useAuth } from "./context/AuthContext";

// Client-side routing. The "protection" here is purely a UX convenience — there
// is no token and no security boundary (auth intentionally omitted this phase).
function RequireRole({ role, children }) {
  const { session } = useAuth();
  if (!session) return <Navigate to="/" replace />;
  if (role && session.role !== role) {
    return <Navigate to={session.role === "hr" ? "/hr" : "/employee"} replace />;
  }
  return children;
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Login />} />
      <Route
        path="/employee"
        element={
          <RequireRole role="employee">
            <EmployeePortal />
          </RequireRole>
        }
      />
      <Route
        path="/hr"
        element={
          <RequireRole role="hr">
            <HRPortal />
          </RequireRole>
        }
      />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
