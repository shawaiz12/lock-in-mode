import logging
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Query, Response, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.api.deps import (
    AppleIdentity,
    CurrentUser,
    DbSession,
    GoogleIdentity,
    ProUser,
    Store,
)
from lock_in_mode_api.api.errors import (
    BlockComplete,
    ExerciseNotTrained,
    FinisherNotAvailable,
    FocusDoesntFit,
    LevelIsAutomatic,
    MoveUnavailable,
    PastWorkoutNotFound,
    PlanNotFound,
    ProfileNotFound,
    ProRequired,
    ProviderAccountInUse,
    ProviderAlreadyLinked,
    SessionInProgress,
    SplitCheckFailed,
    SplitNotAvailable,
    StoreUnavailable,
    TooManyTracks,
    TrackNotAvailable,
    WeekDoesntFit,
    WeekStarted,
)
from lock_in_mode_api.api.rate_limit import export_rate_limit, move_code_limit, rate_limit
from lock_in_mode_api.core.identity import VerifiedIdentity
from lock_in_mode_api.core.redis import get_redis
from lock_in_mode_api.core.revenuecat import StoreUnavailableError
from lock_in_mode_api.models import User
from lock_in_mode_api.models.enums import LeavingReason, SkillTrack
from lock_in_mode_api.schemas.ads import AdsRead
from lock_in_mode_api.schemas.buddy import BuddyLookWrite, BuddyRead, BuddyWrite
from lock_in_mode_api.schemas.finishers import FinishersRead, FinishersWrite
from lock_in_mode_api.schemas.focus import FocusRead, FocusWrite
from lock_in_mode_api.schemas.history import BlocksRead, ExerciseHistory, HistoryRead
from lock_in_mode_api.schemas.move import MoveCodeRead
from lock_in_mode_api.schemas.muscles import BestsRead, MusclesRead
from lock_in_mode_api.schemas.past_workouts import PastSetFix, PastWorkoutDetail, PastWorkouts
from lock_in_mode_api.schemas.plan import PlanRead
from lock_in_mode_api.schemas.pro import ProInterest, ProRead
from lock_in_mode_api.schemas.profile import ProfileRead, ProfileWrite, SafetyScreen
from lock_in_mode_api.schemas.split import CustomSplitWrite, SplitCheckRead, SplitRead, SplitWrite
from lock_in_mode_api.schemas.this_week import ThisWeekRead, ThisWeekWrite
from lock_in_mode_api.schemas.totals import TotalsRead
from lock_in_mode_api.schemas.tracks import TracksRead, TrackWrite
from lock_in_mode_api.schemas.user import AccountDeletion, UserRead, UserUpdate
from lock_in_mode_api.schemas.week import WeekRead
from lock_in_mode_api.schemas.xp import XpLevel
from lock_in_mode_api.services import account as account_service
from lock_in_mode_api.services import ads as ads_service
from lock_in_mode_api.services import auth as auth_service
from lock_in_mode_api.services import buddy as buddy_service
from lock_in_mode_api.services import export as export_service
from lock_in_mode_api.services import finishers as finisher_service
from lock_in_mode_api.services import focus as focus_service
from lock_in_mode_api.services import history as history_service
from lock_in_mode_api.services import move as move_service
from lock_in_mode_api.services import muscles as muscle_service
from lock_in_mode_api.services import past_workouts as past_workout_service
from lock_in_mode_api.services import plans as plan_service
from lock_in_mode_api.services import pro as pro_service
from lock_in_mode_api.services import profile as profile_service
from lock_in_mode_api.services import sign_in_offer
from lock_in_mode_api.services import split as split_service
from lock_in_mode_api.services import store as store_service
from lock_in_mode_api.services import this_week as this_week_service
from lock_in_mode_api.services import totals as totals_service
from lock_in_mode_api.services import tracks as track_service
from lock_in_mode_api.services import week as week_service
from lock_in_mode_api.services import xp as xp_service
from lock_in_mode_api.services.auth import Provider

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/me", tags=["me"])

