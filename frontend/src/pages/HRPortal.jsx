import { Fragment, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import Shell from "../components/Shell";
import UploadDropzone from "../components/UploadDropzone";
import { ErrorAlert, FileRow, ProgressBar, ScoreBars, StatusBadge } from "../components/common";
import {
  getMatchStatus,
  getResults,
  getScores,
  triggerMatch,
  uploadJob,
} from "../api/client";
import { useAuth } from "../context/AuthContext";

const NAV = [
  { key: "upload", label: "Upload job description", icon: "ti-file-upload" },
  { key: "results", label: "Candidate matches", icon: "ti-trophy" },
];
const RESTRICTED = [{ label: "Employee resume upload", title: "HR cannot upload employee resumes" }];

const STAGE_TEXT = {
  queued: [10, "Queued for matching…"],
  starting: [15, "Starting pipeline…"],
  similarity_search: [40, "Running ChromaDB similarity search…"],
  vector_scoring: [55, "Calculating weighted vector scores…"],
  gemini_evaluation: [80, "Sending Top-K chunks to Gemini for evaluation…"],
  done: [100, "Ranking candidates…"],
  no_candidates: [100, "No candidate resumes indexed yet."],
};

export default function HRPortal() {
  const { session } = useAuth();
  const navigate = useNavigate();
  const [active, setActive] = useState("upload");

  const [file, setFile] = useState(null);
  const [selectError, setSelectError] = useState("");
  const [jobId, setJobId] = useState(null);
  const [uploadError, setUploadError] = useState("");
  const [uploading, setUploading] = useState(false);

  const [matchPhase, setMatchPhase] = useState("idle"); // idle | running | done | error
  const [progress, setProgress] = useState({ pct: 0, text: "" });
  const [matchError, setMatchError] = useState("");

  const [results, setResults] = useState([]);
  const [scoresMap, setScoresMap] = useState({});
  const [openRow, setOpenRow] = useState(null);
  const [openTab, setOpenTab] = useState({});
  const pollTimer = useRef(null);

  useEffect(() => {
    if (!session) navigate("/");
    return () => clearInterval(pollTimer.current);
  }, [session, navigate]);

  const onSelect = (f, err) => {
    setSelectError(err || "");
    setUploadError("");
    if (!f) return;
    setFile(f);
    setJobId(null);
    setMatchPhase("idle");
  };

  const resetJd = () => {
    setFile(null);
    setJobId(null);
    setUploadError("");
    setMatchPhase("idle");
    setProgress({ pct: 0, text: "" });
  };

  const doUploadJob = async () => {
    if (!file) return;
    setUploading(true);
    setUploadError("");
    try {
      const data = await uploadJob(session.employee_id, file);
      setJobId(data.job_id);
    } catch (e) {
      const map = {
        UNSUPPORTED_FORMAT: "Unsupported file format. Please upload a PDF, DOC, or DOCX.",
        OVERSIZED_FILE: "File is too large. The limit is 10 MB.",
        PARSING_FAILURE: "We couldn't read text from that job description.",
      };
      setUploadError(map[e.code] || e.message);
    } finally {
      setUploading(false);
    }
  };

  const loadResults = async (jid) => {
    const [res, scores] = await Promise.all([getResults(jid), getScores(jid)]);
    const map = {};
    (scores.scores || []).forEach((s) => {
      map[s.employee_id] = s;
    });
    setScoresMap(map);
    setResults(res.results || []);
  };

  const startMatching = async () => {
    if (!jobId) return;
    setMatchPhase("running");
    setMatchError("");
    setProgress({ pct: 10, text: "Queued for matching…" });
    try {
      await triggerMatch(jobId);
    } catch (e) {
      setMatchPhase("error");
      setMatchError(e.message);
      return;
    }
    pollTimer.current = setInterval(async () => {
      try {
        const st = await getMatchStatus(jobId);
        const [pct, text] = STAGE_TEXT[st.stage] || [progress.pct, "Processing…"];
        setProgress({ pct, text });
        if (st.status === "completed") {
          clearInterval(pollTimer.current);
          await loadResults(jobId);
          setProgress({ pct: 100, text: "Matching complete." });
          setMatchPhase("done");
          setActive("results");
        } else if (st.status === "failed") {
          clearInterval(pollTimer.current);
          setMatchPhase("error");
          setMatchError(st.error || "Matching failed.");
        }
      } catch (e) {
        clearInterval(pollTimer.current);
        setMatchPhase("error");
        setMatchError(e.message);
      }
    }, 1500);
  };

  const toggleRow = (empId) => {
    setOpenRow((cur) => (cur === empId ? null : empId));
    setOpenTab((t) => ({ ...t, [empId]: t[empId] || "summary" }));
  };

  return (
    <Shell navItems={NAV} restricted={RESTRICTED} active={active} onNavigate={setActive}>
      {active === "upload" && (
        <div>
          <h2>Upload a job description</h2>
          <p className="desc">
            Accepted formats: PDF, DOC, DOCX. Once uploaded, trigger matching to find the Top 5
            internal candidates.
          </p>
          <div className="card">
            <UploadDropzone
              label="Drop the job description here, or click to browse"
              onFileSelected={onSelect}
            />
            <ErrorAlert message={selectError} />
            {file && (
              <FileRow
                file={file}
                icon="ti-file-description"
                onRemove={matchPhase === "running" ? null : resetJd}
              />
            )}
            {file && !jobId && (
              <div style={{ marginTop: 18 }}>
                <button
                  className="btn btn-primary"
                  style={{ width: "auto", padding: "0 20px" }}
                  onClick={doUploadJob}
                  disabled={uploading}
                >
                  {uploading ? <span className="spinner" /> : <i className="ti ti-upload" />}
                  {uploading ? "Parsing JD…" : "Upload & parse job description"}
                </button>
              </div>
            )}
            <ErrorAlert message={uploadError} />
            {jobId && (
              <div className="step-row">
                <StatusBadge kind="success" icon="ti-check">
                  Parsed · Job ID {jobId}
                </StatusBadge>
              </div>
            )}
            {jobId && matchPhase !== "running" && (
              <div style={{ marginTop: 18 }}>
                <button
                  className="btn btn-primary"
                  style={{ width: "auto", padding: "0 20px" }}
                  onClick={startMatching}
                >
                  <i className="ti ti-player-play" />
                  Trigger candidate matching
                </button>
              </div>
            )}
            {matchPhase === "running" && <ProgressBar pct={progress.pct} text={progress.text} />}
            <ErrorAlert message={matchError} />
          </div>
        </div>
      )}

      {active === "results" && (
        <div>
          <h2>Candidate matches</h2>
          <p className="desc">
            Top 5 employees ranked by final score. Click a row to view the structured match summary.
          </p>

          {results.length === 0 ? (
            <div className="card">
              <div className="empty-state">
                <i className="ti ti-target-arrow" />
                <p>
                  No matching run yet. Upload a job description and trigger matching to see ranked
                  candidates here.
                </p>
              </div>
            </div>
          ) : (
            <div>
              <div className="toolbar">
                <span className="job-tag">
                  Job ID: <b>{jobId}</b>
                </span>
                <StatusBadge kind="success" icon="ti-check">
                  Matching complete
                </StatusBadge>
              </div>
              <div className="card" style={{ padding: "8px 0" }}>
                <table className="results-table">
                  <thead>
                    <tr>
                      <th style={{ paddingLeft: 14 }}>Rank</th>
                      <th>Employee</th>
                      <th>Vector score</th>
                      <th>Final score</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    {results.map((c) => {
                      const open = openRow === c.employee_id;
                      const scoreClass = c.final_score >= 9 ? "high" : "mid";
                      const tab = openTab[c.employee_id] || "summary";
                      const score = scoresMap[c.employee_id] || c;
                      const s = c.structured_summary || {};
                      return (
                        <Fragment key={c.employee_id}>
                          <tr
                            className={`rank-row${open ? " open" : ""}`}
                            onClick={() => toggleRow(c.employee_id)}
                          >
                            <td style={{ paddingLeft: 14 }}>
                              <span className={`rank-badge${c.rank === 1 ? " gold" : ""}`}>
                                {c.rank}
                              </span>
                            </td>
                            <td>
                              <div className="emp-name">{c.employee_name}</div>
                              <div className="emp-id">{c.employee_id}</div>
                            </td>
                            <td>
                              <span className="score-pill mid">
                                <i className="ti ti-vector-triangle" />
                                {Number(c.vector_score).toFixed(2)}
                              </span>
                            </td>
                            <td>
                              <span className={`score-pill ${scoreClass}`}>
                                <i className="ti ti-star" />
                                {Number(c.final_score).toFixed(2)}
                              </span>
                            </td>
                            <td style={{ textAlign: "right", paddingRight: 14 }}>
                              <i className="ti ti-chevron-down chevron" />
                            </td>
                          </tr>
                          {open && (
                            <tr className="summary-panel" key={`${c.employee_id}-panel`}>
                              <td colSpan={5}>
                                <div className="summary-inner">
                                  <div className="detail-tabs">
                                    <div
                                      className={`detail-tab${tab === "summary" ? " active" : ""}`}
                                      onClick={() =>
                                        setOpenTab((t) => ({ ...t, [c.employee_id]: "summary" }))
                                      }
                                    >
                                      Structured summary
                                    </div>
                                    <div
                                      className={`detail-tab${tab === "scoring" ? " active" : ""}`}
                                      onClick={() =>
                                        setOpenTab((t) => ({ ...t, [c.employee_id]: "scoring" }))
                                      }
                                    >
                                      View scoring
                                    </div>
                                  </div>

                                  {tab === "summary" ? (
                                    <div>
                                      <Sec label="Skills match" txt={s.skills_match} />
                                      <Sec label="Experience alignment" txt={s.experience_alignment} />
                                      <Sec label="Technology alignment" txt={s.technology_alignment} />
                                      <Sec label="Role alignment" txt={s.role_alignment} />
                                      <Sec label="Education match" txt={s.education_alignment} />
                                      <Sec label="Recommendation" txt={s.recommendation} rec />
                                    </div>
                                  ) : (
                                    <ScoreBars
                                      categoryScores={score.category_scores}
                                      vectorScore={score.vector_score}
                                      finalScore={score.final_score}
                                    />
                                  )}
                                </div>
                              </td>
                            </tr>
                          )}
                        </Fragment>
                      );
                    })}
                  </tbody>
                </table>
              </div>

              <div className="principles-bar">
                {[
                  "Similarity search is performed in ChromaDB, not by Gemini",
                  "Only Top-K chunks are sent to Gemini, never full resumes",
                  "Vector Score is computed locally (0–10) using a weighted formula",
                  "Gemini generates the Final Score and structured summary",
                  "Results are stored in MongoDB Atlas and ranked by Final Score",
                  "Top 5 best matches are displayed to HR",
                ].map((p) => (
                  <div className="p-item" key={p}>
                    <i className="ti ti-circle-check" />
                    {p}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </Shell>
  );
}

function Sec({ label, txt, rec }) {
  return (
    <div className={`sec${rec ? " rec" : ""}`}>
      <div className="lbl">{label}</div>
      <div className="txt">{txt || "—"}</div>
    </div>
  );
}
