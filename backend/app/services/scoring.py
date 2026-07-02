"""Vector Score calculation — deterministic, local, pre-Gemini (PRD v4.0 Sec 18).

Vector Score = (Skills_sim x 0.35 + Experience_sim x 0.25 + Technology_sim x 0.20
               + Role_sim x 0.15 + Education_sim x 0.05) x 10

Each *_sim is the cosine similarity (0..1) between the JD category embedding and
the employee's best-matching resume chunk for that category. Gemini NEVER
calculates this value.
"""
from __future__ import annotations

from app.config import CATEGORIES, settings


def compute_vector_score(sims: dict[str, float]) -> float:
    """Weighted 0..10 vector score from the 5 category cosine similarities."""
    weights = settings.category_weights
    weighted = sum(sims.get(cat, 0.0) * weights[cat] for cat in CATEGORIES)
    return round(weighted * 10.0, 2)


def to_category_scores(sims: dict[str, float]) -> dict[str, int]:
    """Scale per-category cosine similarities (0..1) to 0..100 for the UI bars."""
    return {cat: int(round(max(0.0, min(1.0, sims.get(cat, 0.0))) * 100)) for cat in CATEGORIES}
