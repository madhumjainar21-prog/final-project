import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import Shell from "../components/Shell";
import UploadDropzone from "../components/UploadDropzone";
import { ErrorAlert, FileRow, ProgressBar, StatusBadge, initials } from "../components/common";
import { getProfile, getResumeDetails, uploadResume } from "../api/client";
import { useAuth } from "../context/AuthContext";

const NAV = [
  { key: "upload", label: "Upload / update resume", icon: "ti-file-upload" },
  { key: "profile", label: "My profile", icon: "ti-user-circle" },
  { key: "extracted", label: "Extracted information", icon: "ti-list-details" },
];
const RESTRICTED = [
  { label: "HR dashboard", title: "Employees cannot access HR functions" },
  { label: "Trigger matching", title: "Employees cannot access HR functions" },
];

const CATEGORY_META = [
  { key: "skills", label: "Skills", icon: "ti-bulb" },
  { key: "experience", label: "Experience", icon: "ti-briefcase" },
  { key: "role", label: "Role", icon: "ti-user-star" },
  { key: "technology", label: "Technology", icon: "ti-stack-2" },
  { key: "education", label: "Education", icon: "ti-school" },
];

export default function EmployeePortal() {
  const { session } = useAuth();
  const navigate = useNavigate();
  const [active, setActive] = useState("upload");

  const [file, setFile] = useState(null);
  const [selectError, setSelectError] = useState("");
  const [phase, setPhase] = useState("idle"); // idle | ready | processing | done | error
  const [progress, setProgress] = useState({ pct: 0, text: "" });
  const [uploadError, setUploadError] = useState("");

  const [profile, setProfile] = useState(null);
  const [extracted, setExtracted] = useState(null);
  const progressTimer = useRef(null);

  useEffect(() => {
    if (!session) navigate("/");
  }, [session, navigate]);

  const employeeId = session?.employee_id;

  const refresh = async () => {
    try {
      const [p, d] = await Promise.all([getProfile(employeeId), getResumeDetails(employeeId)]);
      setProfile(p);
      setExtracted(d.processed ? d.extracted : null);
    } catch (e) {
      /* profile fetch failures are non-fatal for the upload panel */
    }
  };

  useEffect(() => {
    if (employeeId) refresh();
    return () => clearInterval(progressTimer.current);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [employeeId]);

  const onSelect = (f, err) => {
    setSelectError(err || "");
    setUploadError("");
    if (!f) return;
    setFile(f);
    setPhase("ready");
  };

  const reset = () => {
    setFile(null);
    setPhase("idle");
    setProgress({ pct: 0, text: "" });
    setUploadError("");
    clearInterval(progressTimer.current);
  };

  const runProgress = () => {
    const steps = [
      [20, "Parsing document…"],
      [45, "Extracting skills, experience, education…"],
      [70, "Chunking into 5 categories…"],
      [90, "Generating embeddings and storing in ChromaDB…"],
    ];
    let i = 0;
    setProgress({ pct: steps[0][0], text: steps[0][1] });
    progressTimer.current = setInterval(() => {
      i = Math.min(i + 1, steps.length - 1);
      setProgress({ pct: steps[i][0], text: steps[i][1] });
    }, 900);
  };

  const process = async () => {
    if (!file) return;
    setPhase("processing");
    setUploadError("");
    runProgress();
    const isUpdate = !!(profile && profile.resume_status && profile.resume_status !== "Not yet uploaded");
    try {
      const data = await uploadResume(employeeId, file, isUpdate);
      clearInterval(progressTimer.current);
      setProgress({ pct: 100, text: "Processed and stored." });
      setExtracted(data.extracted);
      setPhase("done");
      await refresh();
    } catch (e) {
      clearInterval(progressTimer.current);
      setPhase("error");
      const map = {
        UNSUPPORTED_FORMAT: "Unsupported file format. Please upload a PDF, DOC, or DOCX.",
        OVERSIZED_FILE: "File is too large. The limit is 10 MB.",
        PARSING_FAILURE: "We couldn't read text from that file. Try a different export.",
      };
      setUploadError(map[e.code] || e.message);
    }
  };

  const statusBadge = () => {
    if (phase === "ready") return <StatusBadge kind="idle">Ready to process</StatusBadge>;
    if (phase === "done")
      return (
        <StatusBadge kind="success" icon="ti-check">
          Processed and stored
        </StatusBadge>
      );
    if (phase === "error") return <StatusBadge kind="error" icon="ti-alert-circle">Failed</StatusBadge>;
    return <StatusBadge kind="idle">Not processed</StatusBadge>;
  };

  return (
    <Shell navItems={NAV} restricted={RESTRICTED} active={active} onNavigate={setActive}>
      {active === "upload" && (
        <div>
          <h2>Upload or update your resume</h2>
          <p className="desc">
            Accepted formats: PDF, DOC, DOCX. Uploading a new file replaces your existing resume
            and refreshes your extracted profile.
          </p>
          <div className="card">
            <UploadDropzone
              label="Drop your resume here, or click to browse"
              onFileSelected={onSelect}
            />
            <ErrorAlert message={selectError} />
            {file && (
              <FileRow file={file} icon="ti-file-text" onRemove={phase === "processing" ? null : reset} />
            )}
            {phase !== "idle" && phase !== "processing" && (
              <div className="step-row">{statusBadge()}</div>
            )}
            {phase === "processing" && <ProgressBar pct={progress.pct} text={progress.text} />}
            <ErrorAlert message={uploadError} />
            {(phase === "ready" || phase === "error") && (
              <div style={{ marginTop: 18 }}>
                <button
                  className="btn btn-primary"
                  style={{ width: "auto", padding: "0 20px" }}
                  onClick={process}
                >
                  <i className="ti ti-sparkles" />
                  Parse and extract resume
                </button>
              </div>
            )}
          </div>
        </div>
      )}

      {active === "profile" && (
        <div>
          <h2>My profile</h2>
          <p className="desc">Your basic account details and resume status.</p>
          <div className="card">
            <div className="profile-header">
              <div className="avatar-lg">{initials(session?.user_name)}</div>
              <div>
                <h3>{session?.user_name}</h3>
                <div className="meta">
                  {session?.user_id || `${employeeId}@cognizant.com`} · Employee
                </div>
              </div>
            </div>
            <div className="kv-row">
              <span className="k">Employee ID</span>
              <span className="v">{employeeId}</span>
            </div>
            <div className="kv-row">
              <span className="k">Resume status</span>
              <span className="v">{profile?.resume_status || "Not yet uploaded"}</span>
            </div>
            <div className="kv-row">
              <span className="k">Last updated</span>
              <span className="v">
                {profile?.last_updated ? new Date(profile.last_updated).toLocaleString() : "—"}
              </span>
            </div>
          </div>
        </div>
      )}

      {active === "extracted" && (
        <div>
          <h2>Extracted resume information</h2>
          <p className="desc">
            Read-only view of what the system extracted from your most recent resume upload.
          </p>
          {!extracted ? (
            <div className="card">
              <div className="empty-state">
                <i className="ti ti-file-off" />
                <p>
                  No resume processed yet. Upload and process your resume to see extracted
                  information here.
                </p>
              </div>
            </div>
          ) : (
            <div className="info-grid">
              {CATEGORY_META.map((c) => (
                <div className="info-card" key={c.key}>
                  <div className="icat">
                    <i className={`ti ${c.icon}`} />
                    {c.label}
                  </div>
                  <p>{extracted[c.key]?.trim() || "—"}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </Shell>
  );
}
