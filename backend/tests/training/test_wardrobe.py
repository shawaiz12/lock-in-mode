"""The wardrobe's rules (ADR 0045): the usual look for everyone, a free colour per earned
stage kept for good, everything else with Lock In Pro, and a locked saved colour drawn as
the usual one (quietly, the choice kept)."""

import pytest

from lock_in_mode_api.models.enums import BuddyBand, BuddyTee
from lock_in_mode_api.training import wardrobe as closet
from lock_in_mode_api.training.buddy import ATHLETIC_AT, BUFF_AT


def _unlocked(w: closet.Wardrobe) -> tuple[set[str], set[str]]:
    return {i.id for i in w.bands if i.unlocked}, {i.id for i in w.tees if i.unlocked}


def test_a_new_user_has_the_usual_look_only() -> None:
    w = closet.wardrobe(0, False, None, None)
    assert (w.band, w.tee) == (BuddyBand.GOLD, BuddyTee.ORANGE)
    assert _unlocked(w) == ({"gold"}, {"orange"})


def test_every_colour_is_listed_once_usual_first_then_earned_then_pro() -> None:
    w = closet.wardrobe(0, False, None, None)
    assert [i.id for i in w.bands] == ["gold", "mint", "sky", "pink", "violet", "white"]
    assert [i.id for i in w.tees] == ["orange", "charcoal", "navy", "forest", "plum", "teal"]
    assert {i.id for i in w.bands} == set(BuddyBand)
    assert {i.id for i in w.tees} == set(BuddyTee)
    assert [i.how for i in w.bands][:3] == ["usual", "earned", "pro"]


@pytest.mark.parametrize(
    ("kept", "bands", "tees"),
    [
        (ATHLETIC_AT - 1, {"gold"}, {"orange"}),
        (ATHLETIC_AT, {"gold", "mint"}, {"orange"}),
        (BUFF_AT - 1, {"gold", "mint"}, {"orange"}),
        (BUFF_AT, {"gold", "mint"}, {"orange", "charcoal"}),
    ],
)
def test_each_earned_stage_brings_one_free_colour(
    kept: int, bands: set[str], tees: set[str]
) -> None:
    assert _unlocked(closet.wardrobe(kept, False, None, None)) == (bands, tees)


def test_earned_colours_say_when() -> None:
    w = closet.wardrobe(0, False, None, None)
    mint = next(i for i in w.bands if i.id == BuddyBand.MINT)
    charcoal = next(i for i in w.tees if i.id == BuddyTee.CHARCOAL)
    assert (mint.how, mint.earned_at, charcoal.earned_at) == ("earned", ATHLETIC_AT, BUFF_AT)
    sky = next(i for i in w.bands if i.id == BuddyBand.SKY)
    assert (sky.how, sky.earned_at) == ("pro", None)


def test_pro_unlocks_everything_from_day_one() -> None:
    w = closet.wardrobe(0, True, BuddyBand.VIOLET, BuddyTee.TEAL)
    assert _unlocked(w) == ({b.value for b in BuddyBand}, {t.value for t in BuddyTee})
    assert (w.band, w.tee) == (BuddyBand.VIOLET, BuddyTee.TEAL)


def test_a_saved_pro_colour_is_drawn_as_the_usual_one_once_pro_ends() -> None:
    w = closet.wardrobe(BUFF_AT, False, BuddyBand.VIOLET, BuddyTee.TEAL)
    assert (w.band, w.tee) == (BuddyBand.GOLD, BuddyTee.ORANGE)


def test_an_earned_colour_stays_worn_without_pro() -> None:
    w = closet.wardrobe(BUFF_AT, False, BuddyBand.MINT, BuddyTee.CHARCOAL)
    assert (w.band, w.tee) == (BuddyBand.MINT, BuddyTee.CHARCOAL)


def test_can_wear_needs_both_colours_unlocked() -> None:
    w = closet.wardrobe(ATHLETIC_AT, False, None, None)
    assert closet.can_wear(w, BuddyBand.MINT, BuddyTee.ORANGE)
    assert not closet.can_wear(w, BuddyBand.MINT, BuddyTee.CHARCOAL)
    assert not closet.can_wear(w, BuddyBand.SKY, BuddyTee.ORANGE)
