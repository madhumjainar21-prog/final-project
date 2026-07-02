"""LangChain orchestration: text splitting into 5 categories + embeddings.

This module implements two of the LangChain components from PRD v4.0 Sec 14:
  * Text Splitter — splits normalized resume/JD text into the 5 category chunks
    (Skills, Experience, Role, Technology, Education).
  * Embedding Layer — generates embeddings via a dedicated HuggingFace model.
    Gemini is NEVER the embedding model.
"""
from __future__ import annotations

import re

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config import CATEGORIES, settings
from app.logging_config import get_logger, log_event

logger = get_logger("langchain_pipeline")

# --- Embeddings singleton (loaded once; model download happens on first use). -
_embeddings = None


def get_embeddings():
    """Return a cached LangChain HuggingFace embedding model (never Gemini)."""
    global _embeddings
    if _embeddings is None:
        from langchain_huggingface import HuggingFaceEmbeddings

        log_event(logger, "loading embedding model", model=settings.embedding_model)
        _embeddings = HuggingFaceEmbeddings(
            model_name=settings.embedding_model,
            encode_kwargs={"normalize_embeddings": True},
        )
    return _embeddings


# ---------------------------------------------------------------------------
# Category classification heuristics.
# Heading keywords that map a resume/JD section to one of the 5 categories.
# ---------------------------------------------------------------------------
_CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "skills": [
        "skill", "skills", "core competenc", "competencies", "expertise",
        "proficienc", "strengths", "key skills", "technical skills",
    ],
    "experience": [
        "experience", "employment", "work history", "professional experience",
        "career", "work experience", "years of experience", "responsibilit",
    ],
    "role": [
        "role", "position", "title", "designation", "objective", "summary",
        "profile", "about", "job title", "seniority",
    ],
    "technology": [
        "technolog", "tech stack", "tools", "frameworks", "platforms",
        "languages", "stack", "environment", "software", "systems",
    ],
    "education": [
        "education", "academic", "qualification", "degree", "university",
        "college", "certification", "certificat", "b.tech", "b.e", "m.tech",
        "bachelor", "master", "phd", "diploma", "school",
    ],
}

# Content keywords used to classify body text lines that have no heading nearby.
_CONTENT_HINTS: dict[str, list[str]] = {
    "technology": [
        "python", "java", "javascript", "react", "angular", "vue", "node",
        "fastapi", "flask", "django", "spring", "kafka", "docker", "kubernetes",
        "aws", "azure", "gcp", "mongodb", "postgres", "mysql", "redis", "sql",
        "chromadb", "langchain", "tensorflow", "pytorch", "rest", "graphql",
        "microservice", "ci/cd", "terraform", "linux",
    ],
    "education": [
        "b.tech", "b.e", "m.tech", "bachelor", "master", "phd", "university",
        "college", "gpa", "cgpa", "graduated", "degree",
    ],
    "experience": [
        "years", "yrs", "managed", "led", "developed", "built", "designed",
        "implemented", "engineer at", "worked", "responsible for",
    ],
    "role": [
        "senior", "junior", "lead", "principal", "manager", "developer",
        "engineer", "architect", "analyst", "consultant", "specialist",
    ],
    "skills": [
        "proficient", "expertise", "strong", "familiar", "hands-on",
        "knowledge of", "experience with", "skilled",
    ],
}


def _heading_category(line: str) -> str | None:
    """If a line looks like a section heading, return its category else None."""
    low = line.strip().lower()
    if len(low) > 60:  # headings are short
        return None
    # A heading is usually short, may end with ':' and contains a category word.
    for category, keywords in _CATEGORY_KEYWORDS.items():
        for kw in keywords:
            if kw in low:
                return category
    return None


def _classify_line(line: str) -> str:
    """Classify a body line by content hints; default to 'experience'."""
    low = line.lower()
    scores = {cat: 0 for cat in CATEGORIES}
    for cat, hints in _CONTENT_HINTS.items():
        for hint in hints:
            if hint in low:
                scores[cat] += 1
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "experience"


def split_into_categories(text: str) -> dict[str, str]:
    """Split normalized text into the 5 category chunks.

    Strategy: walk the document line-by-line. Section headings switch the
    "current category". Lines under a heading inherit that category; lines with
    no active heading are classified by content hints. Finally, empty categories
    are backfilled with the most relevant classified content so every category
    has a usable chunk for retrieval.
    """
    buckets: dict[str, list[str]] = {cat: [] for cat in CATEGORIES}
    current: str | None = None

    for line in text.split("\n"):
        if not line.strip():
            continue
        heading = _heading_category(line)
        if heading:
            current = heading
            # The heading line itself is useful context for its category.
            buckets[heading].append(line.strip())
            continue
        if current:
            buckets[current].append(line.strip())
        else:
            buckets[_classify_line(line)].append(line.strip())

    result: dict[str, str] = {}
    all_text = text.strip()
    for cat in CATEGORIES:
        joined = "\n".join(buckets[cat]).strip()
        if not joined:
            # Backfill: pull content-classified lines for this category from the
            # whole document so no category chunk is empty.
            fallback = [
                ln.strip()
                for ln in all_text.split("\n")
                if ln.strip() and _classify_line(ln) == cat
            ]
            joined = "\n".join(fallback).strip()
        if not joined:
            # Last resort: use a trimmed version of the whole document.
            joined = all_text[: settings.max_chunk_chars * 2]
        result[cat] = joined

    log_event(logger, "split into categories",
              **{cat: len(result[cat]) for cat in CATEGORIES})
    return result


# A splitter available for very large category blocks (keeps chunks bounded).
_char_splitter = RecursiveCharacterTextSplitter(
    chunk_size=1000, chunk_overlap=100, separators=["\n\n", "\n", ". ", " ", ""]
)


def bound_chunk(text: str, max_chars: int | None = None) -> str:
    """Keep a single chunk bounded in size (used before embedding/storage)."""
    limit = max_chars or (settings.max_chunk_chars * 3)
    if len(text) <= limit:
        return text
    pieces = _char_splitter.split_text(text)
    return pieces[0][:limit] if pieces else text[:limit]
