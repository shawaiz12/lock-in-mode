"""The buddy's wardrobe (ADR 0045). Pure rules, no database.

Two things change: the band colour (his headband or her scrunchie, with the wristband, the
sneaker stripe and her earrings) and the tee colour. Nothing about the body or the face
(character bible §2 rule 8), and the stage story (taped sneakers, the Buff towel) stays.

Who has what:
    the usual look (gold band, orange tee)   everyone, always
    one colour per earned stage              free, kept FOREVER: it follows the highest
                                             stage reached from kept weeks in total, which
                                             never goes down (a long-break drop keeps it)
    every other colour                       Lock In Pro

A saved colour that's locked again (Pro ended) is drawn as the usual look, quietly: the
choice stays saved and comes back with Pro. Nothing ever says it was lost.

.NET: a pure static class, like the build-stage rules next to it.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

from lock_in_mode_api.models.enums import BuddyBand, BuddyTee
from lock_in_mode_api.training.buddy import ATHLETIC_AT, BUFF_AT

USUAL_BAND = BuddyBand.GOLD
USUAL_TEE = BuddyTee.ORANGE

# The free colours each earned stage brings (kept weeks that earn the stage).
EARNED_BANDS: dict[BuddyBand, int] = {BuddyBand.MINT: ATHLETIC_AT}
EARNED_TEES: dict[BuddyTee, int] = {BuddyTee.CHARCOAL: BUFF_AT}

type How = Literal["usual", "earned", "pro"]


@dataclass(frozen=True)
class Item[E: StrEnum]:
    id: E
    how: How  # usual: everyone; earned: free at `earned_at` kept weeks; pro: Lock In Pro
    earned_at: int | None  # kept weeks, for "earned" only
    unlocked: bool


@dataclass(frozen=True)
class Wardrobe:
    bands: list[Item[BuddyBand]]
    tees: list[Item[BuddyTee]]
    band: BuddyBand  # what the buddy wears now
    tee: BuddyTee


def _items[E: StrEnum](
    every: type[E], usual: E, earned: dict[E, int], kept: int, pro: bool
) -> list[Item[E]]:
    """In the app's order: the usual look first, then the earned ones, then Pro's."""

    def item(one: E) -> Item[E]:
        if one == usual:
            return Item(one, "usual", None, True)
        if one in earned:
            return Item(one, "earned", earned[one], pro or kept >= earned[one])
        return Item(one, "pro", None, pro)

    order = [usual, *sorted(earned, key=lambda e: earned[e])]
    order += [one for one in every if one not in order]
    return [item(one) for one in order]


def _worn[E: StrEnum](saved: E | None, usual: E, items: list[Item[E]]) -> E:
    if saved is None:
        return usual
    return saved if next(i for i in items if i.id == saved).unlocked else usual


def wardrobe(
    kept_weeks: int, pro: bool, saved_band: BuddyBand | None, saved_tee: BuddyTee | None
) -> Wardrobe:
    """`kept_weeks`: in total (training/buddy.py), so an earned colour is never taken away."""
    bands = _items(BuddyBand, USUAL_BAND, EARNED_BANDS, kept_weeks, pro)
    tees = _items(BuddyTee, USUAL_TEE, EARNED_TEES, kept_weeks, pro)
    return Wardrobe(
        bands=bands,
        tees=tees,
        band=_worn(saved_band, USUAL_BAND, bands),
        tee=_worn(saved_tee, USUAL_TEE, tees),
    )


def can_wear(w: Wardrobe, band: BuddyBand, tee: BuddyTee) -> bool:
    return all(i.unlocked for i in w.bands if i.id == band) and all(
        i.unlocked for i in w.tees if i.id == tee
    )