# Note on parameter order: FastAPI resolves dependencies in the order they're written.
# `user` comes first so an unauthenticated call gets 401 before any token verification.
# Every endpoint here works for guests: no sign-in is needed to onboard or train.


async def _user_read(session: AsyncSession, user: User) -> UserRead:
    """A guest also gets what they'd lose by losing this phone (ADR 0026)."""
    read = UserRead.model_validate(user)
    if not user.is_guest:
        return read
    summary = await sign_in_offer.summarize(session, user.id)
    return read.model_copy(update={"progress_summary": summary})


@router.get("")
async def read_me(user: CurrentUser, session: DbSession) -> UserRead:
    """Guests also get `progress_summary`: for a "Protect your progress" card (ADR 0026)."""
    return await _user_read(session, user)


@router.get("/week")
async def read_week(user: CurrentUser, session: DbSession) -> WeekRead:
    """This week's ring ("2 of 3") and the weekly streak with its freezes (ADR 0034)."""
    return await week_service.read_week(session, user.id)


@router.get("/xp")
async def read_xp(user: CurrentUser, session: DbSession) -> XpLevel:
    """The Lock In level and XP (ADR 0035): "Lock In level 7 · 320 / 1,000 XP"."""
    return await xp_service.read_xp(session, user.id)


@router.get("/muscles")
async def read_muscles(user: CurrentUser, session: DbSession) -> MusclesRead:
    """The muscle map on Home (ADR 0036): every muscle group and head with the sets
    ticked for it this week, and what the next workout trains ("Next up")."""
    return await muscle_service.read_muscles(session, user.id)


@router.get("/bests")
async def read_bests(user: CurrentUser, session: DbSession) -> BestsRead:
    """The "new bests" tile on Home (ADR 0036): every new best so far."""
    return await muscle_service.read_bests(session, user.id)


@router.get("/totals")
async def read_totals(user: CurrentUser, session: DbSession) -> TotalsRead:
    """Lifetime totals on Home (ADR 0053): workouts, sets and weeks kept. They only go up."""
    return await totals_service.read_totals(session, user.id)


@router.patch("")
async def update_me(user: CurrentUser, body: UserUpdate, session: DbSession) -> UserRead:
    """Change only what's sent: the optional name (null clears it), the "Share usage
    data" switch (false also erases past usage events), the phone's time zone and the
    training reminder (null turns it off). None of these change the plan."""
    user = await profile_service.update_user(session, user, body)
    return await _user_read(session, user)


@router.delete(
    "",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        status.HTTP_202_ACCEPTED: {
            "model": AccountDeletion,
            "description": "Google/Apple account: erased on `delete_after`",
        },
        status.HTTP_204_NO_CONTENT: {"description": "Guest: erased now"},
    },
)
async def delete_me(
    user: CurrentUser, session: DbSession, reason: LeavingReason | None = None
) -> Response:
    """Delete the account and everything in it (ADR 0024). Show "This can't be undone" first.

    - Guest → **204**: erased now.
    - Google/Apple account → **202** `{delete_after}`: signed out on every device now,
      erased after 30 days. Signing in with Google/Apple before then cancels it.

    `reason` is the optional "Why are you leaving?". It's kept with no link to the person,
    and only once the account is really gone.
    """
    if user.is_guest:
        await account_service.delete_guest(session, user, reason)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    delete_after = await account_service.schedule_deletion(session, user, reason)
    return JSONResponse(
        AccountDeletion(delete_after=delete_after).model_dump(mode="json"),
        status_code=status.HTTP_202_ACCEPTED,
    )


