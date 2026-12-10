"""Move to another phone (ADR 0042): a short one-time code that signs another device into
this account. It carries a guest from the web app to the store app, or from an iPhone's
Safari tab to its Home Screen web app (they don't share storage), without Google/Apple.

    POST /me/move-code      -> "K7QF-3MXA", good for 10 minutes, once
    POST /auth/move {code}  -> a sign-in (token pair) for that account, on the new device

How it's kept: only in Redis, which forgets it by itself (no table, no migration).

    move:code:<sha256 of the code>  -> user id      (expires after MOVE_CODE_TTL)
    move:user:<user id>             -> that hash     (so a new code replaces the last one)

Only the hash is stored, like refresh tokens: someone reading Redis can't use a code.
Using a code deletes it in the same step (MULTI: GET + DEL), so two phones racing with
the same code can't both get in. Guessing is hopeless: 31^8 ≈ 850 billion codes, at most
one or two alive per account for 10 minutes, and /auth/move is rate limited per IP.

The old device keeps its own sign-in (like signing in on a second phone).
.NET: like a device-code / pairing-code flow with IDistributedCache as the store.
"""

import hashlib
import secrets
import uuid
from contextlib import suppress
from datetime import UTC, datetime, timedelta

from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.core.config import settings
from lock_in_mode_api.models import User
from lock_in_mode_api.schemas.auth import TokenPair
from lock_in_mode_api.services import account, events
from lock_in_mode_api.services.auth import issue_sign_in

# No 0/O, 1/I/L: a code read off one screen and typed on another must survive it.
ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
LENGTH = 8


class MoveUnavailableError(Exception):
    """Redis can't be reached: no code can be made or used right now."""


class InvalidMoveCodeError(Exception):
    """Unknown, already used, expired, or its account is gone."""


def new_code() -> str:
    """ "K7QF3MXA", shown as "K7QF-3MXA"."""
    return "".join(secrets.choice(ALPHABET) for _ in range(LENGTH))


def shown(code: str) -> str:
    return f"{code[:4]}-{code[4:]}"


def normalised(typed: str) -> str | None:
    """What was typed, as a code: case, spaces and dashes don't matter. None: it can't be
    one (wrong length, or a letter the codes never use)."""
    code = "".join(ch for ch in typed.upper() if ch.isalnum())
    if len(code) != LENGTH or any(ch not in ALPHABET for ch in code):
        return None
    return code


def _hash(code: str) -> str:
    return hashlib.sha256(code.encode()).hexdigest()


def _code_key(code_hash: str) -> str:
    return f"move:code:{code_hash}"


def _user_key(user_id: uuid.UUID) -> str:
    return f"move:user:{user_id}"


async def create_code(redis: Redis, user_id: uuid.UUID) -> tuple[str, datetime]:
    """A fresh code for this account; any earlier one stops working. Returns the code as
    shown ("K7QF-3MXA") and when it expires."""
    ttl = settings.move_code_ttl_seconds
    code = new_code()
    code_hash = _hash(code)
    try:
        previous = await redis.get(_user_key(user_id))
        async with redis.pipeline(transaction=True) as pipe:
            if previous is not None:
                old = previous.decode() if isinstance(previous, bytes) else str(previous)
                pipe.delete(_code_key(old))
            pipe.set(_code_key(code_hash), str(user_id), ex=ttl)
            pipe.set(_user_key(user_id), code_hash, ex=ttl)
            await pipe.execute()
    except (RedisError, OSError) as exc:
        raise MoveUnavailableError from exc
    return shown(code), datetime.now(UTC) + timedelta(seconds=ttl)


async def redeem(
    session: AsyncSession, redis: Redis, typed: str, platform: str | None
) -> TokenPair:
    """Sign this device into the code's account. The code is used up even if the account
    turns out to be gone. Raises InvalidMoveCodeError / MoveUnavailableError."""
    code = normalised(typed)
    if code is None:
        raise InvalidMoveCodeError
    code_hash = _hash(code)
    try:
        async with redis.pipeline(transaction=True) as pipe:
            pipe.get(_code_key(code_hash))
            pipe.delete(_code_key(code_hash))
            found, _ = await pipe.execute()
    except (RedisError, OSError) as exc:
        raise MoveUnavailableError from exc
    if found is None:
        raise InvalidMoveCodeError
    user_id = uuid.UUID(found.decode() if isinstance(found, bytes) else str(found))
    # If this fails it expires by itself in minutes; the code itself is already gone.
    with suppress(RedisError, OSError):
        await redis.delete(_user_key(user_id))

    # Like a sign-in (ADR 0024): an account past its 30 days is erased first; within
    # them, coming back cancels the deletion.
    await account.erase_due_now(session, only=User.id == user_id)
    is_guest = await session.scalar(select(User.is_guest).where(User.id == user_id))
    if is_guest is None:
        await session.commit()
        raise InvalidMoveCodeError
    cancelled = await account.cancel_deletion(session, user_id)
    if cancelled:
        await events.deletion_cancelled(session, user_id)
    await events.account_moved(session, user_id, platform)
    tokens = await issue_sign_in(session, user_id, guest=is_guest)
    await session.commit()
    return tokens.model_copy(update={"deletion_cancelled": cancelled})
