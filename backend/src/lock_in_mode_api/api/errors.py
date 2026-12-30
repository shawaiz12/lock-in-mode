"""One error shape for the whole API: RFC 9457 Problem Details (ADR 0007).

Every error response looks like this, with `Content-Type: application/problem+json`:

    {
      "type": "https://github.com/.../docs/errors.md#provider_account_in_use",
      "title": "Account already in use",
      "status": 409,
      "detail": "This Google account already belongs to another user",
      "code": "provider_account_in_use"
    }

Clients branch on `code`. `title` and `detail` are for humans and may change.
Every code is listed in docs/errors.md (a test keeps the two in sync).
"""

import logging
from collections.abc import Mapping
from http import HTTPStatus
from typing import Any, ClassVar

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)

ERROR_DOCS_URL = "https://github.com/shawaiz12/lock-in-mode/blob/main/docs/errors.md"
PROBLEM_JSON = "application/problem+json"
_BEARER_CHALLENGE = {"WWW-Authenticate": "Bearer"}


class ApiError(Exception):
    """Base class. Routes and dependencies raise a subclass; the handler renders it."""

    status_code: ClassVar[int]
    code: ClassVar[str]
    title: ClassVar[str]
    default_headers: ClassVar[Mapping[str, str]] = {}

    def __init__(
        self, detail: str | None = None, *, headers: Mapping[str, str] | None = None
    ) -> None:
        super().__init__(detail or self.title)
        self.detail = detail
        # Per-error headers on top of the class defaults (e.g. Retry-After on a 429).
        self.headers = {**self.default_headers, **(headers or {})}


# --- 401: who are you? ----------------------------------------------------------------


class NotAuthenticated(ApiError):
    status_code = 401
    code = "not_authenticated"
    title = "Not authenticated"
    default_headers = _BEARER_CHALLENGE


class InvalidAccessToken(ApiError):
    status_code = 401
    code = "invalid_access_token"
    title = "Invalid or expired access token"
    default_headers = _BEARER_CHALLENGE


class InvalidRefreshToken(ApiError):
    status_code = 401
    code = "invalid_refresh_token"
    title = "Invalid or expired refresh token"
    default_headers = _BEARER_CHALLENGE


class InvalidIdToken(ApiError):
    status_code = 401
    code = "invalid_id_token"
    title = "Invalid ID token"
    default_headers = _BEARER_CHALLENGE


# --- 403: signed in, but this needs Lock In Pro -------------------------------------------


class InvalidWebhook(ApiError):
    status_code = 401
    code = "invalid_webhook"
    title = "Not from RevenueCat"


class ProRequired(ApiError):
    """Something only Lock In Pro has (ADR 0041): the app opens the Pro screen instead."""

    status_code = 403
    code = "pro_required"
    title = "Lock In Pro needed"


# --- 404 / 405 / 422: the request itself is wrong (raised by FastAPI, not by us) -------


class NotFound(ApiError):
    status_code = 404
    code = "not_found"
    title = "Not found"


class ProfileNotFound(ApiError):
    """The user hasn't onboarded yet: the app shows onboarding (ADR 0012)."""

    status_code = 404
    code = "profile_not_found"
    title = "Profile not found"


class AccountNotFound(ApiError):
    """No account belongs to this Google account (ADR 0052)."""

    status_code = 404
    code = "account_not_found"
    title = "Account not found"


class PlanNotFound(ApiError):
    """No plan yet: after onboarding and the safety screen, call POST /plans (ADR 0017)."""

    status_code = 404
    code = "plan_not_found"
    title = "No plan yet"


class BlockComplete(ApiError):
    """Every workout of the block is done or skipped: show "Block complete!" (ADR 0017)."""

    status_code = 404
    code = "block_complete"
    title = "Block complete"


class InvalidMoveCode(ApiError):
    """A move code that's unknown, used, expired, or whose account is gone (ADR 0042)."""

    status_code = 400
    code = "invalid_move_code"
    title = "That code didn't work"


class ExerciseNotTrained(ApiError):
    """A lift's history (ADR 0041) for an exercise this user never logged a set of."""

    status_code = 404
    code = "exercise_not_trained"
    title = "Not trained yet"


class PastWorkoutNotFound(ApiError):
    """Workout history (ADR 0056): not a finished workout of this user, or nothing was
    ticked in it, or that set wasn't."""

    status_code = 404
    code = "past_workout_not_found"
    title = "Workout not found"


class SessionNotFound(ApiError):
    """No open session (GET /sessions/current), or no such session for this user."""

    status_code = 404
    code = "session_not_found"
    title = "Session not found"


