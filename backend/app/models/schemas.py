"""Pydantic schemas: API request/response models and the Gemini output contract."""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


# =============================================================================
# Response envelope — every endpoint returns { status, data, error }
# =============================================================================
class Envelope(BaseModel):
    status: Literal["success", "error"] = "success"
    data: Any | None = None
    error: dict | None = None


def ok(data: Any = None) -> dict:
    return {"status": "success", "data": data, "error": None}


def err(code: str, message: str) -> dict:
    return {"status": "error", "data": None, "error": {"code": code, "message": message}}


# =============================================================================
# Auth
# =============================================================================
class LoginRequest(BaseModel):
    # Password is accepted for UI parity with the prototype but is NOT verified
    # (auth intentionally omitted for this build phase — see routers/auth.py).
    user_id: str
    password: Optional[str] = None


class LoginResponse(BaseModel):
    role: Literal["employee", "hr"]
    employee_id: str
    user_name: str


# =============================================================================
# Extracted resume info (per-category)
# =============================================================================
class ExtractedInfo(BaseModel):
    skills: str = ""
    experience: str = ""
    role: str = ""
    technology: str = ""
    education: str = ""


# =============================================================================
# Gemini output contract (validated by the LangChain output parser)
# =============================================================================
class GeminiSummary(BaseModel):
    skills_match: str
    experience_alignment: str
    technology_alignment: str
    role_alignment: str
    education_alignment: str
    recommendation: str


class GeminiEvaluation(BaseModel):
    final_score: float = Field(ge=0, le=10)
    summary: GeminiSummary


# =============================================================================
# HR results
# =============================================================================
class CandidateResult(BaseModel):
    rank: int
    employee_id: str
    employee_name: str
    job_id: str
    vector_score: float
    final_score: float
    category_scores: dict[str, int]
    structured_summary: GeminiSummary


class ScoreBreakdown(BaseModel):
    employee_id: str
    employee_name: str
    job_id: str
    category_scores: dict[str, int]
    vector_score: float
    final_score: float
