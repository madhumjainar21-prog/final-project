// Shared component library reused across both portals (PRD v4.0 Sec 11).

export const CATEGORY_WEIGHTS = [
  { key: "skills", label: "Skills Match", weight: 35 },
  { key: "experience", label: "Experience Match", weight: 25 },
  { key: "technology", label: "Technology Match", weight: 20 },
  { key: "role", label: "Role Match", weight: 15 },
  { key: "education", label: "Education Match", weight: 5 },
];

export function initials(name) {
  if (!name) return "?";
  const parts = name.trim().split(/\s+/);
  return (parts[0][0] + (parts[1] ? parts[1][0] : "")).toUpperCase();
}

export function StatusBadge({ kind = "idle", icon, children }) {
  return (
    <span className={`badge-status ${kind}`}>
      {icon && <i className={`ti ${icon}`} />}
      {children}
    </span>
  );
}

export function ProgressBar({ pct, text }) {
  return (
    <div className="progress-wrap">
      <div className="progress-track">
        <div className="progress-fill" style={{ width: `${pct}%` }} />
      </div>
      <div className="progress-label">
        <span>{text}</span>
        <span>{Math.round(pct)}%</span>
      </div>
    </div>
  );
}

export function ErrorAlert({ message }) {
  if (!message) return null;
  return (
    <div className="alert-error">
      <i className="ti ti-alert-circle" />
      <span>{message}</span>
    </div>
  );
}

export function FileRow({ file, icon = "ti-file-text", onRemove }) {
  return (
    <div className="file-row">
      <div className="ficon">
        <i className={`ti ${icon}`} />
      </div>
      <div>
        <div className="fname">{file.name}</div>
        <div className="fsize">{(file.size / 1024).toFixed(0)} KB</div>
      </div>
      {onRemove && (
        <div className="remove" onClick={onRemove} title="Remove">
          <i className="ti ti-x" />
        </div>
      )}
    </div>
  );
}

// Expandable per-category score breakdown (powers "View Scoring", PRD Sec 22.4).
export function ScoreBars({ categoryScores, vectorScore, finalScore }) {
  return (
    <div>
      {CATEGORY_WEIGHTS.map((cat) => {
        const pct = categoryScores?.[cat.key] ?? 0;
        return (
          <div className="score-row" key={cat.key}>
            <div className="cat-label">
              <b>{cat.label}</b>
              <br />
              <span className="cat-weight">{cat.weight}% weight</span>
            </div>
            <div className="score-bar-track">
              <div className="score-bar-fill" style={{ width: `${pct}%` }} />
            </div>
            <div className="cat-pct">{pct}%</div>
          </div>
        );
      })}
      <div className="score-final-row">
        <div className="sf">
          Vector score &nbsp;<b>{Number(vectorScore).toFixed(2)} / 10</b>
        </div>
        <div className="sf">
          Final score &nbsp;<b>{Number(finalScore).toFixed(2)} / 10</b>
        </div>
      </div>
    </div>
  );
}
