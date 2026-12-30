"""Funnel events (ADR 0025): the server records what happened, in the caller's
transaction, so an action that fails leaves no event. None of these commit.

One function per event, with typed details only: nothing from the safety screen, no
"where it hurts", no free text, no IP or device. A user who switched "Share usage data"
off gets nothing recorded; the check is inside the INSERT itself.
"""

import uuid
from typing import Any, Literal

from sqlalchemy import delete, exists, func, literal, select
from sqlalchemy.dialects.postgresql import JSONB, insert
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.models import Event, Profile, User, WorkoutSession
from lock_in_mode_api.models.enums import (
    Buddy,
    BuddyBand,
    BuddyTee,
    EventName,
    Feedback,
    FitnessLevel,
    FitSplit,
    Focus,
    ProPlacement,
    ProPlan,
    ProSource,
    RoutineKind,
    SessionKind,
)

type SignUpMethod = Literal["guest", "google", "apple"]
type PlanReason = Literal["first", "next_block", "answers_changed"]


async def _record(
    session: AsyncSession, user_id: uuid.UUID, name: EventName, props: dict[str, Any]
) -> None:
    shares = exists().where(User.id == user_id, User.share_usage_data)
    await session.execute(
        insert(Event)
        .from_select(
            ["user_id", "name", "props"],
            select(literal(user_id), literal(name.value), literal(props, JSONB)).where(shares),
        )
        # Only `uq_events_block_complete_once` can clash: a block recorded twice.
        .on_conflict_do_nothing()
    )


async def erase_all(session: AsyncSession, user_id: uuid.UUID) -> None:
    """ "Share usage data" switched off: every past event goes too."""
    await session.execute(delete(Event).where(Event.user_id == user_id))


# --- one function per event ------------------------------------------------------------


async def signed_up(
    session: AsyncSession, user_id: uuid.UUID, method: SignUpMethod, platform: str | None = None
) -> None:
    """`platform` (ADR 0042): "ios", "android" or "web", when the app said which."""
    props: dict[str, object] = {"method": method}
    if platform is not None:
        props["platform"] = platform
    await _record(session, user_id, EventName.SIGNED_UP, props)


async def account_linked(
    session: AsyncSession, user_id: uuid.UUID, provider: Literal["google", "apple"]
) -> None:
    await _record(session, user_id, EventName.ACCOUNT_LINKED, {"provider": provider})


async def onboarding_done(session: AsyncSession, profile: Profile) -> None:
    """Profile + first safety screen = ready to train. The safety answers aren't copied."""
    await _record(
        session,
        profile.user_id,
        EventName.ONBOARDING_DONE,
        {
            "goal": profile.goal.value,
            "level": profile.level.value,
            "location": profile.location.value,
            "days_per_week": profile.days_per_week,
            "minutes_per_session": profile.minutes_per_session,
        },
    )


async def plan_started(
    session: AsyncSession,
    user_id: uuid.UUID,
    *,
    block: int,
    level: FitnessLevel,
    reason: PlanReason,
) -> None:
    await _record(
        session,
        user_id,
        EventName.PLAN_STARTED,
        {"block": block, "level": level.value, "reason": reason},
    )


async def level_up_accepted(
    session: AsyncSession, user_id: uuid.UUID, *, from_level: FitnessLevel, to: FitnessLevel
) -> None:
    await _record(
        session, user_id, EventName.LEVEL_UP_ACCEPTED, {"from": from_level.value, "to": to.value}
    )


async def _sessions(session: AsyncSession, user_id: uuid.UUID, *, finished: bool) -> int:
    query = select(func.count()).where(WorkoutSession.user_id == user_id)
    if finished:
        query = query.where(WorkoutSession.finished_at.is_not(None))
    return await session.scalar(query) or 0


async def workout_started(session: AsyncSession, user_id: uuid.UUID, kind: SessionKind) -> None:
    """Call after the new session is flushed: `number` counts it."""
    number = await _sessions(session, user_id, finished=False)
    await _record(
        session, user_id, EventName.WORKOUT_STARTED, {"number": number, "kind": kind.value}
    )


