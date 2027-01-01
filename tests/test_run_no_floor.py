"""The third stop asks how many m2 have no floor, and the draft follows (W1.508; design: architecture/design/run.md, "How many m2 have no floor").
From the stop to the draft on the house of `joblist_house.py`, every size invented: upstairs a Landing of 30.00 m2 and a Bathroom of 17.40 m2."""
from __future__ import annotations

import json
from dataclasses import replace

import pytest

from bim.joblist import lines as li
from bim.joblist import questions as qs
from bim.run import how_many
from bim.run.gates import Refused
from bim.run.run import Stop
from tests import joblist_house as d
from tests.test_joblist_doubts import F, G
from tests.test_no_floor_there import STRAIGHT, Seen, box, word
from tests.test_run_parts import Fake
from tests.test_run_parts import Job as Base

OVER_TWO = (Seen(box(4.0, 0, 2.2, 3.0), True, True),)        # a stair drawn over the landing and the bathroom
MAYBE = Seen(box(0, 4.0, 0.9, 1.5), True, False, ("the width is not certain",))


class Stairs(Fake):
    def __init__(self, up, stairs=()):
        super().__init__({G: (d.ground(), d.doors()), F: (up, d.doors())})
        self.stairs = {G: (), F: stairs}

    def reading(self, f, at):
        return replace(super().reading(f, at), stairs=self.stairs[f.name])


class Job(Base):
    """Every question is answered "I don't know", but the one of this kind: it stands open, or takes what `answer` makes of it."""

    def to(self, kind):
        while isinstance(got := self.go(), Stop):
            q = json.loads((got.folders[0] / "question.json").read_text())
            if q["question"] == kind:
                return got.folders[0], q
            self.say(got.folders[0], choice="unknown")
        raise AssertionError(f"{kind} is not asked")

    def end(self):
        while isinstance(got := self.go(), Stop):
            self.say(got.folders[0], choice="unknown")
        return got


def job(tmp_path, up=None, stairs=()):
    out = Job(tmp_path, Stairs(up or word("STAIR"), stairs))
    out.look()
    return out


def floor(got, what):
    return next((x for x in got.draft.lines if (x.line.storey, x.line.item, x.line.what) == (F, li.FLOOR, what)), None)


def by_name(q, place):
    return {x["called"]: name for name, x in q["m2"][place]["rooms"].items()}


def cells(got):
    return [(x.ref, x.line, x.state, x.how) for x in got.draft.lines], got.draft.causes, got.notes


def test_one_room_from_the_stop_to_the_floor_line_and_the_total(tmp_path):
    j = job(tmp_path)
    folder, q = j.to("stair_in")
    place, = q["places"]
    assert 'If you say "Yes, the stair is in here": How many m2 of this room have no floor? At most 30.00 m2. Leave out what you do not know.' in q["text"]
    assert q["m2"] == {place: {"most": 30.0}} and '"m2"' in q["how_to_answer"] and '"m2"' not in q["text"]
    assert [c.get("with_m2") for c in q["choices"] if c["key"] == "some"] == [qs.THEN[qs.NO_FLOOR]]
    j.say(folder, choice="some", m2={place: 4.2})
    got = j.end()
    assert (floor(got, "Landing").line.quantity, floor(got, "Landing").state) == (pytest.approx(25.8), "By your answer")
    assert floor(got, li.TOTAL).line.quantity == pytest.approx(43.2)
    assert [x.m2 for of in j.steps.given for x in of if x.m2] == [{place: 4.2}]                      # for the list saved beside the draft


def test_two_rooms_at_one_place_each_with_its_own(tmp_path):
    j = job(tmp_path, d.upper(), OVER_TWO)
    folder, q = j.to("stair_in")
    place, = q["places"]
    assert "Landing: how many m2 of this room have no floor? At most 30.00 m2. Bathroom: how many" in q["text"]
    of = by_name(q, place)
    j.say(folder, choice="some", m2={place: {of["Landing"]: 3.0, of["Bathroom"]: 1.2}})
    got = j.end()
    assert (floor(got, "Landing").line.quantity, floor(got, "Bathroom").line.quantity, floor(got, li.TOTAL).line.quantity) == (
        pytest.approx(27.0), pytest.approx(16.2), pytest.approx(43.2))


def test_what_is_off_already_is_said_beside_the_question(tmp_path):
    _, q = job(tmp_path, d.upper(), (STRAIGHT, MAYBE)).to("stair_more")
    assert "beside the 2.70 m2 already taken off? Do not count those again. At most 27.30 m2." in q["text"]


@pytest.mark.parametrize("more", [{}, {"m2": {}}])
def test_with_no_m2_the_draft_is_as_the_list_has_it_without(tmp_path, more, monkeypatch):
    j = job(tmp_path)
    folder, _ = j.to("stair_in")
    j.say(folder, choice="some", **more)
    got = j.end()
    line = floor(got, "Landing")
    assert (line.line.quantity, line.state) == (30.0, "In doubt") and "written down" in line.how
    assert all(not x.m2 for of in j.steps.given for x in of)


