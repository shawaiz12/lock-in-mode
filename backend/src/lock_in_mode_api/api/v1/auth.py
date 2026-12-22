from typing import Annotated

from fastapi import APIRouter, Depends, status
from redis.asyncio import Redis

from lock_in_mode_api.api.deps import (
    AppleIdentity,
    ClientPlatform,
    DbSession,
    GoogleDeletionIdentity,
    GoogleIdentity,
)
from lock_in_mode_api.api.errors import (
    AccountNotFound,
    InvalidMoveCode,
    InvalidRefreshToken,
    MoveUnavailable,
)
from lock_in_mode_api.api.rate_limit import rate_limit
from lock_in_mode_api.core.config import settings
from lock_in_mode_api.core.redis import get_redis
from lock_in_mode_api.models import User
from lock_in_mode_api.schemas.auth import RefreshRequest, SignInProvidersRead, TokenPair
from lock_in_mode_api.schemas.move import MoveRedeem
from lock_in_mode_api.schemas.user import AccountDeletion
from lock_in_mode_api.services import account as account_service
from lock_in_mode_api.services import auth as auth_service
from lock_in_mode_api.services import move as move_service
from lock_in_mode_api.services.auth import Provider

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/guest",
    status_code=status.HTTP_201_CREATED,
    # Route-level dependencies run before the body is even read (ADR 0008).
    dependencies=[Depends(rate_limit("guest"))],
)
async def sign_in_as_guest(session: DbSession, platform: ClientPlatform) -> TokenPair:
    """Start without an account. The refresh token is this guest's only way back in."""
    return await auth_service.sign_in_as_guest(session, platform)


@router.post("/move", dependencies=[Depends(rate_limit("move"))])
async def sign_in_with_move_code(
    body: MoveRedeem,
    session: DbSession,
    redis: Annotated[Redis, Depends(get_redis)],
    platform: ClientPlatform,
) -> TokenPair:
    """Sign this device into the account that made the code (ADR 0042: moving to another
    phone). A code works once, for 10 minutes. 400 `invalid_move_code` otherwise."""
    try:
        return await move_service.redeem(session, redis, body.code, platform)
    except move_service.InvalidMoveCodeError as exc:
        raise InvalidMoveCode(
            "Codes work once, for 10 minutes. Make a new one and try again."
        ) from exc
    except move_service.MoveUnavailableError as exc:
        raise MoveUnavailable("Please try again in a minute") from exc


@router.get("/providers")
async def sign_in_providers() -> SignInProvidersRead:
    """Which sign-ins are switched on (ADR 0051). The app asks before showing a button, so
    the Google client id lives in one place (this server's settings), and Google sign-in
    can be switched off without an app update."""
    ids = settings.google_client_ids
    return SignInProvidersRead(google_client_id=ids[0] if ids else None)


@router.post("/google", dependencies=[Depends(rate_limit("google"))])
async def sign_in_with_google(identity: GoogleIdentity, session: DbSession) -> TokenPair:
    """Sign in, or create an account, with a Google ID token.

    Guests who want to keep their progress call `POST /me/link/google` first (ADR 0006).
    """
    return await auth_service.sign_in_with_provider(
        session, Provider.GOOGLE, identity.sub, identity.email
    )


@router.post(
    "/google/delete-account",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(rate_limit("google_delete"))],
)
async def delete_account_with_google(
    identity: GoogleDeletionIdentity, session: DbSession
) -> AccountDeletion:
    """Delete an account from the website, without the app (ADR 0052; Google Play asks for
    it). Google says whose account it is. Same as deleting in the app (ADR 0024): signed out
    everywhere now, erased after 30 days, signing in cancels. Asking again keeps the first
    date. 404 `account_not_found`: nothing to delete, and nothing is created."""
    delete_after = await account_service.schedule_deletion_for(
        session, User.google_sub, identity.sub
    )
    if delete_after is None:
        raise AccountNotFound("This Google account has no Lock In Mode account")
    return AccountDeletion(delete_after=delete_after)


@router.post("/apple", dependencies=[Depends(rate_limit("apple"))])
async def sign_in_with_apple(identity: AppleIdentity, session: DbSession) -> TokenPair:
    """Sign in, or create an account, with an Apple ID token and its raw nonce."""
    return await auth_service.sign_in_with_provider(session, Provider.APPLE, identity.sub)


@router.post("/refresh")
async def refresh(body: RefreshRequest, session: DbSession) -> TokenPair:
    try:
        return await auth_service.rotate_refresh_token(session, body.refresh_token)
    except auth_service.InvalidRefreshTokenError as exc:
        raise InvalidRefreshToken from exc


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(body: RefreshRequest, session: DbSession) -> None:
    """Always 204, even for unknown tokens, so this can't be used to probe tokens."""
    await auth_service.sign_out(session, body.refresh_token)