@router.get(
    "/export",
    dependencies=[Depends(export_rate_limit)],
    responses={
        status.HTTP_200_OK: {
            "description": "`lock-in-mode-data.json`: everything stored about this account",
            "content": {"application/json": {}},
        },
        status.HTTP_429_TOO_MANY_REQUESTS: {"description": "More than 3 in this hour"},
    },
)
async def export_my_data(user: CurrentUser, session: DbSession) -> Any:
    """ "Download my data" (ADR 0027): one JSON file with the account, profile, every plan
    and workout, every logged set, progress, swaps, comebacks, usage events and Pro
    passes. Guests too.

    Not in it: sign-in tokens and Google/Apple account ids (`signed_in_with` names the
    linked providers). 3 per account per hour; a 4th gets 429 `rate_limited`. An account
    waiting to be deleted is signed out, so offer this on the delete screen first.
    """
    data = await export_service.build_export(session, user.id)
    return JSONResponse(
        jsonable_encoder(data),
        headers={
            "Content-Disposition": 'attachment; filename="lock-in-mode-data.json"',
            "Cache-Control": "no-store",
        },
    )


# --- onboarding (ADR 0012) ----------------------------------------------------------


@router.get("/profile")
async def read_profile(user: CurrentUser, session: DbSession) -> ProfileRead:
    """404 `profile_not_found` means "show onboarding"."""
    try:
        profile = await profile_service.get_profile(session, user.id)
    except profile_service.ProfileNotFoundError as exc:
        raise ProfileNotFound("Finish onboarding first") from exc
    return await profile_service.profile_read(session, profile)


@router.put(
    "/profile",
    responses={status.HTTP_201_CREATED: {"model": ProfileRead, "description": "Created"}},
)
async def save_profile(
    user: CurrentUser, body: ProfileWrite, session: DbSession, response: Response
) -> ProfileRead:
    """Save every onboarding answer. 201 the first time, 200 when replacing.

    The safety fields are never changed here; use `POST /me/safety-screen`. Changing
    answers later (ADR 0043) sends the level unchanged: another level is 409
    `level_is_automatic`. Answers that change the plan start a fresh block at once.
    """
    try:
        profile, created = await profile_service.save_profile(session, user.id, body)
    except profile_service.LevelIsAutomaticError as exc:
        raise LevelIsAutomatic("Only moving up changes the level") from exc
    response.status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
    return await profile_service.profile_read(session, profile)


@router.post("/safety-screen")
async def take_safety_screen(
    user: CurrentUser, body: SafetyScreen, session: DbSession
) -> ProfileRead:
    """Required before workout 1. Any "yes" → `needs_low_intensity`: the app shows
    "please check with a doctor first" and the plan stays gentle. Answers aren't stored.
    """
    try:
        profile = await profile_service.record_safety_screen(session, user.id, body)
    except profile_service.ProfileNotFoundError as exc:
        raise ProfileNotFound("Save the profile before the safety screen") from exc
    return await profile_service.profile_read(session, profile)


@router.post("/pact")
async def sign_pact(user: CurrentUser, session: DbSession) -> ProfileRead:
    """The Lock In pact (ADR 0036), the last onboarding step: sets `pact_signed_at`.
    Signing again keeps the first date. The drawn signature is never sent or stored."""
    try:
        profile = await profile_service.sign_pact(session, user.id)
    except profile_service.ProfileNotFoundError as exc:
        raise ProfileNotFound("Save the profile before the pact") from exc
    return await profile_service.profile_read(session, profile)


# --- the buddy on Home (ADR 0038) ------------------------------------------------------


@router.get("/buddy")
async def read_buddy(user: CurrentUser, session: DbSession) -> BuddyRead:
    """Who they train with and the build stage (kept weeks, never the body). 404
    `profile_not_found` before onboarding. `buddy` null: show the pick on the world card."""
    try:
        return await buddy_service.read_buddy(session, user.id)
    except profile_service.ProfileNotFoundError as exc:
        raise ProfileNotFound("Finish onboarding first") from exc


@router.put("/buddy")
async def pick_buddy(user: CurrentUser, body: BuddyWrite, session: DbSession) -> BuddyRead:
    """Pick or switch Mr. / Ms. Locked-In. Switching keeps the stage: the progress is theirs."""
    try:
        return await buddy_service.pick(session, user.id, body.buddy)
    except profile_service.ProfileNotFoundError as exc:
        raise ProfileNotFound("Finish onboarding first") from exc