async def workout_finished(
    session: AsyncSession,
    workout_session: WorkoutSession,
    kind: SessionKind,
) -> None:
    """Call after `finished_at` is flushed: `number` counts this one."""
    user_id = workout_session.user_id
    number = await _sessions(session, user_id, finished=True)
    feedback: Feedback | None = workout_session.feedback
    await _record(
        session,
        user_id,
        EventName.WORKOUT_FINISHED,
        {
            "number": number,
            "kind": kind.value,
            "feedback": None if feedback is None else feedback.value,
            "comeback": workout_session.comeback_id is not None,
        },
    )


async def block_complete(
    session: AsyncSession, user_id: uuid.UUID, *, block: int, level_up_offered: bool
) -> None:
    """Recorded once per block (a unique index), however many requests see it complete."""
    await _record(
        session,
        user_id,
        EventName.BLOCK_COMPLETE,
        {"block": block, "level_up_offered": level_up_offered},
    )


async def comeback_started(
    session: AsyncSession, user_id: uuid.UUID, *, away_days: int, weeks: int
) -> None:
    await _record(
        session, user_id, EventName.COMEBACK_STARTED, {"away_days": away_days, "weeks": weeks}
    )


async def deletion_requested(session: AsyncSession, user_id: uuid.UUID) -> None:
    await _record(session, user_id, EventName.DELETION_REQUESTED, {})


async def deletion_cancelled(session: AsyncSession, user_id: uuid.UUID) -> None:
    await _record(session, user_id, EventName.DELETION_CANCELLED, {})


async def sign_in_offered(
    session: AsyncSession,
    user_id: uuid.UUID,
    *,
    milestone: Literal["workout_3", "workout_10", "first_block"],
    number: int,
) -> None:
    """The finish screen offered a guest "Protect your progress" (ADR 0026). `number`:
    workouts finished so far."""
    await _record(
        session, user_id, EventName.SIGN_IN_OFFERED, {"milestone": milestone, "number": number}
    )


async def reminder_set(session: AsyncSession, user_id: uuid.UUID, days: int, hour: int) -> None:
    """A reminder was turned on or changed (ADR 0034): how many days, and the hour."""
    await _record(session, user_id, EventName.REMINDER_SET, {"days": days, "hour": hour})


async def reminder_off(session: AsyncSession, user_id: uuid.UUID) -> None:
    await _record(session, user_id, EventName.REMINDER_OFF, {})


async def level_up(session: AsyncSession, user_id: uuid.UUID, level: int) -> None:
    """A new Lock In level was reached (ADR 0035)."""
    await _record(session, user_id, EventName.LEVEL_UP, {"level": level})


async def pact_signed(session: AsyncSession, user_id: uuid.UUID) -> None:
    """The Lock In pact was signed (ADR 0036), the last onboarding step."""
    await _record(session, user_id, EventName.PACT_SIGNED, {})


async def buddy_picked(
    session: AsyncSession, user_id: uuid.UUID, buddy: Buddy, *, changed: bool
) -> None:
    """Mr. or Ms. Locked-In was picked on Home (ADR 0038); `changed`: a switch, not a first pick."""
    await _record(
        session, user_id, EventName.BUDDY_PICKED, {"buddy": buddy.value, "changed": changed}
    )


async def buddy_dressed(
    session: AsyncSession, user_id: uuid.UUID, band: BuddyBand, tee: BuddyTee
) -> None:
    """A new look was saved in the wardrobe (ADR 0045): which colours people wear."""
    await _record(session, user_id, EventName.BUDDY_DRESSED, {"band": band.value, "tee": tee.value})


async def focus_picked(session: AsyncSession, user_id: uuid.UUID, focus: Focus | None) -> None:
    """A focus saved for the next blocks (ADR 0046): which areas people want to grow."""
    await _record(
        session, user_id, EventName.FOCUS_PICKED, {"focus": None if focus is None else focus.value}
    )


