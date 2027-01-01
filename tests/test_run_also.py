"""W1.523: beside the question at the third stop stands every other one that is open, for the session to say which of them the same answer serves."""
import json

import pytest

from bim.joblist import questions as qs
from bim.joblist.answers import Spot
from bim.run import also, money
from tests.run_house import Job

CEILING, LOST = qs.ASKED["ceiling"][1], qs.ASKED["inside_wall_lost"][1]


def a_question(kind, size, *places, choices=CEILING, storey="Ground floor"):
    return money.Asked(kind, f"about {kind}", (), tuple((None, Spot(p, storey, f"says {p}", choices, ((), ()), (), (), ())) for p in places), size, 1.0)


def test_the_other_big_and_medium_places_are_listed_each_with_an_id_of_its_own():
    now = a_question("ceiling", money.MEDIUM, "c1", "c2")
    left = [a_question("outside_wall_lost", money.BIG, "w1", "w2", choices=LOST), now, a_question("inside_wall_lost", money.MEDIUM, "i1", choices=LOST), a_question("no_name", money.SMALL, "n1")]
    got = also.asked(also.still_open(left, now), {"Ground floor": "k1", "First floor": "k2"})["also_open"]
    assert [(x["id"], x["place"], x["floors"], x["says"], x["stands_on"]) for x in got] == [
        (f"a{n}", p, ["Ground floor"], [f"says {p}"], {"Ground floor": "k1"}) for n, p in enumerate(("w1", "w2", "i1"), 1)]
    assert also.asked(also.still_open([now], now), {}) == {}


def test_a_person_must_say_yes_to_what_changes_a_thing_and_to_every_big_one():
    def yes(size, *does):
        return [also.needs_yes(a_question("x", size, "p"), qs.Choice("k", "words", d)) for d in does]
    assert yes(money.MEDIUM, qs.SETTLES, qs.KEPT) == [False, False] and yes(money.BIG, qs.SETTLES, qs.KEPT) == [True, True]
    assert all(yes(money.MEDIUM, *(d for d in qs.THEN if d not in (qs.SETTLES, qs.KEPT))))
    assert not also.needs_yes(a_question("x", money.BIG, "p"), qs.DONT_KNOW)


def test_the_file_of_a_drawn_house_has_them_all_and_a_picture_for_each_floor(tmp_path):
    pytest.importorskip("pymupdf")
    job = Job(tmp_path, ("Ground floor", "First floor"))
    job.sheets()
    job.go()
    job.yes()
    job.go()
    (folder,) = job.open(3).values()
    q = json.loads((folder / "question.json").read_text())
    beside = q["also_open"]
    assert [x["id"] for x in beside] == [f"a{n}" for n in range(1, len(beside) + 1)] and len({x["place"] for x in beside}) == len(beside)
    assert not {x["place"] for x in beside} & set(q["places"]) and {x["size"] for x in beside} <= {"big", "medium"}
    floors = {f for x in beside for f in x["floors"]}
    assert sorted(p.name for p in folder.glob("also-*.png")) == [f"also-{n}.png" for n, f in enumerate(("Ground floor", "First floor"), 1) if f in floors]