@router.put("/buddy/look")
async def dress_buddy(user: CurrentUser, body: BuddyLookWrite, session: DbSession) -> BuddyRead:
    """Save the buddy's band and tee colours (ADR 0045). Free: the usual look and the colours
    earned with each stage; Lock In Pro: every colour. 403 `pro_required` for a colour they
    can't wear yet (nothing is saved). The route itself is free: earned colours need no Pro."""
    try:
        return await buddy_service.dress(session, user.id, body.band, body.tee)
    except buddy_service.LockedLookError as exc:
        raise ProRequired("Wearing this colour needs Lock In Pro") from exc
    except profile_service.ProfileNotFoundError as exc:
        raise ProfileNotFound("Finish onboarding first") from exc


# --- moving to another phone (ADR 0042) -------------------------------------------------


@router.post("/move-code", dependencies=[Depends(move_code_limit)])
async def make_move_code(
    user: CurrentUser, redis: Annotated[Redis, Depends(get_redis)]
) -> MoveCodeRead:
    """A one-time code to type on another phone (or the iPhone Home Screen app): it signs
    that device into this account. 10 minutes, once; a new code replaces the last."""
    try:
        code, expires_at = await move_service.create_code(redis, user.id)
    except move_service.MoveUnavailableError as exc:
        raise MoveUnavailable("Please try again in a minute") from exc
    return MoveCodeRead(code=code, expires_at=expires_at)


# --- Lock In Pro: deeper progress (ADR 0041), focus blocks (ADR 0046) ---------------------


@router.get("/pro")
async def read_pro(user: CurrentUser, session: DbSession, store: Store) -> ProRead:
    """Free or Pro, and what the Pro screen offers: yearly first (with the free trial),
    then monthly, in US dollars (the store shows local prices)."""
    if store is not None and await store_service.renewal_due(session, user.id):
        try:
            await store_service.sync(session, store, user.id)
        except StoreUnavailableError:
            logger.warning("Couldn't check a renewal: RevenueCat didn't answer", exc_info=True)
    return await pro_service.read_pro(session, user.id)


@router.get("/ads")
async def read_ads(user: CurrentUser, session: DbSession) -> AdsRead:
    """Which ads the Android app may show this person (ADR 0062). Pro: none."""
    return await ads_service.read(session, user.id)


@router.post("/pro/refresh", dependencies=[Depends(rate_limit("pro_refresh"))])
async def refresh_pro(user: CurrentUser, session: DbSession, store: Store) -> ProRead:
    """The app just bought or restored something: ask the store now instead of waiting for
    its webhook (ADR 0054). What the app says it bought is never taken as proof.
    503 `store_unavailable`: ask again in a moment, nothing is lost."""
    if store is None:
        raise StoreUnavailable("Buying Pro isn't open yet")
    try:
        await store_service.sync(session, store, user.id)
    except StoreUnavailableError as exc:
        raise StoreUnavailable("Please try again in a minute") from exc
    return await pro_service.read_pro(session, user.id)


@router.post("/pro/interest", status_code=status.HTTP_204_NO_CONTENT)
async def say_pro_interest(user: CurrentUser, body: ProInterest, session: DbSession) -> None:
    """ "Get Pro" tapped before buying is open: counted (a usage event), nothing else."""
    await pro_service.say_interest(session, user.id, body.plan, body.placement)


@router.get("/this-week")
async def read_this_week(user: CurrentUser, session: DbSession) -> ThisWeekRead:
    """ "This week is different" (ADR 0055, free): how many workouts still fit this week and,
    for each number, the weeks they could be. 404 `block_complete` between blocks."""
    try:
        return await this_week_service.read(session, user.id)
    except plan_service.PlanNotFoundError as exc:
        raise PlanNotFound("Build a plan first") from exc
    except plan_service.BlockCompleteError as exc:
        raise BlockComplete("Start the next block first") from exc


