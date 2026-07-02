"""MongoDB Atlas connection and index management.

MongoDB Atlas is the single source of truth for users, jobs, and match results.
It never stores PDFs, embeddings, or resume chunks (PRD v4.0 Sec 17).
"""
from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import ASCENDING, DESCENDING

from app.config import settings
from app.logging_config import get_logger, log_event

logger = get_logger("mongo")

_client: AsyncIOMotorClient | None = None
_db: AsyncIOMotorDatabase | None = None


def get_client() -> AsyncIOMotorClient:
    global _client
    if _client is None:
        _client = AsyncIOMotorClient(settings.mongodb_uri, serverSelectionTimeoutMS=10000)
    return _client


def get_db() -> AsyncIOMotorDatabase:
    global _db
    if _db is None:
        _db = get_client()[settings.mongodb_db_name]
    return _db


# --- Collection accessors ---
def users_col():
    return get_db()["users"]


def jobs_col():
    return get_db()["jobs"]


def matches_col():
    return get_db()["employee_matches"]


async def init_indexes() -> None:
    """Create the indexes described in PRD v4.0 Sec 17.4."""
    db = get_db()
    await db["users"].create_index([("user_id", ASCENDING)], unique=True)
    await db["employee_matches"].create_index(
        [("job_id", ASCENDING), ("final_score", DESCENDING)]
    )
    await db["employee_matches"].create_index([("employee_id", ASCENDING)])
    await db["jobs"].create_index([("job_id", ASCENDING)], unique=True)
    log_event(logger, "indexes ensured")


async def ping() -> bool:
    try:
        await get_client().admin.command("ping")
        return True
    except Exception as exc:  # noqa: BLE001
        logger.error("mongo ping failed: %s", exc)
        return False
