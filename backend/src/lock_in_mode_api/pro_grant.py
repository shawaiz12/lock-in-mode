"""Give or end Lock In Pro by hand (ADR 0041): testers, creators, your own phone.

    uv run python -m lock_in_mode_api.pro_grant <user id> --days 30   # 30 days of Pro
    uv run python -m lock_in_mode_api.pro_grant <user id> --forever   # no end
    uv run python -m lock_in_mode_api.pro_grant <user id> --end       # end their promos now
    uv run python -m lock_in_mode_api.pro_grant <user id> --founding  # waitlist member (ADR 0054)

`--founding` is for someone who joined the waitlist with an address that isn't their Google
one and wrote to us from it: they get the founding price and the badge, not a pass.
The user id is `id` in GET /me, or in "Download my data" (`account.id`). It runs against
the database in .env (POSTGRES_*), like alembic: locally the compose database; for the
hosted one, the same session-pooler settings the backup uses (docs/deploy.md). Only promo
passes are touched: bought ones belong to the store.
"""

import argparse
import asyncio
import uuid
from collections.abc import Sequence

from sqlalchemy import select

from lock_in_mode_api.models import User
from lock_in_mode_api.services import founding as founding_service
from lock_in_mode_api.services import pro as pro_service


async def _main(user_id: uuid.UUID, days: int | None, end: bool, founding: bool) -> str:
    from lock_in_mode_api.core.db import SessionLocal, engine

    try:
        async with SessionLocal() as session:
            if await session.scalar(select(User.id).where(User.id == user_id)) is None:
                return f"No user {user_id} in this database."
            if founding:
                made = await founding_service.grant(session, user_id)
                return "Founding member now." if made else "Already a founding member."
            if end:
                count = await pro_service.end_promos(session, user_id)
                return f"Ended {count} promo pass(es)."
            found = await pro_service.grant_promo(session, user_id, days)
            until = (
                "with no end"
                if found.ends_at is None
                else f"until {found.ends_at:%Y-%m-%d %H:%M} UTC"
            )
            return f"Pro given {until}."
    finally:
        await engine.dispose()


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Give or end Lock In Pro by hand (ADR 0041)")
    parser.add_argument("user_id", type=uuid.UUID, help="the user's id (GET /me → id)")
    how = parser.add_mutually_exclusive_group(required=True)
    how.add_argument("--days", type=int, help="Pro for this many days, from now")
    how.add_argument("--forever", action="store_true", help="Pro with no end")
    how.add_argument("--end", action="store_true", help="end this user's running promos now")
    how.add_argument("--founding", action="store_true", help="make them a founding member")
    args = parser.parse_args(argv)
    if args.days is not None and args.days < 1:
        parser.error("--days must be at least 1")
    print(asyncio.run(_main(args.user_id, args.days, args.end, args.founding)))


if __name__ == "__main__":
    main()
