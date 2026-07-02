"""Structured logging setup.

Every pipeline stage (parsing, chunking, embedding, retrieval, Gemini
evaluation, persistence) emits structured logs (PRD v4.0 Non-Functional:
Observability). We keep it dependency-free: a compact key=value formatter.
"""
from __future__ import annotations

import logging
import sys


class KeyValueFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        base = (
            f"ts={self.formatTime(record, '%Y-%m-%dT%H:%M:%S')} "
            f"level={record.levelname} "
            f"stage={getattr(record, 'stage', record.name)} "
            f"msg={record.getMessage()!r}"
        )
        extras = getattr(record, "extra_fields", None)
        if extras:
            base += " " + " ".join(f"{k}={v!r}" for k, v in extras.items())
        if record.exc_info:
            base += "\n" + self.formatException(record.exc_info)
        return base


def configure_logging() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(KeyValueFormatter())
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(logging.INFO)
    # Quiet noisy third-party loggers.
    for noisy in ("httpx", "chromadb", "sentence_transformers", "urllib3"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def get_logger(stage: str) -> logging.LoggerAdapter:
    """Return a logger whose records carry a `stage` field for observability."""
    logger = logging.getLogger(stage)
    return logging.LoggerAdapter(logger, {"stage": stage})


def log_event(logger: logging.LoggerAdapter, msg: str, **fields) -> None:
    """Emit an INFO log line with structured extra fields."""
    logger.info(msg, extra={"stage": logger.extra.get("stage"), "extra_fields": fields})