@router.put("/this-week")
async def change_this_week(user: CurrentUser, body: ThisWeekWrite, session: DbSession) -> PlanRead:
    """Change what's left of this week to the workouts they can do. Their answers and the rest
    of the block stay as they are. 409 `session_in_progress` while a workout is open, 409
    `week_doesnt_fit` when the week can't hold them or the split isn't an option."""
    try:
        return await this_week_service.change(session, user.id, body)
    except plan_service.PlanNotFoundError as exc:
        raise PlanNotFound("Build a plan first") from exc
    except plan_service.BlockCompleteError as exc:
        raise BlockComplete("Start the next block first") from exc
    except plan_service.SessionInProgressError as exc:
        raise SessionInProgress("Finish the workout you started first") from exc
    except this_week_service.WeekDoesntFitError as exc:
        raise WeekDoesntFit("Look again at what still fits this week") from exc


@router.delete("/this-week")
async def undo_this_week(user: CurrentUser, session: DbSession) -> PlanRead:
    """Back to the normal week, until a workout of the changed one is started (then 409
    `week_started`; it can still be changed again)."""
    try:
        return await this_week_service.undo(session, user.id)
    except plan_service.PlanNotFoundError as exc:
        raise PlanNotFound("Build a plan first") from exc
    except plan_service.BlockCompleteError as exc:
        raise BlockComplete("Start the next block first") from exc
    except this_week_service.WeekStartedError as exc:
        raise WeekStarted("You can still change it again") from exc


@router.get("/focus")
async def read_focus(user: CurrentUser, session: DbSession) -> FocusRead:
    """Focus blocks (ADR 0046): the focus saved for the next blocks, this block's focus, and
    what each choice would add to their own next block. Free to look at; saving is Pro."""
    try:
        return await focus_service.read_focus(session, user.id)
    except profile_service.ProfileNotFoundError as exc:
        raise ProfileNotFound("Finish onboarding first") from exc


@router.put("/focus")
async def pick_focus(user: ProUser, body: FocusWrite, session: DbSession) -> FocusRead:
    """Save the focus for the next blocks (Pro). The block in progress keeps its sets: the
    next block (POST /plans) is built with it. 403 `pro_required` when free; 409
    `focus_doesnt_fit` when it would add fewer than 2 sets a week to their plan."""
    try:
        return await focus_service.pick(session, user.id, body.focus)
    except focus_service.FocusDoesntFitError as exc:
        raise FocusDoesntFit("This focus has no room in your plan right now") from exc
    except profile_service.ProfileNotFoundError as exc:
        raise ProfileNotFound("Finish onboarding first") from exc


@router.get("/split")
async def read_split(user: CurrentUser, session: DbSession) -> SplitRead:
    """Picking a split (ADR 0047): this block's routine, what they picked, the ready-made
    splits they may switch to (free) and their own split if saved (Pro to use)."""
    try:
        return await split_service.read_split(session, user.id)
    except profile_service.ProfileNotFoundError as exc:
        raise ProfileNotFound("Finish onboarding first") from exc


def _new_time(body: SplitWrite | CustomSplitWrite) -> split_service.NewTime | None:
    """Sent: change their time per workout too (null = no limit). Left out: keep it."""
    if "minutes_per_session" not in body.model_fields_set:
        return None
    return split_service.NewTime(body.minutes_per_session)


@router.put("/split")
async def pick_split(user: CurrentUser, body: SplitWrite, session: DbSession) -> SplitRead:
    """Switch to a ready-made split, or null to let the app choose (free). Like changing an
    answer, a new block starts now. 409 `split_not_available` when it isn't in `options`."""
    try:
        return await split_service.pick(session, user.id, body.split, _new_time(body))
    except split_service.SplitNotAvailableError as exc:
        raise SplitNotAvailable("That split doesn't fit your days, time, kit or level") from exc
    except profile_service.ProfileNotFoundError as exc:
        raise ProfileNotFound("Finish onboarding first") from exc


@router.post("/split/check")
async def check_split(
    user: CurrentUser, body: CustomSplitWrite, session: DbSession
) -> SplitCheckRead:
    """The plan check for their own split, as they build it (free to try)."""
    try:
        profile = await profile_service.get_profile(session, user.id)
    except profile_service.ProfileNotFoundError as exc:
        raise ProfileNotFound("Finish onboarding first") from exc
    return await split_service.check(session, profile, body.days, _new_time(body))


