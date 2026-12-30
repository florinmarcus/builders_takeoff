"""Which boxes may be roof lights, and their words (W1.419; architecture/design/bim-reader-job.md, "Roof lights"). Every place and size here is invented."""
from __future__ import annotations

from dataclasses import dataclass

import pytest

from bim.reader.job.roof_lights import HATCH, OTHER, ROOF_LIGHT, UNSURE, WORD, agreed, candidates, settled


@dataclass(frozen=True)
class B:
    corners: tuple
    cross: str | None = None


def box(x, y, a, b, cross=None):
    return B(((x, y), (x + a, y), (x + a, y + b), (x, y + b)), cross)


WEST, EAST = [[(0, 0), (5, 0), (5, 6), (0, 6)]], [[(5.1, 0), (8, 0), (8, 6), (5.1, 6)]]
SPACES = {"R1": WEST, "R2": EAST}


def got(boxes, words=()):
    return [(c.id, c.corners is not None, c.crossed, c.word) for c in candidates(boxes, words, SPACES)]


def test_each_crossed_box_in_a_space_from_the_lowest_left():
    assert got([box(6, 3, 1, 1, "dashed"), box(1, 1, 1.2, 1, "whole")]) == [("K1", True, True, ""), ("K2", True, True, "")]
    assert candidates([box(6, 3, 1, 1, "dashed"), box(1, 1, 1.2, 1, "whole")], (), SPACES)[0].at == (1.6, 1.5)


def test_a_plain_box_with_no_word_is_none():
    assert got([box(1, 1, 1.2, 1)]) == []


def test_a_box_outside_every_space_is_none_as_on_a_lower_roof_seen_from_above():
    assert got([box(9, 1, 1, 1, "dashed")], [("RL1", (9.5, 1.5))]) == []


def test_a_box_over_a_wall_between_two_rooms_is_asked_about_once():
    assert got([box(4.5, 1, 1.2, 1, "dashed")]) == [("K1", True, True, "")]


def test_every_box_round_a_word_is_offered_but_the_room():
    outer, inner = box(1, 1, 2.6, 1.4), box(1.1, 1.1, 2.4, 1.2)
    two = candidates([outer, inner, box(0, 0, 5, 6), box(1, 4, 1, 1)], [("Rooflight RL1", (2, 1.6))], SPACES)
    assert [(c.corners, c.crossed, c.word, c.word_at) for c in two] == [(b.corners, False, "Rooflight RL1", (2, 1.6)) for b in (inner, outer)]


@pytest.mark.parametrize(("said", "held"), [(("roof light", "something else"), 0), (("something else", "roof light"), 1), (("roof light", "roof light"), None),
                                            (("something else", "something else"), None), (("hatch", "cannot tell"), None)])
def test_of_the_boxes_round_a_word_one_is_the_light_or_the_word_is_one_question(said, held):
    two = candidates([box(1, 1, 2.6, 1.4), box(1.1, 1.1, 2.4, 1.2)], [("RL1", (2, 1.6))], SPACES)
    look = dict(zip(("K1", "K2"), said, strict=True))
    ((c, what),) = settled(two, [look, look])
    assert (c.corners, what) == ((two[held].corners, ROOF_LIGHT) if held is not None else (None, UNSURE)) and c.word == "RL1"
    assert held is not None or c.at == (2, 1.6)


def test_a_word_by_a_crossed_box_that_is_something_else_is_a_question_and_a_box_with_no_word_is_none():
    two = candidates([box(1, 1, 1, 1, "dashed"), box(6, 1, 1, 1, "dashed")], [("RL1", (1.5, 2.3))], SPACES)
    no = {"K1": OTHER, "K2": OTHER}
    assert [(c.id, c.corners is None, w) for c, w in settled(two, [no, no])] == [("K1", True, UNSURE), ("K2", False, OTHER)]
    (one, _) = settled(two, [no, {**no, "K1": ROOF_LIGHT}])
    assert one[1] == UNSURE and one[0].corners is not None


def test_the_room_s_own_box_is_no_outline_of_a_word_in_it():
    (c,) = candidates([box(0, 0, 5, 6), box(-0.3, -0.3, 5.6, 6.6)], [("RL1", (2, 1.7))], SPACES)
    assert c.corners is None and c.at == (2, 1.7)


