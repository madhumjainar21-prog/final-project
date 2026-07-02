# NOTE: Authentication/authorization is INTENTIONALLY OMITTED for this build
# phase. There is NO password verification, NO JWT/session token, and NO RBAC.
# `/auth/login` only looks up the user by user_id and returns their role. Real
# password hashing + session tokens + server-side RBAC MUST be added back before
# any production or multi-user-trust deployment.
from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.db.mongo import users_col
from app.logging_config import get_logger, log_event
from app.models.schemas import LoginRequest, err, ok

logger = get_logger("auth")

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
async def login(body: LoginRequest):
    """Look up a user by user_id and return role/employee_id/user_name.

    The password field is accepted for UI parity with the prototype but is NOT
    checked. If the user_id is not found, respond with a 404-style error in the
    standard envelope (the only validation performed).
    """
    user = await users_col().find_one({"user_id": body.user_id})
    if not user:
        log_event(logger, "login lookup miss", user_id=body.user_id)
        return JSONResponse(
            status_code=404,
            content=err("USER_NOT_FOUND", "No user found for that User ID."),
        )

    data = {
        "role": user.get("role", "employee"),
        "employee_id": user.get("employee_id") or user.get("user_id", "").split("@")[0],
        "user_name": user.get("user_name", "Unknown User"),
        "user_id": user.get("user_id"),
    }
    log_event(logger, "login lookup ok", user_id=body.user_id, role=data["role"])
    return ok(data)
