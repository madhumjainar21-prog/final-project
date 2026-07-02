"""Seed demo users into MongoDB Atlas.

Run from the backend/ directory:  python -m scripts.seed_users

NOTE: Passwords are stored as PLAIN TEXT here and are NEVER verified — auth is
intentionally omitted for this build phase. Do NOT reuse this pattern in prod.

Creates:
  * 123456@cognizant.com  -> employee (John Smith)     [matches the prototype]
  * 900142@cognizant.com  -> hr       (Priya Ramesh)   [matches the prototype]
  plus a handful of extra employees so HR matching has a real candidate pool.
"""
from __future__ import annotations

import asyncio

from app.db.mongo import get_client, init_indexes, users_col

DEMO_USERS = [
    {"user_id": "123456@cognizant.com", "employee_id": "123456",
     "user_name": "John Smith", "password": "demo1234", "role": "employee"},
    {"user_id": "900142@cognizant.com", "employee_id": "900142",
     "user_name": "Priya Ramesh", "password": "demo1234", "role": "hr"},
    # Extra employees (upload resumes for them, or run seed_sample_resumes.py).
    {"user_id": "234567@cognizant.com", "employee_id": "234567",
     "user_name": "Alice Brown", "password": "demo1234", "role": "employee"},
    {"user_id": "345678@cognizant.com", "employee_id": "345678",
     "user_name": "David Wilson", "password": "demo1234", "role": "employee"},
    {"user_id": "456789@cognizant.com", "employee_id": "456789",
     "user_name": "Emma White", "password": "demo1234", "role": "employee"},
    {"user_id": "567890@cognizant.com", "employee_id": "567890",
     "user_name": "Michael Lee", "password": "demo1234", "role": "employee"},
]


async def main() -> None:
    await init_indexes()
    for u in DEMO_USERS:
        await users_col().update_one(
            {"user_id": u["user_id"]}, {"$set": u}, upsert=True
        )
        print(f"  seeded {u['user_id']:28s} role={u['role']}")
    total = await users_col().count_documents({})
    print(f"Done. users collection now has {total} document(s).")
    get_client().close()


if __name__ == "__main__":
    asyncio.run(main())
