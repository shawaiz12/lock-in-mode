"""Founding members (ADR 0054): the waitlist was promised 50% off the first year of Pro.

They claim it by signing in with Google. Google tells us their verified email, we look for it
on the waitlist once, and keep only the answer (`users.founding_member_at`). The email itself
is never stored with the account.
"""

import uuid

from sqlalchemy import ColumnElement, exists, func, or_, update
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.core.config import settings
from lock_in_mode_api.models import User, WaitlistSignup

GMAIL = ("gmail.com", "googlemail.com")


def _on_waitlist(email: str) -> ColumnElement[bool]:
    signup = WaitlistSignup
    same = signup.email == email
    name, _, domain = email.rpartition("@")
    if domain in GMAIL:
        # Gmail ignores dots and everything after a plus: ali.khan+app@gmail.com and
        # alikhan@gmail.com are one mailbox, and people type both.
        plain = name.partition("+")[0].replace(".", "")
        typed = func.split_part(func.split_part(signup.email, "@", 1), "+", 1)
        same = or_(
            same,
            func.split_part(signup.email, "@", 2).in_(GMAIL)
            & (func.replace(typed, ".", "") == plain),
        )
    until = settings.waitlist_founding_until
    return exists().where(same, *([] if until is None else [signup.joined_at < until]))


async def check(session: AsyncSession, user_id: uuid.UUID, email: str | None) -> None:
    """Make them a founding member if this verified email is on the waitlist. Doesn't commit.
    Once is enough: leaving the waitlist later doesn't take it back."""
    if email is None:
        return
    await session.execute(
        update(User)
        .where(User.id == user_id, User.founding_member_at.is_(None), _on_waitlist(email))
        .values(founding_member_at=func.now())
        .execution_options(synchronize_session=False)
    )


async def grant(session: AsyncSession, user_id: uuid.UUID) -> bool:
    """By hand (`pro_grant --founding`), for someone who joined with another email and wrote
    to us from it. False: they already were one. Commits."""
    made = await session.scalar(
        update(User)
        .where(User.id == user_id, User.founding_member_at.is_(None))
        .values(founding_member_at=func.now())
        .returning(User.id)
        .execution_options(synchronize_session=False)
    )
    await session.commit()
    return made is not None
