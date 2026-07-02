import axios from "axios";

// Shared Axios instance (PRD v4.0 Sec 11). NOTE: no session token is attached —
// authentication is intentionally omitted for this build phase. Employee-scoped
// requests pass employee_id explicitly instead.
// Backend base URL resolution order:
//   1. Explicit VITE_API_BASE (set in .env / .env.local) always wins.
//   2. GitHub Codespaces: the browser sits on `<name>-5173.app.github.dev`,
//      so derive the backend by swapping the forwarded port to 8000. This makes
//      the app work out-of-the-box in a Codespace with no env file.
//   3. Local dev fallback.
function resolveBaseURL() {
  if (import.meta.env.VITE_API_BASE) return import.meta.env.VITE_API_BASE;
  if (typeof window !== "undefined") {
    const { host, protocol } = window.location;
    if (host.includes(".app.github.dev")) {
      return `${protocol}//${host.replace(/-5173\./, "-8000.")}`;
    }
  }
  return "http://localhost:8000";
}
const baseURL = resolveBaseURL();

const api = axios.create({ baseURL, timeout: 120000 });

// Centralized envelope unwrapping + error normalization. Every backend response
// uses { status, data, error }.
function unwrap(response) {
  const body = response.data;
  if (body && typeof body === "object" && "status" in body) {
    if (body.status === "error") {
      const e = new Error(body.error?.message || "Request failed");
      e.code = body.error?.code || "ERROR";
      throw e;
    }
    return body.data;
  }
  return body;
}

function normalizeError(error) {
  // Backend error envelope inside a non-2xx response.
  const body = error.response?.data;
  if (body && body.error) {
    const e = new Error(body.error.message || "Request failed");
    e.code = body.error.code || "ERROR";
    e.httpStatus = error.response.status;
    return e;
  }
  const e = new Error(
    error.message === "Network Error"
      ? "Cannot reach the backend. Is uvicorn running on port 8000?"
      : error.message || "Request failed"
  );
  e.code = "NETWORK";
  return e;
}

async function request(promise) {
  try {
    const res = await promise;
    return unwrap(res);
  } catch (error) {
    throw normalizeError(error);
  }
}

// --- Auth ---
export const login = (userId, password) =>
  request(api.post("/auth/login", { user_id: userId, password }));

// --- Employee ---
export const uploadResume = (employeeId, file, isUpdate = false) => {
  const form = new FormData();
  form.append("employee_id", employeeId);
  form.append("file", file);
  const cfg = { headers: { "Content-Type": "multipart/form-data" } };
  return request(
    isUpdate ? api.put("/employee/resume", form, cfg) : api.post("/employee/resume", form, cfg)
  );
};
export const getProfile = (employeeId) =>
  request(api.get("/employee/profile", { params: { employee_id: employeeId } }));
export const getResumeDetails = (employeeId) =>
  request(api.get("/employee/resume/details", { params: { employee_id: employeeId } }));

// --- HR ---
export const uploadJob = (uploadedBy, file, title) => {
  const form = new FormData();
  form.append("uploaded_by", uploadedBy);
  if (title) form.append("title", title);
  form.append("file", file);
  return request(
    api.post("/hr/jobs", form, { headers: { "Content-Type": "multipart/form-data" } })
  );
};
export const listJobs = () => request(api.get("/hr/jobs"));
export const triggerMatch = (jobId) => request(api.post(`/hr/jobs/${jobId}/match`));
export const getMatchStatus = (jobId) => request(api.get(`/hr/jobs/${jobId}/status`));
export const getResults = (jobId) => request(api.get(`/hr/jobs/${jobId}/results`));
export const getCandidateDetail = (jobId, employeeId) =>
  request(api.get(`/hr/jobs/${jobId}/results/${employeeId}`));
export const getScores = (jobId, employeeId) =>
  request(
    api.get(`/hr/jobs/${jobId}/scores`, {
      params: employeeId ? { employee_id: employeeId } : {},
    })
  );
export const getDashboard = () => request(api.get("/hr/dashboard"));

export default api;
