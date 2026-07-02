"""Import-graph + route-registration check (no network, no model download).

Run from backend/:  python -m scripts.import_check
Verifies the whole FastAPI app (routers + services + LangChain imports) loads
and that every PRD endpoint is registered.
"""
from __future__ import annotations

from app.main import app

EXPECTED = {
    "/auth/login",
    "/employee/resume",
    "/employee/profile",
    "/employee/resume/details",
    "/hr/jobs",
    "/hr/jobs/{job_id}/match",
    "/hr/jobs/{job_id}/status",
    "/hr/jobs/{job_id}/results",
    "/hr/jobs/{job_id}/results/{employee_id}",
    "/hr/jobs/{job_id}/scores",
    "/hr/dashboard",
    "/health",
}


def main() -> None:
    paths = {r.path for r in app.routes}
    missing = EXPECTED - paths
    print(f"Registered routes: {sorted(p for p in paths if not p.startswith('/openapi'))}")
    if missing:
        print(f"[FAIL] missing routes: {sorted(missing)}")
        raise SystemExit(1)
    print(f"[PASS] all {len(EXPECTED)} expected endpoints registered")
    print("IMPORT_CHECK_OK")


if __name__ == "__main__":
    main()