class WaitlistEntryNotFound(ApiError):
    """No one on the waitlist has this link code or private key (ADR 0037): they left, or
    it was mistyped. The page forgets what it saved and shows the join form again."""

    status_code = 404
    code = "waitlist_entry_not_found"
    title = "Not on the waitlist"


class MethodNotAllowed(ApiError):
    status_code = 405
    code = "method_not_allowed"
    title = "Method not allowed"


class ValidationFailed(ApiError):
    status_code = 422
    code = "validation_failed"
    title = "Request validation failed"


# --- 409: conflicts with existing data ---------------------------------------------------


class ProviderAccountInUse(ApiError):
    """The app should warn that guest progress won't come along (ADR 0006)."""

    status_code = 409
    code = "provider_account_in_use"
    title = "Account already in use"


class ProviderAlreadyLinked(ApiError):
    status_code = 409
    code = "provider_already_linked"
    title = "A different account is already linked"


class SafetyScreenRequired(ApiError):
    """The safety screen comes before any plan (ADR 0012)."""

    status_code = 409
    code = "safety_screen_required"
    title = "Safety screen required"


class PlanInProgress(ApiError):
    """A new block starts only when every workout of the current one is done or skipped."""

    status_code = 409
    code = "plan_in_progress"
    title = "Current block isn't finished"


class LevelUpNotOffered(ApiError):
    """POST /plans {"level_up": true} with no move up on offer (ADR 0022)."""

    status_code = 409
    code = "level_up_not_offered"
    title = "No level-up on offer"


class LevelIsAutomatic(ApiError):
    """Changed answers can't set the level: only moving up changes it (ADR 0022, 0043)."""

    status_code = 409
    code = "level_is_automatic"
    title = "The level changes by itself"


class FocusDoesntFit(ApiError):
    """PUT /me/focus with a focus that adds fewer than 2 sets a week to their plan (ADR 0046)."""

    status_code = 409
    code = "focus_doesnt_fit"
    title = "No room for this focus"


class SplitNotAvailable(ApiError):
    """PUT /me/split with a split that isn't one of their options (ADR 0047)."""

    status_code = 409
    code = "split_not_available"
    title = "That split isn't available"


class SplitCheckFailed(ApiError):
    """PUT /me/split/custom with days the plan check blocks (ADR 0047)."""

    status_code = 409
    code = "split_check_failed"
    title = "Your split needs a change"


class WeekDoesntFit(ApiError):
    """PUT /me/this-week with more workouts than are left, or not one of its options."""

    status_code = 409
    code = "week_doesnt_fit"
    title = "That week doesn't fit any more"


class WeekStarted(ApiError):
    """DELETE /me/this-week once a workout of the changed week was started (ADR 0055)."""

    status_code = 409
    code = "week_started"
    title = "This week is already under way"


class FinisherNotAvailable(ApiError):
    """PUT /me/finishers with a day not in their week or a move they can't pick (ADR 0050)."""

    status_code = 409
    code = "finisher_not_available"
    title = "That finisher isn't open to you"


class TrackNotAvailable(ApiError):
    """PUT /me/tracks/{track} they can't start: kit, limits, level, or a step (ADR 0048)."""

    status_code = 409
    code = "track_not_available"
    title = "That track isn't open to you"


class TooManyTracks(ApiError):
    """PUT /me/tracks/{track} with two tracks running already (ADR 0048)."""

    status_code = 409
    code = "too_many_tracks"
    title = "Two tracks are running"


class NotNextWorkout(ApiError):
    """Only the next workout in the queue can be skipped (ADR 0017)."""

    status_code = 409
    code = "not_next_workout"
    title = "Not the next workout"


class SessionFinished(ApiError):
    """The session is finished: sets can't change and it can't finish twice (ADR 0018)."""

    status_code = 409
    code = "session_finished"
    title = "Session already finished"


class SessionInProgress(ApiError):
    """A started workout can't be skipped: finish it instead, half counts (ADR 0018)."""

    status_code = 409
    code = "session_in_progress"
    title = "Workout already started"


class EditNotPossible(ApiError):
    """Changing a workout (ADR 0057): it can't be changed or kept, or what they sent doesn't
    work for it. The detail says why, in words the app can show."""

    status_code = 409
    code = "edit_not_possible"
    title = "Can't change it like that"


class FreeChangeUsed(ApiError):
    """A free account changes one workout a month (ADR 0061). The detail says when the next
    one is. Lock In Pro has no limit."""

    status_code = 409
    code = "free_change_used"
    title = "This month's free change is used"


class NoVideoLeft(ApiError):
    """A video opens only a few workouts a month (ADR 0062), or videos are switched off."""

    status_code = 409
    code = "no_video_left"
    title = "No video left this month"


