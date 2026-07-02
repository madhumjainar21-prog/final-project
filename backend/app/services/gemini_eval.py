"""Gemini evaluation via LangChain (PRD v4.0 Sec 20).

Gemini is used EXCLUSIVELY for evaluation + structured summary generation. It
never performs retrieval, embedding, similarity search, or Vector Score
calculation. This module builds the payload from a versioned LangChain prompt
template, invokes Gemini through langchain-google-genai, and validates the JSON
response with a LangChain output parser (retry once on malformed output).
"""
from __future__ import annotations

from app.config import CATEGORIES, settings
from app.logging_config import get_logger, log_event
from app.models.schemas import GeminiEvaluation, GeminiSummary

logger = get_logger("gemini_eval")

PROMPT_VERSION = "v1"

# --- Versioned, concise prompt template (token-efficient; PRD Sec 14.1) ------
_SYSTEM_INSTRUCTIONS = """You are an expert technical recruiter evaluating an internal candidate against a job description.
You are given ONLY retrieved category chunks from the candidate's resume (never the full resume), the job description by category, the candidate's identity, and a precomputed Vector Score.

Your job:
1. Judge whether the retrieved content reflects substantive alignment (not superficial keyword overlap).
2. Produce a Final Score from 0 to 10 (one decimal), informed by — but not merely copying — the Vector Score.
3. Produce a STRUCTURED, card-style summary. Each field must be specific, professional, HR-friendly, and scannable. Do NOT echo the job description verbatim. Do NOT write a single long paragraph for the whole summary.

Return ONLY a JSON object matching this exact schema (no markdown, no commentary):
{format_instructions}"""

_HUMAN_TEMPLATE = """CANDIDATE: {employee_name} (ID: {employee_id})
PRECOMPUTED VECTOR SCORE (0-10, local/deterministic): {vector_score}

JOB DESCRIPTION BY CATEGORY:
{jd_block}

RETRIEVED RESUME CHUNKS BY CATEGORY (Top-K only, never the full resume):
{resume_block}

Evaluate the match and return the JSON object now."""


def _compress(text: str) -> str:
    """Context compression: trim a chunk to the most salient leading content
    to minimize Gemini token usage (PRD Sec 14 — Context Compression)."""
    text = " ".join(text.split())
    limit = settings.max_chunk_chars
    if len(text) <= limit:
        return text
    trimmed = text[:limit]
    # Cut at the last sentence boundary for cleaner context.
    for sep in (". ", "; ", ", "):
        idx = trimmed.rfind(sep)
        if idx > limit * 0.5:
            return trimmed[: idx + 1]
    return trimmed


def _format_block(category_map: dict[str, list[str]] | dict[str, str]) -> str:
    lines = []
    for cat in CATEGORIES:
        val = category_map.get(cat, "")
        if isinstance(val, list):
            joined = " | ".join(_compress(v) for v in val if v)
        else:
            joined = _compress(val)
        lines.append(f"- {cat.capitalize()}: {joined or '(none provided)'}")
    return "\n".join(lines)


_llm = None
_chain = None
_parser = None


def _build_chain():
    """Lazily construct the LangChain LCEL chain: prompt -> Gemini -> parser."""
    global _llm, _chain, _parser
    if _chain is not None:
        return _chain, _parser

    from langchain_core.output_parsers import PydanticOutputParser
    from langchain_core.prompts import ChatPromptTemplate
    from langchain_google_genai import ChatGoogleGenerativeAI

    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is not set — cannot call Gemini.")

    _parser = PydanticOutputParser(pydantic_object=GeminiEvaluation)
    prompt = ChatPromptTemplate.from_messages(
        [("system", _SYSTEM_INSTRUCTIONS), ("human", _HUMAN_TEMPLATE)]
    ).partial(format_instructions=_parser.get_format_instructions())

    _llm = ChatGoogleGenerativeAI(
        model=settings.gemini_model,
        google_api_key=settings.gemini_api_key,
        temperature=0.2,
    )
    _chain = prompt | _llm | _parser
    log_event(logger, "gemini chain built", model=settings.gemini_model,
              prompt_version=PROMPT_VERSION)
    return _chain, _parser


def evaluate_candidate(
    *,
    employee_id: str,
    employee_name: str,
    vector_score: float,
    jd_category_texts: dict[str, str],
    resume_chunks: dict[str, list[str]],
) -> GeminiEvaluation | None:
    """Evaluate one candidate via Gemini. Retries once on malformed output,
    then returns None (candidate fails cleanly — PRD Sec 20.4)."""
    chain, _ = _build_chain()
    payload = {
        "employee_id": employee_id,
        "employee_name": employee_name,
        "vector_score": vector_score,
        "jd_block": _format_block(jd_category_texts),
        "resume_block": _format_block(resume_chunks),
    }

    for attempt in (1, 2):  # one automatic retry with the same payload
        try:
            result: GeminiEvaluation = chain.invoke(payload)
            log_event(logger, "gemini evaluated", employee_id=employee_id,
                      final_score=result.final_score, attempt=attempt)
            return result
        except Exception as exc:  # noqa: BLE001
            log_event(logger, "gemini evaluation failed", employee_id=employee_id,
                      attempt=attempt, error=str(exc))
    return None
