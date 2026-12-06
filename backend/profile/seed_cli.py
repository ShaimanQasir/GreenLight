"""Idempotent CLI and helper to seed GoalWeightPresets and ready-to-login demo users."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from backend.profile.repositories import UserProfileRepository
from backend.profile.schemas import RegisterUserDTO
from backend.profile.services import ProfileService
from backend.shared.config import get_settings
from backend.shared.database import DatabaseManager
from backend.shared.schemas import ComputeTier, GoalType

DEMO_ACCOUNTS: list[RegisterUserDTO] = [
    RegisterUserDTO(
        email="startup@greenlight.edu",
        password="Pass1234!",
        display_name="Amina Tariq",
        skills=["Python", "FastAPI", "React", "Docker"],
        hours_per_week=18.0,
        weeks_available=16,
        team_size=2,
        compute=ComputeTier.FREE_GPU,
        goal=GoalType.STARTUP,
        interests=["devtools", "aiops"],
    ),
    RegisterUserDTO(
        email="portfolio@greenlight.edu",
        password="Pass1234!",
        display_name="Bilal Hassan",
        skills=["Python", "TypeScript", "Kubernetes"],
        hours_per_week=10.0,
        weeks_available=12,
        team_size=1,
        compute=ComputeTier.LAPTOP,
        goal=GoalType.PORTFOLIO,
        interests=["devtools", "productivity"],
    ),
    RegisterUserDTO(
        email="course@greenlight.edu",
        password="Pass1234!",
        display_name="Sara Khan",
        skills=["React", "SQL", "PostgreSQL"],
        hours_per_week=8.0,
        weeks_available=10,
        team_size=2,
        compute=ComputeTier.LAPTOP,
        goal=GoalType.COURSE_PROJECT,
        interests=["edtech"],
    ),
]


async def seed_demo_users(db: DatabaseManager) -> dict[str, Any]:
    """Idempotently ensure GoalWeightPresets and demo accounts exist for immediate login."""
    repo = UserProfileRepository()
    svc = ProfileService(db, repo=repo)
    created_emails: list[str] = []
    skipped_emails: list[str] = []

    for dto in DEMO_ACCOUNTS:
        async with db.session() as sess:
            existing = await repo.get_user_by_email(sess, dto.email)
        if existing is not None:
            skipped_emails.append(dto.email)
            continue
        await svc.register_user(dto)
        created_emails.append(dto.email)

    return {"created": created_emails, "existing": skipped_emails}


async def _run() -> None:
    cfg = get_settings()
    db = DatabaseManager(cfg.database_url)
    try:
        res = await seed_demo_users(db)
        print(json.dumps(res, indent=2))
    finally:
        await db.dispose()


def main() -> None:
    asyncio.run(_run())


if __name__ == "__main__":
    main()