def test_two_words_in_one_box_ask_once():
    assert len(got([box(1, 1, 2.4, 1.2)], [("RL1", (2, 1.4)), ("ROOFLIGHT OVER", (2, 1.8))])) == 1


def test_a_word_beside_a_crossed_box_is_that_box_s():
    assert got([box(1, 1, 1, 1, "dashed")], [("RL2", (2.3, 1.5))]) == [("K1", True, True, "RL2")]


def test_a_tag_in_a_plain_box_is_that_box_s_also_beside_a_crossed_one():
    """RL1 in a crossed light and RL2 in a dashed one, 0.3 m apart."""
    crossed, plain = box(1, 1, 1, 1, "dashed"), box(2.3, 1, 1, 1)
    for first in (("RL1", (1.5, 1.5)), ("RL1", (1.5, 2.2))):
        assert got([crossed, plain], [first, ("RL2", (2.4, 1.5))]) == [("K1", True, True, "RL1"), ("K2", True, False, "RL2")]


def test_a_second_word_by_a_crossed_box_is_not_lost():
    crossed = box(1, 1, 1, 1, "dashed")
    assert got([crossed], [("RL1", (1.5, 2.2)), ("RL2", (2.3, 1.5))]) == [("K1", True, True, "RL1"), ("K2", False, False, "RL2")]
    assert got([crossed], [("RL1", (1.5, 1.7)), ("ROOFLIGHT", (1.5, 1.3))]) == [("K1", True, True, "RL1")]          # both in it: one light


def test_a_word_in_the_box_goes_before_one_beside_it():
    crossed = box(1, 1, 1, 1, "dashed")
    assert got([crossed], [("RL1", (1.5, 2.2)), ("RL2", (1.5, 1.5))]) == [("K1", True, True, "RL2"), ("K2", False, False, "RL1")]


def test_a_word_with_no_box_is_a_question_and_no_look_is_asked():
    assert [(c.corners, w) for c, w in settled(candidates([], [("RL1", (2, 1.6))], SPACES), [])] == [(None, UNSURE)]


def test_a_word_goes_to_the_nearer_of_two_crossed_boxes():
    assert [c[3] for c in got([box(1, 1, 1, 1, "dashed"), box(2.6, 1, 1, 1, "dashed")], [("RL2", (2.4, 1.5))])] == ["", "RL2"]


def test_a_word_with_no_box_is_asked_about_with_no_corners():
    assert got([box(1, 1, 1, 1, "dashed")], [("skylight over", (4, 5))]) == [("K1", True, True, ""), ("K2", False, False, "skylight over")]


def test_a_box_under_the_least_size_is_none():
    assert got([box(1, 1, 0.5, 0.5, "whole")]) == []
    assert len(got([box(1, 1, 0.6, 0.5, "whole")])) == 1


@pytest.mark.parametrize("text", ["RL1", "RL", "RL 2", "RFL-03", "rooflight", "Roof light over", "NEW ROOF-LIGHTS", "Skylight", "RL2a"])
def test_a_roof_light_s_word(text):
    assert WORD.search(text)


@pytest.mark.parametrize("text", ["RL 45.230", "RL45.23", "RL +12.400", "GIRL", "WORLD", "downlight", "roof", "light well", "RL 102", "FRL", "Rlx"])
def test_what_is_no_roof_light_s_word(text):
    assert not WORD.search(text)


@pytest.mark.parametrize(("one", "two", "together"), [
    (ROOF_LIGHT, ROOF_LIGHT, ROOF_LIGHT), (HATCH, HATCH, HATCH), (OTHER, OTHER, OTHER), (UNSURE, UNSURE, UNSURE), (ROOF_LIGHT, OTHER, UNSURE), (HATCH, ROOF_LIGHT, UNSURE),
    (ROOF_LIGHT, UNSURE, UNSURE), (OTHER, UNSURE, UNSURE), (HATCH, OTHER, OTHER)])
def test_two_looks_must_agree_else_it_is_a_question(one, two, together):
    assert agreed([{"K1": one}, {"K1": two}], ["K1"]) == agreed([{"K1": two}, {"K1": one}], ["K1"]) == {"K1": together}
