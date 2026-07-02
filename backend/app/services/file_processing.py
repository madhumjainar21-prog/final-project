"""File Processing Service (PRD v4.0 Sec 13).

Responsibilities:
  * Validate uploaded files by extension AND file signature (not extension alone).
  * Extract text via LangChain document loaders (PDF/DOC/DOCX).
  * Normalize all three formats into ONE canonical plain-text representation
    before any chunking or embedding occurs.

Distinct, descriptive errors are raised so the API can map them to explicit
error codes (unsupported format / oversized file / parsing failure).
"""
from __future__ import annotations

import os
import re
import tempfile

import filetype

from app.config import settings
from app.logging_config import get_logger, log_event

logger = get_logger("file_processing")

# Allowed extensions and their canonical MIME signatures.
ALLOWED_EXTENSIONS = {".pdf", ".doc", ".docx"}

# Accepted detected extensions per logical format. The `filetype` library may
# report a specific Office type ("docx"/"doc") or fall back to the generic
# container ("zip" for OOXML, "ole"/"cfb" for legacy binary Office).
_ALLOWED_DETECTED = {
    ".pdf": {"pdf"},
    ".docx": {"docx", "zip"},
    ".doc": {"doc", "ole", "cfb", "zip"},  # zip/ole tolerated; None also tolerated below
}


class UnsupportedFormatError(Exception):
    """Raised when the file type/extension/signature is not PDF/DOC/DOCX."""


class OversizedFileError(Exception):
    """Raised when the file exceeds the configured size limit."""


class ParsingError(Exception):
    """Raised when text extraction fails after retries."""


def validate_upload(filename: str, content: bytes) -> str:
    """Validate an uploaded file. Returns the lowercase extension on success.

    Raises OversizedFileError / UnsupportedFormatError with descriptive messages.
    """
    ext = os.path.splitext(filename or "")[1].lower()

    if len(content) > settings.max_upload_bytes:
        raise OversizedFileError(
            f"File is {len(content) / (1024 * 1024):.1f} MB; the limit is "
            f"{settings.max_upload_mb} MB."
        )
    if len(content) == 0:
        raise UnsupportedFormatError("Uploaded file is empty.")

    if ext not in ALLOWED_EXTENSIONS:
        raise UnsupportedFormatError(
            f"Unsupported extension '{ext or '(none)'}'. Allowed: PDF, DOC, DOCX."
        )

    # Signature check — guard against spoofed extensions. We compare the DETECTED
    # extension against the set allowed for the declared extension.
    kind = filetype.guess(content)
    detected_ext = kind.extension if kind else None
    detected_mime = kind.mime if kind else None
    allowed = _ALLOWED_DETECTED[ext]

    # PDF must positively match. For .doc/.docx we also tolerate an undetected
    # signature (None), since some legitimate Office files aren't matched.
    signature_ok = detected_ext in allowed or (ext in (".doc", ".docx") and detected_ext is None)
    if not signature_ok:
        raise UnsupportedFormatError(
            f"File content ({detected_mime or 'unknown'}) does not match a valid "
            f"{ext.lstrip('.').upper()} signature."
        )

    log_event(logger, "upload validated", filename=filename, ext=ext,
              detected=detected_mime, size_bytes=len(content))
    return ext


# ---------------------------------------------------------------------------
# LangChain document loaders — extract raw text per format.
# ---------------------------------------------------------------------------
def _load_pdf(path: str) -> str:
    from langchain_community.document_loaders import PyPDFLoader

    docs = PyPDFLoader(path).load()
    return "\n".join(d.page_content for d in docs)


def _load_docx(path: str) -> str:
    from langchain_community.document_loaders import Docx2txtLoader

    docs = Docx2txtLoader(path).load()
    return "\n".join(d.page_content for d in docs)


