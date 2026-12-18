"""Focus blocks (ADR 0046, Lock In Pro): which focus the next blocks get, and what each
choice would add to this person's own plan. The rules are in training/focus.py.

A focus is picked for the NEXT block (block complete, Settings), never applied mid-block:
the block in progress keeps the sets it was built with. A new block takes the saved focus
while the user is Pro (services/plans.py `focus_for_new_block`).
"""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.models.enums import Focus
from lock_in_mode_api.schemas.focus import FocusChoice, FocusRead
from lock_in_mode_api.services import events
from lock_in_mode_api.services import plans as plan_service
from lock_in_mode_api.services import pro as pro_service
from lock_in_mode_api.services.profile import get_profile
from lock_in_mode_api.training import focus as rules
from lock_in_mode_api.training.picker import Picker
from lock_in_mode_api.training.plan_types import BUILD_WEEKS, PlanAnswers, Workout
from lock_in_mode_api.training.routine import choose_routine
from lock_in_mode_api.training.sessions import build_block

MIN_EXTRA_SETS = 2  # fewer a week isn't worth calling a focus


class FocusDoesntFitError(Exception):
    """This focus adds (almost) nothing to their plan. Callers answer 409."""


async def extra_sets(session: AsyncSession, user_id: uuid.UUID) -> dict[Focus, int]:
    """Per focus, the extra sets a week the NEXT block would get: built exactly as POST
    /plans builds it, balanced and with each focus. The fewest of the build-up weeks, so
    "+4 sets a week" is true every week."""
    profile = await get_profile(session, user_id)
    answers = PlanAnswers.of(profile)
    routine = choose_routine(answers, own_split=await pro_service.is_pro(session, user_id))
    library = await plan_service.exercise_library(session)
    number = await plan_service.next_block_number(session, user_id)
    rungs = await plan_service.rungs_of(session, user_id)
    excluded = await plan_service.excluded_of(session, user_id)
    first_block = await plan_service.test_still_needed(session, user_id)
    finishers = await plan_service.finishers_for_build(session, user_id)
    by_slug = Picker(answers, library, number, rungs, excluded).by_slug

    def build(focus: Focus | None) -> list[list[Workout]]:
        return build_block(
            answers,
            routine,
            library,
            BUILD_WEEKS,
            first_block=first_block,
            block_number=number,
            rungs=rungs,
            excluded=excluded,
            focus=focus,
            finishers=finishers,
        )

    balanced = build(None)
    found: dict[Focus, int] = {}
    for focus in Focus:
        block = build(focus)
        found[focus] = min(
            rules.focus_sets(with_focus, focus, by_slug) - rules.focus_sets(without, focus, by_slug)
            for with_focus, without in zip(block, balanced, strict=True)
        )
    return found


async def read_focus(session: AsyncSession, user_id: uuid.UUID) -> FocusRead:
    """The picker. Raises ProfileNotFoundError before onboarding."""
    profile = await get_profile(session, user_id)
    current = await plan_service.current_plan(session, user_id)
    sets = await extra_sets(session, user_id)
    return FocusRead(
        focus=profile.focus,
        current=None if current is None else current.focus,
        pro=await pro_service.is_pro(session, user_id),
        choices=[
            FocusChoice(
                focus=focus,
                muscles=list(rules.FOCUS_GROUPS[focus]),
                extra_sets=sets[focus],
                fits=sets[focus] >= MIN_EXTRA_SETS,
            )
            for focus in Focus
        ],
    )


async def pick(session: AsyncSession, user_id: uuid.UUID, focus: Focus | None) -> FocusRead:
    """Save the focus for the next blocks (Pro; the route checks). The current block keeps
    what it was built with. Raises FocusDoesntFitError when it would add (almost) nothing."""
    profile = await get_profile(session, user_id)
    if focus is not None and (await extra_sets(session, user_id))[focus] < MIN_EXTRA_SETS:
        raise FocusDoesntFitError
    if profile.focus is not focus:
        await events.focus_picked(session, user_id, focus)
        profile.focus = focus
    await session.commit()
    return await read_focus(session, user_id)