async def track_started(session: AsyncSession, user_id: uuid.UUID, track: str, step: str) -> None:
    """A skill track started or resumed (ADR 0048)."""
    await _record(session, user_id, EventName.TRACK_STARTED, {"track": track, "step": step})


async def track_stepped(
    session: AsyncSession, user_id: uuid.UUID, track: str, step: str, done: bool
) -> None:
    """A skill track's next step earned, or the track finished (ADR 0048)."""
    await _record(
        session, user_id, EventName.TRACK_STEPPED, {"track": track, "step": step, "done": done}
    )


async def split_changed(
    session: AsyncSession,
    user_id: uuid.UUID,
    split: RoutineKind | None,
    custom: list[list[str]] | None,
) -> None:
    """A ready-made split picked, or their own saved (ADR 0047): which shapes people want."""
    await _record(
        session,
        user_id,
        EventName.SPLIT_CHANGED,
        {"split": None if split is None else split.value, "custom": custom},
    )


async def week_fitted(
    session: AsyncSession, user_id: uuid.UUID, *, workouts: int, split: FitSplit, done: int
) -> None:
    """One week changed to fit (ADR 0055): how many workouts, which shape, how many were done."""
    await _record(
        session,
        user_id,
        EventName.WEEK_FITTED,
        {"workouts": workouts, "split": split.value, "done": done},
    )


async def pro_offered(session: AsyncSession, user_id: uuid.UUID) -> None:
    """The finish screen of workout 1 showed the Pro card (ADR 0041). Once per person."""
    await _record(session, user_id, EventName.PRO_OFFERED, {"placement": "first_workout"})


async def pro_started(
    session: AsyncSession, user_id: uuid.UUID, plan: ProPlan, source: ProSource
) -> None:
    """The store started a trial, or took the first payment (ADR 0054): once for each plan
    and kind, never for renewals. No price, no store ids."""
    await _record(
        session, user_id, EventName.PRO_STARTED, {"plan": plan.value, "source": source.value}
    )


async def pro_interest(
    session: AsyncSession, user_id: uuid.UUID, plan: ProPlan, placement: ProPlacement
) -> None:
    """ "Get Pro" was tapped while buying isn't open yet (ADR 0041): which plan, from where."""
    await _record(
        session,
        user_id,
        EventName.PRO_INTEREST,
        {"plan": plan.value, "placement": placement.value},
    )


async def account_moved(session: AsyncSession, user_id: uuid.UUID, platform: str | None) -> None:
    """A move code signed another device into this account (ADR 0042)."""
    await _record(session, user_id, EventName.ACCOUNT_MOVED, {"platform": platform})


async def finishers_set(session: AsyncSession, user_id: uuid.UUID, days: dict[str, str]) -> None:
    """Their finishers saved (ADR 0050): which days and moves people pick."""
    await _record(session, user_id, EventName.FINISHERS_SET, {"days": days})


async def workout_changed_live(
    session: AsyncSession, user_id: uuid.UUID, *, what: Literal["replaced", "added"]
) -> None:
    """They picked another exercise or added one while training (ADR 0061)."""
    await _record(session, user_id, EventName.WORKOUT_CHANGED_LIVE, {"what": what})


async def video_watched(session: AsyncSession, user_id: uuid.UUID) -> None:
    """They watched an ad video to change one more workout (ADR 0062)."""
    await _record(session, user_id, EventName.VIDEO_WATCHED, {})


async def workout_edited(
    session: AsyncSession, user_id: uuid.UUID, *, day: str, every_week: bool, exercises: int
) -> None:
    """They changed a workout themselves (ADR 0057): once, or for every week (Pro)."""
    await _record(
        session,
        user_id,
        EventName.WORKOUT_EDITED,
        {"day": day, "every_week": every_week, "exercises": exercises},
    )