class ExerciseChanged(ApiError):
    """The row holds a different exercise now: a double tap already swapped it (ADR 0020)."""

    status_code = 409
    code = "exercise_changed"
    title = "Exercise already swapped"


class NoOtherExercise(ApiError):
    """ "Show another": no other safe exercise does this job (ADR 0020)."""

    status_code = 409
    code = "no_other_exercise"
    title = "No other exercise"


# --- 429: slow down ---------------------------------------------------------------------


class RateLimited(ApiError):
    """Too many requests from this IP. Always sent with Retry-After (ADR 0008)."""

    status_code = 429
    code = "rate_limited"
    title = "Too many requests"


# --- 5xx: our side --------------------------------------------------------------------


class InternalError(ApiError):
    status_code = 500
    code = "internal_error"
    title = "Internal server error"


class ProviderUnavailable(ApiError):
    status_code = 503
    code = "provider_unavailable"
    title = "Sign-in provider unavailable"


class StoreUnavailable(ApiError):
    """RevenueCat can't be asked right now (ADR 0054). Nothing changed: ask again."""

    status_code = 503
    code = "store_unavailable"
    title = "Store unavailable"


class MoveUnavailable(ApiError):
    """Move codes live in Redis (ADR 0042); it can't be reached right now."""

    status_code = 503
    code = "move_unavailable"
    title = "Moving isn't available right now"


class DatabaseUnavailable(ApiError):
    status_code = 503
    code = "database_unavailable"
    title = "Database unavailable"


# Any other HTTP error FastAPI/Starlette raises (rare) gets this generic code.
GENERIC_HTTP_ERROR_CODE = "http_error"

_BY_STATUS: dict[int, type[ApiError]] = {404: NotFound, 405: MethodNotAllowed}


def all_error_codes() -> set[str]:
    """Every code the API can return. Used by the docs test."""
    codes = {GENERIC_HTTP_ERROR_CODE}
    pending = list(ApiError.__subclasses__())
    while pending:
        cls = pending.pop()
        codes.add(cls.code)
        pending.extend(cls.__subclasses__())
    return codes


def problem_response(
    *,
    status: int,
    code: str,
    title: str,
    detail: str | None = None,
    headers: Mapping[str, str] | None = None,
    extra: Mapping[str, Any] | None = None,
) -> JSONResponse:
    body: dict[str, Any] = {
        "type": f"{ERROR_DOCS_URL}#{code}",
        "title": title,
        "status": status,
        "code": code,
    }
    if detail and detail != title:
        body["detail"] = detail
    body.update(extra or {})
    return JSONResponse(body, status_code=status, headers=headers, media_type=PROBLEM_JSON)


# --- handlers -------------------------------------------------------------------------


async def _api_error(_request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, ApiError)
    return problem_response(
        status=exc.status_code,
        code=exc.code,
        title=exc.title,
        detail=exc.detail,
        headers=exc.headers,
    )


async def _http_exception(_request: Request, exc: Exception) -> JSONResponse:
    """FastAPI's own errors: unknown route (404), wrong method (405), ..."""
    assert isinstance(exc, StarletteHTTPException)
    known = _BY_STATUS.get(exc.status_code)
    return problem_response(
        status=exc.status_code,
        code=known.code if known else GENERIC_HTTP_ERROR_CODE,
        title=known.title if known else HTTPStatus(exc.status_code).phrase,
        detail=exc.detail if isinstance(exc.detail, str) else None,
        headers=exc.headers,  # keeps e.g. the `Allow` header on 405
    )


async def _validation_error(_request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    errors = [
        {
            "location": str(error["loc"][0]),  # body, query, path, header
            "field": ".".join(str(part) for part in error["loc"][1:]),
            "code": error["type"],  # e.g. missing, string_too_short, json_invalid
            "message": error["msg"],
            # Deliberately NOT echoing error["input"]: it can hold tokens or nonces.
        }
        for error in exc.errors()
    ]
    count = len(errors)
    return problem_response(
        status=ValidationFailed.status_code,
        code=ValidationFailed.code,
        title=ValidationFailed.title,
        detail=f"{count} invalid field{'s' if count != 1 else ''}",
        extra={"errors": errors},
    )


async def _unexpected_error(_request: Request, exc: Exception) -> JSONResponse:
    # Never send the exception text to the client: it can contain internals.
    # Starlette re-raises after this, so the full traceback is still logged.
    return problem_response(
        status=InternalError.status_code,
        code=InternalError.code,
        title=InternalError.title,
    )


def add_problem_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, _api_error)
    app.add_exception_handler(StarletteHTTPException, _http_exception)
    app.add_exception_handler(RequestValidationError, _validation_error)
    app.add_exception_handler(Exception, _unexpected_error)
