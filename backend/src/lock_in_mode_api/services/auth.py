"""Sign-in, account linking and token lifecycle (ADR 0005, ADR 0006, ADR 0024).

Functions here own the transaction: they commit on success. Routes stay thin.
"""

import uuid
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Literal

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from lock_in_mode_api.core.config import settings
from lock_in_mode_api.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_refresh_token,
)
from lock_in_mode_api.models import RefreshToken, User
from lock_in_mode_api.schemas.auth import TokenPair
from lock_in_mode_api.services import account, events, founding


class InvalidRefreshTokenError(Exception):
    """Unknown, expired, revoked or reused refresh token. Callers answer 401."""


class ProviderAccountInUseError(Exception):
    """This Google/Apple account already belongs to another user. Callers answer 409."""


class ProviderAlreadyLinkedError(Exception):
    """This user already has a different Google/Apple account linked. Callers answer 409."""


class Provider(StrEnum):
    GOOGLE = "google"
    APPLE = "apple"


def _sub_column(provider: Provider) -> InstrumentedAttribute[str | None]:
    """The users column that stores this provider's account id."""
    return User.google_sub if provider is Provider.GOOGLE else User.apple_sub


def _name(provider: Provider) -> Literal["google", "apple"]:
    return "google" if provider is Provider.GOOGLE else "apple"


def _now() -> datetime:
    return datetime.now(UTC)


def _refresh_ttl(*, guest: bool) -> timedelta:
    """A guest's token lasts a year from its last use (ADR 0027): it's their only way back
    in. Google/Apple accounts keep 60 days; they can always sign in again."""
    days = settings.guest_refresh_token_ttl_days if guest else settings.refresh_token_ttl_days
    return timedelta(days=days)


async def _issue_token_pair(
    session: AsyncSession,
    user_id: uuid.UUID,
    *,
    family_id: uuid.UUID,
    now: datetime,
    guest: bool,
) -> TokenPair:
    """Store a new refresh token (hashed) and return it with a fresh access token."""
    raw_refresh_token = generate_refresh_token()
    session.add(
        RefreshToken(
            user_id=user_id,
            family_id=family_id,
            token_hash=hash_refresh_token(raw_refresh_token),
            expires_at=now + _refresh_ttl(guest=guest),
        )
    )
    return TokenPair(
        access_token=create_access_token(user_id, now=now),
        refresh_token=raw_refresh_token,  # the only time the raw token ever exists
        expires_in=settings.access_token_ttl_minutes * 60,
    )


async def _revoke_family(session: AsyncSession, family_id: uuid.UUID, now: datetime) -> None:
    await session.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )


async def issue_sign_in(session: AsyncSession, user_id: uuid.UUID, *, guest: bool) -> TokenPair:
    """A new sign-in (its own token family) for an existing account, e.g. a phone that
    used a move code (ADR 0042). Doesn't commit."""
    return await _issue_token_pair(
        session, user_id, family_id=uuid.uuid4(), now=_now(), guest=guest
    )


async def sign_in_as_guest(session: AsyncSession, platform: str | None = None) -> TokenPair:
    now = _now()
    user = User(is_guest=True)
    session.add(user)
    await session.flush()  # assigns user.id
    await events.signed_up(session, user.id, "guest", platform)

    tokens = await _issue_token_pair(session, user.id, family_id=uuid.uuid4(), now=now, guest=True)
    await session.commit()
    return tokens


async def rotate_refresh_token(session: AsyncSession, raw_refresh_token: str) -> TokenPair:
    """Swap a refresh token for a new pair. Reusing an old token revokes its family."""
    now = _now()
    token = await session.scalar(
        select(RefreshToken)
        .where(RefreshToken.token_hash == hash_refresh_token(raw_refresh_token))
        # Lock the row: two simultaneous refreshes with the same token can't both win.
        .with_for_update()
    )
    if token is None or token.revoked_at is not None or token.expires_at <= now:
        raise InvalidRefreshTokenError

    if token.used_at is not None:
        # This token was already exchanged once, so someone holds a copy.
        await _revoke_family(session, token.family_id, now)
        # Commit BEFORE raising: the caller's error handling must not roll this back.
        await session.commit()
        raise InvalidRefreshTokenError

    token.used_at = now
    # Read now, not when the family began: a guest who linked Google/Apple since then
    # gets the account's 60 days from here on.
    is_guest = await session.scalar(select(User.is_guest).where(User.id == token.user_id))
    tokens = await _issue_token_pair(
        session, token.user_id, family_id=token.family_id, now=now, guest=bool(is_guest)
    )
    await session.commit()
    return tokens


