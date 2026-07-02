"""FastAPI application entrypoint.

Run with:  uvicorn app.main:app --reload
No containerization required (PRD v4.0 — Docker explicitly out of scope).
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.db.mongo import init_indexes, ping
from app.logging_config import configure_logging, get_logger, log_event
from app.models.schemas import ok
from app.routers import auth, employee, hr

configure_logging()
logger = get_logger("main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    log_event(logger, "starting up", db=settings.mongodb_db_name)
    reachable = await ping()
    if reachable:
        await init_indexes()
        log_event(logger, "mongo connected + indexes ensured")
    else:
        logger.warning("MongoDB not reachable at startup — check MONGODB_URI in .env")
    yield
    log_event(logger, "shutting down")


app = FastAPI(
    title="Resume-to-Job Matching Engine",
    version="4.0.0",
    description="RAG + LangChain + ChromaDB + Gemini (MVP; auth intentionally omitted).",
    lifespan=lifespan,
)

# CORS for the Vite dev server. The regex additionally allows any GitHub
# Codespaces forwarded origin (https://<name>-5173.app.github.dev) so the app
# works in a Codespace without hardcoding the rotating codespace name.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin, "http://localhost:5173", "http://127.0.0.1:5173"],
    allow_origin_regex=r"https://.*\.app\.github\.dev",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(employee.router)
app.include_router(hr.router)


@app.get("/health")
async def health():
    return ok({"service": "resume-job-matching-engine", "mongo": await ping()})