@router.put("/split/custom")
async def save_custom_split(user: ProUser, body: CustomSplitWrite, session: DbSession) -> SplitRead:
    """Save their own split and start a new block with it (Pro). 409 `split_check_failed`
    when the plan check blocks it (the detail says why)."""
    try:
        return await split_service.save_custom(session, user.id, body.days, _new_time(body))
    except split_service.SplitCheckFailedError as exc:
        raise SplitCheckFailed(exc.text) from exc
    except profile_service.ProfileNotFoundError as exc:
        raise ProfileNotFound("Finish onboarding first") from exc


@router.get("/finishers")
async def read_finishers(user: CurrentUser, session: DbSession) -> FinishersRead:
    """Build-your-own finishers (ADR 0050): each strength day of their week, the moves they
    can pick and their picks. Free to look at; saving is Pro."""
    try:
        return await finisher_service.read_finishers(session, user.id)
    except finisher_service.ProfileNotFoundError as exc:
        raise ProfileNotFound("Finish onboarding first") from exc


@router.put("/finishers")
async def save_finishers(user: ProUser, body: FinishersWrite, session: DbSession) -> FinishersRead:
    """Save their finishers (Pro): the workouts still to do get them. 409
    `finisher_not_available` for a day not in their week or a move they can't pick."""
    try:
        return await finisher_service.save(session, user.id, body.days)
    except finisher_service.FinisherNotAvailableError as exc:
        raise FinisherNotAvailable("That finisher doesn't fit that day") from exc
    except finisher_service.ProfileNotFoundError as exc:
        raise ProfileNotFound("Finish onboarding first") from exc


@router.get("/tracks")
async def read_tracks(user: CurrentUser, session: DbSession) -> TracksRead:
    """Skill tracks (ADR 0048): each track's steps, whether they can start it, and their
    progress. Free to look at; starting one is Pro."""
    try:
        return await track_service.read_tracks(session, user.id)
    except track_service.ProfileNotFoundError as exc:
        raise ProfileNotFound("Finish onboarding first") from exc


@router.put("/tracks/{track}")
async def start_track(
    track: SkillTrack, user: ProUser, body: TrackWrite, session: DbSession
) -> TracksRead:
    """Start or go on with a track (Pro): its practice sets join the workouts still to do.
    409 `track_not_available` (kit, limits, level or an unknown step), 409
    `too_many_tracks` (two are running)."""
    try:
        return await track_service.start(session, user.id, track, body.step)
    except track_service.TrackNotAvailableError as exc:
        raise TrackNotAvailable("This track isn't open to you right now") from exc
    except track_service.TooManyTracksError as exc:
        raise TooManyTracks("Two tracks are running: stop one first") from exc
    except track_service.ProfileNotFoundError as exc:
        raise ProfileNotFound("Finish onboarding first") from exc


@router.delete("/tracks/{track}")
async def stop_track(track: SkillTrack, user: CurrentUser, session: DbSession) -> TracksRead:
    """Stop a track (free): its sets leave the workouts still to do; the step is kept."""
    try:
        return await track_service.stop(session, user.id, track)
    except track_service.ProfileNotFoundError as exc:
        raise ProfileNotFound("Finish onboarding first") from exc


@router.get("/history")
async def read_history(user: CurrentUser, session: DbSession) -> HistoryRead:
    """Every exercise trained so far with its first top set and its best, most recent
    first. Free for everyone; each one's history and the block trends are Pro."""
    return await history_service.read_history(session, user.id)


@router.get("/history/exercises/{exercise_id}")
async def read_exercise_history(
    user: ProUser, exercise_id: uuid.UUID, session: DbSession
) -> ExerciseHistory:
    """One lift over time (Pro): a point per workout, every new best as it happened.
    403 `pro_required` when free; 404 `exercise_not_trained` when never logged."""
    try:
        return await history_service.read_exercise(session, user.id, exercise_id)
    except history_service.ExerciseNotTrainedError as exc:
        raise ExerciseNotTrained("No sets logged for this exercise yet") from exc