async def sign_out(session: AsyncSession, raw_refresh_token: str) -> None:
    """Revoke this device's whole token family. Unknown tokens are ignored.

    A guest with no other device has no way back in after this, so the hourly cleanup
    erases them (ADR 0027): the app must say so before a guest signs out."""
    family_id = await session.scalar(
        select(RefreshToken.family_id).where(
            RefreshToken.token_hash == hash_refresh_token(raw_refresh_token)
        )
    )
    if family_id is not None:
        await _revoke_family(session, family_id, _now())
        await session.commit()


async def sign_in_with_provider(
    session: AsyncSession, provider: Provider, sub: str, email: str | None = None
) -> TokenPair:
    """Sign in with a verified Google/Apple account, creating the user the first time.

    Always signs into the account that owns `sub`. A guest who wants to keep their
    progress calls `link_provider` first (ADR 0006).

    An account waiting to be deleted (ADR 0024): within its 30 days, signing in cancels
    the deletion (`deletion_cancelled`); after them it's erased first, even if the
    hourly cleanup hasn't run, and a brand-new account is created.

    `email` (verified by the provider) is only compared with the waitlist (ADR 0054).
    """
    column = _sub_column(provider)
    await account.erase_due_now(session, only=column == sub)
    # "Create it unless it exists" in ONE statement. Two first sign-ins at the same
    # moment can't create two users: the second insert hits UNIQUE(sub), does
    # nothing, and returns no row.
    user_id: uuid.UUID | None = await session.scalar(
        insert(User)
        .values({column.key: sub, "is_guest": False})
        .on_conflict_do_nothing(index_elements=[column])
        .returning(User.id)
    )
    if user_id is None:  # the account already existed
        user_id = (await session.execute(select(User.id).where(column == sub))).scalar_one()
    else:
        await events.signed_up(session, user_id, _name(provider))

    await founding.check(session, user_id, email)
    cancelled = await account.cancel_deletion(session, user_id)
    if cancelled:
        await events.deletion_cancelled(session, user_id)
    tokens = await _issue_token_pair(
        session, user_id, family_id=uuid.uuid4(), now=_now(), guest=False
    )
    await session.commit()
    return tokens.model_copy(update={"deletion_cancelled": cancelled})


async def link_provider(
    session: AsyncSession, user: User, provider: Provider, sub: str, email: str | None = None
) -> User:
    """Attach a verified Google/Apple account to `user` (ADR 0006).

    For a guest this saves their progress: same user id, so their tokens keep working.
    Linking the same account again changes nothing, except that `email` is compared with the
    waitlist again (ADR 0054): that's how someone already signed in claims the founding offer.
    """
    column = _sub_column(provider)
    current_sub: str | None = getattr(user, column.key)
    if current_sub == sub:  # already linked: a retried request succeeds again
        await founding.check(session, user.id, email)
        await session.commit()
        return user
    if current_sub is not None:
        raise ProviderAlreadyLinkedError

    # An old account past its 30 days still holding this sub is gone already (ADR 0024),
    # even if the cleanup hasn't run: erase it so the link works instead of a 409.
    await account.erase_due_now(session, only=column == sub)
    was_guest = user.is_guest
    setattr(user, column.key, sub)
    user.is_guest = False
    try:
        if was_guest:  # a guest saving their progress (a second provider isn't a new link)
            await session.flush()  # the UPDATE first: a taken sub fails here
            await events.account_linked(session, user.id, _name(provider))
        await founding.check(session, user.id, email)
        await session.commit()
    except IntegrityError as exc:
        # No "is it taken?" query first: two requests could both pass that check.
        # The UNIQUE constraint on the sub column is the only reliable referee, and
        # it is the only constraint this UPDATE can break.
        await session.rollback()
        raise ProviderAccountInUseError from exc
    return user
