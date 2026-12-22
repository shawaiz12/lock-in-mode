"""Shared FastAPI dependencies: database session, signed-in user, verified ID tokens."""

import asyncio
from typing import Annotated

from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.api.errors import (
    InvalidAccessToken,
    InvalidIdToken,
    NotAuthenticated,
    ProRequired,
    ProviderUnavailable,
)
from lock_in_mode_api.core.config import settings
from lock_in_mode_api.core.db import get_db_session
from lock_in_mode_api.core.identity import (
    IdTokenVerifier,
    InvalidIdTokenError,
    ProviderNotConfiguredError,
    VerifiedIdentity,
    get_apple_verifier,
    get_google_verifier,
)
from lock_in_mode_api.core.revenuecat import RevenueCat
from lock_in_mode_api.core.security import InvalidAccessTokenError, decode_access_token
from lock_in_mode_api.models import User
from lock_in_mode_api.schemas.auth import (
    AppleIdTokenRequest,
    GoogleDeletionRequest,
    IdTokenRequest,
)
from lock_in_mode_api.services import pro as pro_service

# Request-scoped database session.
type DbSession = Annotated[AsyncSession, Depends(get_db_session)]

# auto_error=False so we can return our own 401 (FastAPI's default is 403).
_bearer = HTTPBearer(auto_error=False)


async def get_current_user(
    session: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    if credentials is None:
        raise NotAuthenticated
    try:
        user_id = decode_access_token(credentials.credentials)
    except InvalidAccessTokenError as exc:
        raise InvalidAccessToken from exc

    user = await session.get(User, user_id)
    # Valid token, but the account has since been deleted, or is waiting to be (ADR 0024:
    # signed out everywhere at once, not when this 15-minute token runs out).
    if user is None or user.is_leaving:
        raise InvalidAccessToken
    return user


# Any endpoint that takes `user: CurrentUser` requires a valid access token.
type CurrentUser = Annotated[User, Depends(get_current_user)]


PLATFORMS = frozenset({"ios", "android", "web"})


def get_client_platform(
    x_lock_in_platform: Annotated[str | None, Header(include_in_schema=False)] = None,
) -> str | None:
    """Which app sent this, from the `X-Lock-In-Platform` header the app adds (ADR 0042):
    "ios", "android" or "web". Anything else (old apps, scripts): None."""
    value = (x_lock_in_platform or "").strip().lower()
    return value if value in PLATFORMS else None


type ClientPlatform = Annotated[str | None, Depends(get_client_platform)]


async def get_pro_user(user: CurrentUser, session: DbSession) -> User:
    """A signed-in user with Lock In Pro running, else 403 `pro_required` (ADR 0041)."""
    if not await pro_service.is_pro(session, user.id):
        raise ProRequired("This is part of Lock In Pro")
    return user


# Only what Pro adds takes `user: ProUser`. Free stays free: nothing else does (ADR 0041).
type ProUser = Annotated[User, Depends(get_pro_user)]


def get_store() -> RevenueCat | None:
    """Who answers "what have they bought?" (ADR 0054). None: no secret key on this server.
    Tests replace this with one that answers by itself."""
    key = settings.revenuecat_secret_key
    return None if key is None else RevenueCat(key.get_secret_value())


type Store = Annotated[RevenueCat | None, Depends(get_store)]


# --- Google / Apple ID tokens (ADR 0005) ----------------------------------------------
# Routes ask for `identity: GoogleIdentity` and receive an already-verified account.
# Tests replace `google_verifier` / `apple_verifier` with one that trusts a local key.


def _provider_unavailable(name: str) -> ProviderUnavailable:
    return ProviderUnavailable(f"Sign in with {name} is not available")


def google_verifier() -> IdTokenVerifier:
    try:
        return get_google_verifier()
    except ProviderNotConfiguredError as exc:
        raise _provider_unavailable("Google") from exc


def apple_verifier() -> IdTokenVerifier:
    try:
        return get_apple_verifier()
    except ProviderNotConfiguredError as exc:
        raise _provider_unavailable("Apple") from exc


async def _verify(
    verifier: IdTokenVerifier, id_token: str, raw_nonce: str | None = None
) -> VerifiedIdentity:
    try:
        # verify() may download the provider's public keys (blocking network I/O),
        # so run it in a worker thread instead of freezing the event loop.
        return await asyncio.to_thread(verifier.verify, id_token, raw_nonce=raw_nonce)
    except InvalidIdTokenError as exc:
        raise InvalidIdToken from exc


async def google_identity(
    body: IdTokenRequest,
    verifier: Annotated[IdTokenVerifier, Depends(google_verifier)],
) -> VerifiedIdentity:
    return await _verify(verifier, body.id_token)


async def google_deletion_identity(
    body: GoogleDeletionRequest,
    verifier: Annotated[IdTokenVerifier, Depends(google_verifier)],
) -> VerifiedIdentity:
    """The nonce is required here: a token made for signing in can't delete an account."""
    return await _verify(verifier, body.id_token, raw_nonce=body.nonce)


async def apple_identity(
    body: AppleIdTokenRequest,
    verifier: Annotated[IdTokenVerifier, Depends(apple_verifier)],
) -> VerifiedIdentity:
    return await _verify(verifier, body.id_token, raw_nonce=body.nonce)


type GoogleIdentity = Annotated[VerifiedIdentity, Depends(google_identity)]
type GoogleDeletionIdentity = Annotated[VerifiedIdentity, Depends(google_deletion_identity)]
type AppleIdentity = Annotated[VerifiedIdentity, Depends(apple_identity)]