def _load_doc(path: str) -> str:
    """Legacy .doc extraction.

    True binary .doc parsing needs external tooling (antiword/libreoffice). For
    this MVP we attempt the docx2txt path first (works for mislabeled OOXML),
    then a best-effort latin-1 text scrape of the OLE stream.
    """
    try:
        return _load_docx(path)
    except Exception:  # noqa: BLE001
        with open(path, "rb") as fh:
            raw = fh.read()
        text = raw.decode("latin-1", errors="ignore")
        # Keep only printable-ish runs; strips OLE binary noise.
        text = re.sub(r"[^\x09\x0a\x0d\x20-\x7e]+", " ", text)
        if len(text.strip()) < 40:
            raise ParsingError("Could not extract readable text from legacy .doc file.")
        return text


_LOADERS = {".pdf": _load_pdf, ".docx": _load_docx, ".doc": _load_doc}


# ---------------------------------------------------------------------------
# Normalization pipeline (PRD v4.0 Sec 13.2).
# ---------------------------------------------------------------------------
_PAGE_NUMBER_RE = re.compile(r"^\s*(page\s+)?\d+\s*(of\s+\d+)?\s*$", re.IGNORECASE)
_BULLET_RE = re.compile(r"^[•●▪‣⁃∙\-\*–—•·]+\s*")


def normalize_text(raw: str) -> str:
    """Produce a single canonical plain-text document from any source format."""
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    # Normalize common unicode bullets/dashes to plain hyphen bullets.
    text = text.replace("•", "- ").replace("●", "- ").replace("–", "-")

    out_lines: list[str] = []
    for line in text.split("\n"):
        stripped = line.strip()
        if not stripped:
            out_lines.append("")
            continue
        # Strip page numbers / "Page X of Y" footer artifacts.
        if _PAGE_NUMBER_RE.match(stripped):
            continue
        stripped = _BULLET_RE.sub("", stripped)
        stripped = re.sub(r"[ \t]+", " ", stripped)
        out_lines.append(stripped)

    # Collapse 3+ blank lines into a single paragraph break.
    normalized = "\n".join(out_lines)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized).strip()
    return normalized


def extract_and_normalize(path: str, ext: str) -> str:
    """Load a file via the appropriate LangChain loader and normalize it.

    Retries parsing up to `PARSE_MAX_RETRIES` times before surfacing an error
    (PRD v4.0 Non-Functional: Reliability).
    """
    loader = _LOADERS.get(ext)
    if loader is None:
        raise UnsupportedFormatError(f"No loader for extension '{ext}'.")

    attempts = settings.parse_max_retries + 1
    last_exc: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            raw = loader(path)
            normalized = normalize_text(raw)
            if len(normalized.strip()) < 20:
                raise ParsingError("Extracted text was empty or too short to process.")
            log_event(logger, "parsed and normalized", ext=ext, attempt=attempt,
                      chars=len(normalized))
            return normalized
        except ParsingError as exc:
            last_exc = exc
            log_event(logger, "parse attempt failed", ext=ext, attempt=attempt, error=str(exc))
        except Exception as exc:  # noqa: BLE001
            last_exc = ParsingError(f"Loader failed: {exc}")
            log_event(logger, "parse attempt errored", ext=ext, attempt=attempt, error=str(exc))

    raise last_exc or ParsingError("Unknown parsing failure.")


def save_upload(content: bytes, filename: str, subdir: str) -> str:
    """Persist the original file to server file storage. Returns the saved path.

    Only original source files live here — never chunks/embeddings (PRD Sec 16.3).
    """
    dest_dir = os.path.join(settings.file_storage_dir, subdir)
    os.makedirs(dest_dir, exist_ok=True)
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", os.path.basename(filename) or "upload")
    # Prefix with a short uniquifier to avoid collisions without an external clock dep.
    fd, tmp_path = tempfile.mkstemp(prefix="", suffix="_" + safe_name, dir=dest_dir)
    with os.fdopen(fd, "wb") as fh:
        fh.write(content)
    return tmp_path