WRONG = {
    "too much": (lambda p: {p: 30.5}, "30.50 m2 is more than the 30.00 m2 of floor that is there"), "less than none": (lambda p: {p: -1}, "The m2 must be a number"),
    "a word": (lambda p: {p: "some"}, "The m2 must be a number"), "a yes": (lambda p: {p: True}, "The m2 must be a number"), "nothing": (lambda p: {p: None}, "The m2 must be a number"),
    "by room": (lambda p: {p: {"R1": 3}}, "about one room: give one number"), "no place": (lambda p: 4.2, "by its place"), "another place": (lambda p: {"stair_in|x": 1}, "by its place")}


@pytest.mark.parametrize("why", WRONG)
def test_what_cannot_be_taken_is_refused_in_a_plain_sentence_and_the_stop_stays_open(tmp_path, why):
    m2, says = WRONG[why]
    j = job(tmp_path)
    folder, q = j.to("stair_in")
    j.say(folder, choice="some", m2=m2(q["places"][0]))
    with pytest.raises(Refused, match=says):
        j.go()
    assert not (tmp_path / "draft").exists()
    j.say(folder, choice="some", m2={q["places"][0]: 4.2})
    assert floor(j.end(), "Landing").line.quantity == pytest.approx(25.8)


def test_a_refused_number_adds_no_minutes_to_the_persons_time(tmp_path):
    """The clock counts what a person spent, once: also where the answer is given again with times of its own."""
    j = job(tmp_path)
    folder, q = j.to("stair_in")
    before = json.loads((tmp_path / "clock.json").read_text())
    j.say(folder, choice="some", m2={q["places"][0]: 30.5})
    with pytest.raises(Refused):
        j.go()
    after = json.loads((tmp_path / "clock.json").read_text())
    assert len(after.pop("starts")) == len(before.pop("starts")) + 1 and after == before                # the machine's own minutes are apart


def test_an_m2_for_a_place_that_nothing_asks_about_any_more_goes_with_its_answer():
    assert how_many.taken({"stair_in|x": 3.0}, ["stair_in|x"], [{}], []) == {}


def test_m2_beside_an_answer_that_takes_none_is_refused(tmp_path):
    j = job(tmp_path)
    folder, q = j.to("stair_in")
    j.say(folder, choice="none", m2={q["places"][0]: 4.2})
    with pytest.raises(Refused, match='"No stair here" takes no m2 here'):
        j.go()


def test_one_number_for_two_rooms_is_refused_with_their_names(tmp_path):
    j = job(tmp_path, d.upper(), OVER_TWO)
    folder, q = j.to("stair_in")
    j.say(folder, choice="some", m2={q["places"][0]: 4.2})
    with pytest.raises(Refused, match="about Landing and Bathroom. Give the m2 of each room"):
        j.go()


def test_a_question_that_takes_no_m2_is_as_it_was(tmp_path):
    _, q = job(tmp_path).to("ceiling")
    assert not {"m2", "how_to_answer"} & set(q) and "m2 " not in q["text"] and not any("with_m2" in c for c in q["choices"])


def test_the_m2_go_with_the_answer_when_its_floor_is_read_again(tmp_path):
    j = job(tmp_path)
    folder, q = j.to("stair_in")
    j.say(folder, choice="some", m2={q["places"][0]: 4.2})
    j.steps.key = lambda f: "read again"
    j.look()
    got = j.end()
    said = [x for x in got.notes if "was not used, as its floor was read again" in x]
    assert floor(got, "Landing").line.quantity == 30.0 and any("Is there a stair in this space?" in x for x in said) and not any("m2" in x for x in said)


@pytest.mark.parametrize(("up", "stairs", "kind", "free", "says"), [
    (word("STAIR"), (), "stair_in", 30.0, ", and nothing comes off this room, as you said"),
    (d.upper(), (STRAIGHT, MAYBE), "stair_more", 27.3, ", and nothing more comes off this room, as you said")], ids=["nothing off", "a stair off already"])
def test_nought_is_said_in_plain_words(tmp_path, up, stairs, kind, free, says):
    j = job(tmp_path, up, stairs)
    folder, q = j.to(kind)
    j.say(folder, choice="some", m2={q["places"][0]: 0})
    got = j.end()
    line = floor(got, "Landing")
    assert line.line.quantity == pytest.approx(free) and line.state == "By your answer" and says in line.how and "0.00" not in line.how
    said, = (x.said for x in got.draft.replies if "comes off this room" in x.said)
    assert said.endswith(says.removeprefix(", and ").removesuffix(", as you said"))