@router.get("/history/blocks")
async def read_block_trends(user: ProUser, session: DbSession) -> BlocksRead:
    """How each training block compares (Pro): workouts, sets, reps, kg moved, holds and
    new bests per block. 403 `pro_required` when free."""
    return await history_service.read_blocks(session, user.id)


# --- every past workout (ADR 0056) ----------------------------------------------------


@router.get("/workouts")
async def read_past_workouts(
    user: CurrentUser,
    session: DbSession,
    before: Annotated[uuid.UUID | None, Query(description="`next` of the page before.")] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> PastWorkouts:
    """Every finished workout with a ticked set, newest first, a page at a time. Free."""
    try:
        return await past_workout_service.read_page(session, user.id, before, limit)
    except past_workout_service.PastWorkoutNotFoundError as exc:
        raise PastWorkoutNotFound("`before` isn't one of your finished workouts") from exc


@router.get("/workouts/{workout_id}")
async def read_past_workout(
    user: CurrentUser, workout_id: uuid.UUID, session: DbSession
) -> PastWorkoutDetail:
    """One past workout, set by set, with the bests made in it. Free.
    404 `past_workout_not_found`: not finished, nothing ticked, or not theirs."""
    try:
        return await past_workout_service.read_one(session, user.id, workout_id)
    except past_workout_service.PastWorkoutNotFoundError as exc:
        raise PastWorkoutNotFound("No finished workout with this id") from exc


@router.put("/workouts/{workout_id}/sets/{planned_exercise_id}/{set_number}")
async def fix_past_set(
    user: CurrentUser,
    workout_id: uuid.UUID,
    planned_exercise_id: uuid.UUID,
    set_number: Annotated[int, Path(ge=1, le=20)],
    body: PastSetFix,
    session: DbSession,
) -> PastWorkoutDetail:
    """Fix a wrong number in a finished workout. Bests, graphs, totals and the next
    suggested weight follow; XP, the level and the streak stay as earned.
    404 `past_workout_not_found` for a set that wasn't ticked: this never adds one."""
    try:
        return await past_workout_service.fix_set(
            session, user.id, workout_id, planned_exercise_id, set_number, body
        )
    except past_workout_service.PastWorkoutNotFoundError as exc:
        raise PastWorkoutNotFound("No finished workout with this id") from exc
    except past_workout_service.SetNotLoggedError as exc:
        raise PastWorkoutNotFound("That set wasn't ticked in this workout") from exc


# --- linking a guest to Google / Apple (ADR 0006) ------------------------------------


@router.post("/link/google")
async def link_google(user: CurrentUser, identity: GoogleIdentity, session: DbSession) -> UserRead:
    """Attach a Google account to the signed-in user. For a guest, this saves progress.

    409 means the Google account already belongs to someone else: the app should warn
    that this device's guest progress won't come along, then call `POST /auth/google`.
    """
    return await _link(session, user, Provider.GOOGLE, identity, "Google")


@router.post("/link/apple")
async def link_apple(user: CurrentUser, identity: AppleIdentity, session: DbSession) -> UserRead:
    """Attach an Apple account to the signed-in user. Same rules as `/me/link/google`."""
    return await _link(session, user, Provider.APPLE, identity, "Apple")


async def _link(
    session: AsyncSession, user: User, provider: Provider, identity: VerifiedIdentity, name: str
) -> UserRead:
    try:
        user = await auth_service.link_provider(
            session, user, provider, identity.sub, identity.email
        )
    except auth_service.ProviderAccountInUseError as exc:
        raise ProviderAccountInUse(f"This {name} account already belongs to another user") from exc
    except auth_service.ProviderAlreadyLinkedError as exc:
        raise ProviderAlreadyLinked(
            f"A different {name} account is already linked to this user"
        ) from exc
    return await _user_read(session, user)
