"""Matching & scoring orchestration (PRD v4.0 Sec 7.4, 18, 19, 20, 24).

End-to-end convergence pipeline, orchestrated through LangChain/ChromaDB/Gemini:
  1. Retrieve per-category cosine similarities across the full employee pool
     (ChromaDB via LangChain retriever).
  2. Compute the deterministic, local, weighted Vector Score per employee.
  3. Shortlist the Top-K highest Vector-Score employees for Gemini evaluation.
  4. For each shortlisted employee, retrieve Top-K chunks (never the full resume).
  5. Call Gemini (via LangChain) for the Final Score + structured summary.
  6. Persist to MongoDB Atlas (employee_matches), rank by Final Score desc,
     tie-break by Vector Score, and return the Top 5.

Runs asynchronously with a job/status pattern so the HTTP request returns fast.
"""
from __future__ import annotations

import asyncio
import datetime as dt

from app.config import settings
from app.db.mongo import jobs_col, matches_col
from app.logging_config import get_logger, log_event
from app.services import gemini_eval, scoring, vector_store

logger = get_logger("matching")

# In-memory job status for fast polling; mirrored into the jobs collection.
# status ∈ {processing, completed, failed}
_job_status: dict[str, dict] = {}


def get_status(job_id: str) -> dict | None:
    return _job_status.get(job_id)


def set_status(job_id: str, status: str, **extra) -> None:
    _job_status[job_id] = {"status": status, **extra}


def _now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


async def run_matching(job_id: str) -> None:
    """Background task: execute the full matching pipeline for a job."""
    set_status(job_id, "processing", stage="starting")
    try:
        job = await jobs_col().find_one({"job_id": job_id})
        if not job:
            set_status(job_id, "failed", error="Job not found.")
            return

        jd_category_texts: dict[str, str] = job.get("jd_category_texts") or {}
        if not jd_category_texts:
            set_status(job_id, "failed", error="Job description was not parsed.")
            await jobs_col().update_one(
                {"job_id": job_id}, {"$set": {"match_status": "failed"}}
            )
            return

        await jobs_col().update_one(
            {"job_id": job_id}, {"$set": {"match_status": "processing"}}
        )

        # --- Step 1: per-category similarity across the whole pool (ChromaDB) --
        set_status(job_id, "processing", stage="similarity_search")
        per_employee = await asyncio.to_thread(
            vector_store.category_scores_across_pool, jd_category_texts
        )

        if not per_employee:
            # No resumes indexed yet.
            set_status(job_id, "completed", stage="no_candidates", results=0)
            await jobs_col().update_one(
                {"job_id": job_id}, {"$set": {"match_status": "completed"}}
            )
            log_event(logger, "matching completed with no candidates", job_id=job_id)
            return

        # --- Step 2: deterministic local Vector Score per employee ------------
        set_status(job_id, "processing", stage="vector_scoring")
        scored: list[dict] = []
        for emp_id, info in per_employee.items():
            sims = info["sims"]
            scored.append(
                {
                    "employee_id": emp_id,
                    "employee_name": info["name"],
                    "sims": sims,
                    "vector_score": scoring.compute_vector_score(sims),
                    "category_scores": scoring.to_category_scores(sims),
                }
            )

        # --- Step 3: Top-K candidate shortlist for Gemini ---------------------
        scored.sort(key=lambda x: x["vector_score"], reverse=True)
        shortlist = scored[: settings.top_k_candidates]
        log_event(logger, "shortlisted candidates", job_id=job_id,
                  pool=len(scored), shortlist=len(shortlist))

        # --- Step 4 + 5: Top-K chunk retrieval + Gemini evaluation ------------
        set_status(job_id, "processing", stage="gemini_evaluation",
                   total=len(shortlist), done=0)

        # Clear any prior matches for this job (idempotent re-runs).
        await matches_col().delete_many({"job_id": job_id})

        evaluated: list[dict] = []
        for i, cand in enumerate(shortlist, start=1):
            resume_chunks = await asyncio.to_thread(
                vector_store.top_chunks_for_employee,
                cand["employee_id"],
                jd_category_texts,
                settings.top_k_chunks_per_category,
            )
            evaluation = await asyncio.to_thread(
                gemini_eval.evaluate_candidate,
                employee_id=cand["employee_id"],
                employee_name=cand["employee_name"],
                vector_score=cand["vector_score"],
                jd_category_texts=jd_category_texts,
                resume_chunks=resume_chunks,
            )
            set_status(job_id, "processing", stage="gemini_evaluation",
                       total=len(shortlist), done=i)
            if evaluation is None:
                # Candidate fails cleanly; skip persistence.
                continue

            match_doc = {
                "employee_id": cand["employee_id"],
                "employee_name": cand["employee_name"],
                "job_id": job_id,
                "vector_score": cand["vector_score"],
                "final_score": round(float(evaluation.final_score), 2),
                "category_scores": cand["category_scores"],
                "structured_summary": evaluation.summary.model_dump(),
                "created_at": _now(),
            }
            await matches_col().insert_one({k: v for k, v in match_doc.items()})
            evaluated.append(match_doc)

        # --- Step 6: ranking (Final desc, tie-break Vector) -------------------
        evaluated.sort(
            key=lambda m: (m["final_score"], m["vector_score"]), reverse=True
        )
        set_status(job_id, "completed", stage="done", results=len(evaluated))
        await jobs_col().update_one(
            {"job_id": job_id}, {"$set": {"match_status": "completed"}}
        )
        log_event(logger, "matching completed", job_id=job_id,
                  evaluated=len(evaluated))

    except Exception as exc:  # noqa: BLE001
        logger.exception("matching pipeline failed")
        set_status(job_id, "failed", error=str(exc))
        try:
            await jobs_col().update_one(
                {"job_id": job_id}, {"$set": {"match_status": "failed"}}
            )
        except Exception:  # noqa: BLE001
            pass


async def get_ranked_results(job_id: str, limit: int) -> list[dict]:
    """Fetch persisted matches for a job, ranked by Final Score desc (tie-break
    Vector Score), limited to the Top N."""
    cursor = (
        matches_col()
        .find({"job_id": job_id}, {"_id": 0})
        .sort([("final_score", -1), ("vector_score", -1)])
        .limit(limit)
    )
    return [doc async for doc in cursor]
