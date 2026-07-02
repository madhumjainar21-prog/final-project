import { useRef, useState } from "react";

// Shared upload widget: drag-and-drop or browse, restricted to PDF/DOC/DOCX
// (PRD v4.0 Sec 13.1 / 22.2). Client-side extension guard; the backend
// re-validates by signature.
const ACCEPT = ".pdf,.doc,.docx";
const ALLOWED = [".pdf", ".doc", ".docx"];

export default function UploadDropzone({ onFileSelected, label, sub }) {
  const inputRef = useRef(null);
  const [drag, setDrag] = useState(false);

  const handleFiles = (files) => {
    if (!files || !files.length) return;
    const file = files[0];
    const ext = "." + file.name.split(".").pop().toLowerCase();
    if (!ALLOWED.includes(ext)) {
      onFileSelected(null, `Unsupported file type "${ext}". Please choose a PDF, DOC, or DOCX.`);
      return;
    }
    onFileSelected(file, null);
  };

  return (
    <div
      className={`dropzone${drag ? " drag" : ""}`}
      onClick={() => inputRef.current?.click()}
      onDragOver={(e) => {
        e.preventDefault();
        setDrag(true);
      }}
      onDragLeave={() => setDrag(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDrag(false);
        handleFiles(e.dataTransfer.files);
      }}
    >
      <input
        ref={inputRef}
        type="file"
        accept={ACCEPT}
        onChange={(e) => handleFiles(e.target.files)}
      />
      <i className="ti ti-cloud-upload" />
      <div className="label">{label}</div>
      <div className="sub">{sub || "PDF, DOC or DOCX — up to 10 MB"}</div>
    </div>
  );
}
