# NOTE: No RBAC/auth guards (intentionally omitted this phase). The uploader is
# identified by the explicit `uploaded_by` request parameter supplied by the
# frontend — NOT from a token. Every endpoint here is open.
from __future__ import annotations

import asyncio
import datetime as dt
import uuid

from fastapi import APIRouter, BackgroundTasks, File, Form, Query, UploadFile
from fastapi.responses import JSONResponse

from app.db.mongo import jobs_col, matches_col
from app.logging_config import get_logger, log_event
from app.models.schemas import err, ok
from app.services import file_processing as fp
from app.services import langchain_pipeline, matching, vector_store

logger = get_logger("hr")

router = APIRouter(prefix="/hr", tags=["hr"])


def _now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


@router.post("/jobs")
async def upload_job(
    background: BackgroundTasks,
    uploaded_by: str = Form(...),
    title: str | None = Form(None),
    file: UploadFile = File(...),
):
    """Upload a Job Description (PDF/DOC/DOCX), parse + chunk it into the 5
    categories, and persist to MongoDB. Returns a job_id used to trigger match."""
    content = await file.read()

    try:
        ext = fp.validate_upload(file.filename, content)
    except fp.OversizedFileError as exc:
        return JSONResponse(status_code=413, content=err("OVERSIZED_FILE", str(exc)))
    except fp.UnsupportedFormatError as exc:
        return JSONResponse(status_code=415, content=err("UNSUPPORTED_FORMAT", str(exc)))

    saved_path = fp.save_upload(content, file.filename, subdir="jobs")

    try:
        normalized = await asyncio.to_thread(fp.extract_and_normalize, saved_path, ext)
    except fp.ParsingError as exc:
        return JSONResponse(status_code=422, content=err("PARSING_FAILURE", str(exc)))

    jd_category_texts = await asyncio.to_thread(
        langchain_pipeline.split_into_categories, normalized
    )

    job_id = "job-" + uuid.uuid4().hex[:6]
    job_doc = {
        "job_id": job_id,
        "title": title or (file.filename or "Job Description"),
        "uploaded_by": uploaded_by,
        "file_path": saved_path,
        "jd_category_texts": jd_category_texts,
        "match_status": "not_started",
        "created_at": _now(),
    }
    await jobs_col().insert_one({k: v for k, v in job_doc.items()})
    log_event(logger, "job uploaded", job_id=job_id, uploaded_by=uploaded_by)

    return JSONResponse(
        content=ok(
            {
                "job_id": job_id,
                "title": job_doc["title"],
                "parsed": True,
                "match_status": "not_started",
            }
        )
    )


@router.get("/jobs")
async def list_jobs():
    """List uploaded jobs (most recent first)."""
    cursor = (
        jobs_col()
        .find({}, {"_id": 0, "jd_category_texts": 0, "file_path": 0})
        .sort([("created_at", -1)])
        .limit(100)
    )
    jobs = [doc async for doc in cursor]
    for j in jobs:
        ca = j.get("created_at")
        if isinstance(ca, dt.datetime):
            j["created_at"] = ca.isoformat()
    return ok(jobs)


@router.post("/jobs/{job_id}/match")
async def trigger_match(job_id: str, background: BackgroundTasks):
    """Trigger the (long-running) matching pipeline asynchronously."""
    job = await jobs_col().find_one({"job_id": job_id})
    if not job:
        return JSONResponse(status_code=404, content=err("JOB_NOT_FOUND", "Job not found."))

    matching.set_status(job_id, "processing", stage="queued")
    background.add_task(matching.run_matching, job_id)
    log_event(logger, "match triggered", job_id=job_id)
    return ok({"job_id": job_id, "status": "processing"})


@router.get("/jobs/{job_id}/status")
async def match_status(job_id: str):
    """Poll matching status: processing | completed | failed."""
    status = matching.get_status(job_id)
    if status is None:
        job = await jobs_col().find_one({"job_id": job_id}, {"_id": 0, "match_status": 1})
        if not job:
            return JSONResponse(status_code=404, content=err("JOB_NOT_FOUND", "Job not found."))
        ms = job.get("match_status", "not_started")
        mapped = {"not_started": "not_started", "processing": "processing",
                  "completed": "completed", "failed": "failed"}.get(ms, ms)
        return ok({"job_id": job_id, "status": mapped})
    return ok({"job_id": job_id, **status})


def _serialize_match(doc: dict, rank: int) -> dict:
    return {
        "rank": rank,
        "employee_id": doc["employee_id"],
        "employee_name": doc["employee_name"],
        "job_id": doc["job_id"],
        "vector_score": round(float(doc["vector_score"]), 2),
        "final_score": round(float(doc["final_score"]), 2),
        "category_scores": doc.get("category_scores", {}),
        "structured_summary": doc.get("structured_summary", {}),
    }


@router.get("/jobs/{job_id}/results")
async def get_results(job_id: str):
    """Return the Top N (default 5) ranked candidates for a job."""
    from app.config import settings

    matches = await matching.get_ranked_results(job_id, settings.top_n_results)
    results = [_serialize_match(m, i + 1) for i, m in enumerate(matches)]
    return ok({"job_id": job_id, "count": len(results), "results": results})


@router.get("/jobs/{job_id}/results/{employee_id}")
async def get_candidate_detail(job_id: str, employee_id: str):
    """Detailed match result for a single candidate."""
    doc = await matches_col().find_one(
        {"job_id": job_id, "employee_id": employee_id}, {"_id": 0}
    )
    if not doc:
        return JSONResponse(
            status_code=404, content=err("MATCH_NOT_FOUND", "No match for that candidate.")
        )
    return ok(_serialize_match(doc, rank=0))


@router.get("/jobs/{job_id}/scores")
async def get_scores(job_id: str, employee_id: str | None = Query(None)):
    """Per-category score breakdown powering 'View Scoring'.

    Returns a list of breakdowns (one per persisted candidate), optionally
    filtered to a single employee_id.
    """
    query = {"job_id": job_id}
    if employee_id:
        query["employee_id"] = employee_id
    cursor = matches_col().find(query, {"_id": 0}).sort([("final_score", -1)])
    breakdowns = []
    async for doc in cursor:
        breakdowns.append(
            {
                "employee_id": doc["employee_id"],
                "employee_name": doc["employee_name"],
                "job_id": job_id,
                "category_scores": doc.get("category_scores", {}),
                "vector_score": round(float(doc["vector_score"]), 2),
                "final_score": round(float(doc["final_score"]), 2),
            }
        )
    return ok({"job_id": job_id, "scores": breakdowns})


@router.get("/dashboard")
async def dashboard():
    """Dashboard statistics for the HR portal."""
    total_jobs = await jobs_col().count_documents({})
    total_matches = await matches_col().count_documents({})
    indexed_employees = await asyncio.to_thread(vector_store.count_employees)
    recent_cursor = (
        jobs_col()
        .find({}, {"_id": 0, "job_id": 1, "title": 1, "match_status": 1, "created_at": 1})
        .sort([("created_at", -1)])
        .limit(5)
    )
    recent = [doc async for doc in recent_cursor]
    for j in recent:
        ca = j.get("created_at")
        if isinstance(ca, dt.datetime):
            j["created_at"] = ca.isoformat()
    return ok(
        {
            "total_jobs": total_jobs,
            "total_matches": total_matches,
            "indexed_employees": indexed_employees,
            "recent_jobs": recent,
        }
    )
