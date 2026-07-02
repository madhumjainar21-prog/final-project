# NOTE: No RBAC/auth guards (intentionally omitted this phase). The acting
# employee is identified by the explicit `employee_id` request parameter that
# the frontend supplies from the value it received at login — NOT from a token.
from __future__ import annotations

import asyncio
import datetime as dt

from fastapi import APIRouter, File, Form, Query, UploadFile
from fastapi.responses import JSONResponse

from app.db.mongo import users_col
from app.logging_config import get_logger, log_event
from app.models.schemas import err, ok
from app.services import file_processing as fp
from app.services import langchain_pipeline, vector_store

logger = get_logger("employee")

router = APIRouter(prefix="/employee", tags=["employee"])


def _now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


async def _resolve_employee_name(employee_id: str) -> str:
    user = await users_col().find_one({"employee_id": employee_id})
    if not user:
        user = await users_col().find_one({"user_id": {"$regex": f"^{employee_id}@"}})
    return user.get("user_name", employee_id) if user else employee_id


async def _process_resume(employee_id: str, file: UploadFile) -> JSONResponse:
    """Shared logic for POST (first upload) and PUT (update). store_employee_chunks
    performs delete-before-insert, so both paths re-index correctly."""
    content = await file.read()

    # --- Validation (distinct error codes) ---
    try:
        ext = fp.validate_upload(file.filename, content)
    except fp.OversizedFileError as exc:
        return JSONResponse(status_code=413, content=err("OVERSIZED_FILE", str(exc)))
    except fp.UnsupportedFormatError as exc:
        return JSONResponse(status_code=415, content=err("UNSUPPORTED_FORMAT", str(exc)))

    # --- Persist original file to server file storage ---
    saved_path = fp.save_upload(content, file.filename, subdir=f"resumes/{employee_id}")

    # --- Parse + normalize (LangChain loaders), offloaded to a worker thread ---
    try:
        normalized = await asyncio.to_thread(fp.extract_and_normalize, saved_path, ext)
    except fp.ParsingError as exc:
        return JSONResponse(status_code=422, content=err("PARSING_FAILURE", str(exc)))

    # --- Split into 5 category chunks + embed + store in ChromaDB ---
    category_texts = await asyncio.to_thread(
        langchain_pipeline.split_into_categories, normalized
    )
    employee_name = await _resolve_employee_name(employee_id)
    stored = await asyncio.to_thread(
        vector_store.store_employee_chunks, employee_id, employee_name, category_texts
    )

    # --- Record resume status metadata in MongoDB (users collection) ---
    await users_col().update_one(
        {"employee_id": employee_id},
        {
            "$set": {
                "resume_status": "Uploaded and processed",
                "resume_filename": file.filename,
                "resume_updated_at": _now(),
            }
        },
        upsert=False,
    )

    log_event(logger, "resume processed", employee_id=employee_id, chunks=stored)
    return JSONResponse(
        content=ok(
            {
                "employee_id": employee_id,
                "employee_name": employee_name,
                "chunks_stored": stored,
                "filename": file.filename,
                "extracted": category_texts,
                "resume_status": "Uploaded and processed",
            }
        )
    )


@router.post("/resume")
async def upload_resume(
    employee_id: str = Form(...),
    file: UploadFile = File(...),
):
    """First-time resume upload. Accepts PDF/DOC/DOCX."""
    return await _process_resume(employee_id, file)


@router.put("/resume")
async def update_resume(
    employee_id: str = Form(...),
    file: UploadFile = File(...),
):
    """Replace an existing resume — prior ChromaDB chunks for this employee_id
    are deleted before the new content is stored (PRD Sec 16.4)."""
    return await _process_resume(employee_id, file)


@router.get("/profile")
async def get_profile(employee_id: str = Query(...)):
    """Return basic account details + resume status."""
    user = await users_col().find_one({"employee_id": employee_id}, {"_id": 0})
    if not user:
        return JSONResponse(
            status_code=404, content=err("USER_NOT_FOUND", "Employee not found.")
        )
    updated_at = user.get("resume_updated_at")
    return ok(
        {
            "employee_id": employee_id,
            "user_id": user.get("user_id"),
            "user_name": user.get("user_name"),
            "role": user.get("role"),
            "resume_status": user.get("resume_status", "Not yet uploaded"),
            "resume_filename": user.get("resume_filename"),
            "last_updated": updated_at.isoformat() if isinstance(updated_at, dt.datetime) else None,
        }
    )


@router.get("/resume/details")
async def get_resume_details(employee_id: str = Query(...)):
    """Read-only view of the per-category extracted resume information."""
    extracted = await asyncio.to_thread(vector_store.get_employee_extracted, employee_id)
    if not extracted:
        return ok({"employee_id": employee_id, "processed": False, "extracted": None})
    return ok({"employee_id": employee_id, "processed": True, "extracted": extracted})
