"""W1.579: a floor that we do not support is in no number, unless a person brings it back (design: architecture/design/run.md, "Not supported"). The house is
`joblist_house.py`, every size invented: with the garage held by nobody the ground floor has 29.59 m2 in rooms, and about 17.4 m2 in no room."""
import json
from dataclasses import replace

import pytest

from bim.joblist import lines as li
from bim.joblist.floor_said import FloorAnswer
from bim.joblist.held import hold
from bim.reader.not_supported import NOT_SUPPORTED
from bim.run import gates, large_gap, refusals
from bim.run.gates import Refused
from bim.run.refusals import KEY, OUTSIDE, REST
from tests import joblist_house as d
from tests.test_run_large_gap import Seen
from tests.test_run_parts import F, G, Job, facts
from tests.test_space_in_no_room import beside, missing

WHY = "about 17.4 m2 of it is in no room, and the rooms we found have 29.59 m2 of floor"


def job(tmp_path, ground):
    tmp_path.mkdir(exist_ok=True)
    return Job(tmp_path, Seen({G: (ground, d.doors()), F: (d.upper(), d.doors())}))


def drafted(tmp_path, ground, **said):
    run = job(tmp_path, ground)
    run.look(Ground={"says": "yes", **said})
    return run.doubts()[1]


def asked(run):
    return {q["floor"]: q for x in run.go().folders for q in [json.loads((x / "question.json").read_text())]}


def plain(draft):
    """Every line as a person reads it."""
    return [(x.line.storey, x.line.item, x.line.what, x.line.quantity, x.line.unit, x.line.how, x.state) for x in draft.lines]


def test_yes_alone_leaves_it_out_of_every_number_and_says_why_and_what_may_be_done(tmp_path):
    done = drafted(tmp_path, missing())
    assert {x.line.storey for x in done.draft.lines} <= {F, "Whole house"} and F in {x.line.storey for x in done.draft.lines}
    why, = {x.why for x in done.draft.not_measured if x.storey == G and x.why.startswith("Not supported")}
    assert why == (f"Not supported: {WHY}. It can be read once more: start the same run again with --read-again '{G}'. "
                   'Or say at the second stop "outside the house" or "count the rest", and it is counted.')
    assert f"NOT MEASURED: {G}. Why: the sheet 'Not measured'." in done.notes and not any("is in no room" in x for x in done.notes)       # one floor left: no total of a house is made
    fact = next(x for x in reversed(facts(tmp_path)) if (x["step"], x["floor"]) == ("reading", G))
    assert fact["state"] == "failed" and fact["why"] == why
    assert fact[KEY] == {"name": "too much in no room", "found_m2": 29.59, "in_no_room_m2": [17.4]}


def totals(draft, item=li.FLOOR):
    return {x.line.storey: x.description.partition(": ")[2] for x in draft.lines if x.is_total and x.line.item == item}


def test_a_total_that_lacks_a_large_part_of_a_floor_says_it_in_its_own_name(tmp_path):
    """W1.587: "total of the whole house" never stands over a house that lacks most of a floor. Said to be outside the house, it lacks nothing."""
    rest, out = (drafted(tmp_path / x.split()[0], missing(), **{KEY: x}) for x in (REST, OUTSIDE))
    for item in (li.FLOOR, li.CEILING):
        assert totals(rest.draft, item) == {G: "total of the storey, without a large part of it", F: "total of the storey",
                                            "Whole house": f"total of the floors measured, without a large part of {G}"}
        assert totals(out.draft, item) == {G: "total of the storey", F: "total of the storey", "Whole house": "total of the whole house"}
    assert {x.storey for x in rest.draft.lines if x.is_total} == {G, F, "Floors measured"}
    how = next(x.how for x in rest.draft.lines if x.is_total and (x.line.storey, x.line.item) == (G, li.FLOOR))
    assert "ot in it: about 17.4 m2 between walls, in no room" in how
    assert [(x.line.quantity, x.state) for x in rest.draft.lines] == [(x.line.quantity, x.state) for x in out.draft.lines]


def test_the_second_stop_says_it_first_and_the_other_floor_hears_nothing_of_it(tmp_path):
    got = asked(job(tmp_path, beside()))
    text = got[G]["text"]
    assert text.startswith(f"This floor is not supported, and will be in no number, unless you say one of the two things below. {WHY[0].upper()}{WHY[1:]}. These may be rooms, or outside")
    assert text.index("can be read again") < text.index(f'Say "{OUTSIDE}"') < text.index(f'Say "{REST}"') < text.index("Is the scale right")
    assert "listed" not in text and "reading" not in text and text.count("17.4") == 1 + text.count("Not counted on this floor") and f'"{KEY}": "{OUTSIDE}" or "{REST}"' in got[G]["how_to_answer"]
    assert KEY not in got[F] and "not supported" not in got[F]["text"] and got[F]["text"].startswith("Is the scale right")


@pytest.mark.parametrize("word", [OUTSIDE, REST])
def test_brought_back_it_has_every_line_as_before_and_the_first_sheet_says_who_did(tmp_path, monkeypatch, word):
    done = drafted(tmp_path / "now", missing(), **{KEY: word})
    with monkeypatch.context() as m:                          # as it was when nothing was refused
        m.setattr(refusals, "REFUSALS", ())
        before = drafted(tmp_path / "before", missing())
    assert plain(done.draft) == plain(before.draft) and G in {x.line.storey for x in done.draft.lines if x.line.item == li.FLOOR}
    assert done.notes[0] == before.notes[0] and "is in no room" in done.notes[0]                            # with the notice that it had
    note, = (x for x in done.notes if "not supported" in x)
    assert f"This floor is not supported: {WHY}. {refusals.WAYS[word][1]}." in note and "You said" in note


def test_where_no_floor_is_left_the_first_sheet_says_so_and_the_way_back(tmp_path):
    run = Job(tmp_path, Seen({G: (missing(), d.doors())}))
    run.look()
    done = run.doubts()[1]
    way = 'To have those of a floor that is not supported, say "count the rest" at the second stop, or "outside the house" if that is so.'
    assert not done.draft.lines and f"No floor is measured: this draft has no quantities. {way}" in done.notes and f"NOT MEASURED: {G}. Why: the sheet 'Not measured'." in done.notes


@pytest.mark.parametrize("wrong", ["yes", [REST], {REST: True}])
def test_an_answer_that_is_neither_is_refused_with_both(tmp_path, wrong):
    with pytest.raises(Refused, match=f"{KEY}: .* is none of 'outside the house' and 'count the rest'"):
        drafted(tmp_path, missing(), **{KEY: wrong})


def test_a_floor_that_is_supported_has_no_word_of_it(tmp_path):
    done = drafted(tmp_path, d.ground())
    assert G in {x.line.storey for x in done.draft.lines} and not any("supported" in x for x in done.notes)


@pytest.mark.parametrize(("m2", "is_it"), [(7.3, False), (7.5, True)])
def test_it_is_refused_exactly_where_the_notice_stood(m2, is_it):
    """A quarter of 29.59 is 7.40."""
    h = hold([Seen({G: (missing(f"an empty space of {m2:.2f} m2 at (6.50, 3.00) is no room: a room or a shaft not held?"), d.doors())}).reading(gates.Floor(G, None, (), "P-1"), None)])
    assert bool(refusals.seen(h, G)) is bool(large_gap.seen(h, G)) is is_it


def test_a_floor_with_no_room_at_all_is_refused_in_words_of_its_own():
    a = missing()
    a["rooms"] = {}
    h = hold([Seen({G: (a, d.doors())}).reading(gates.Floor(G, None, (), "P-1"), None)])
    assert refusals.seen(h, G)["why"] == "about 17.4 m2 of it is in no room, and we found no room with a floor"


def test_a_floor_that_was_left_out_far_off_or_never_answered_keeps_its_own_reason(tmp_path):
    left = drafted(tmp_path / "a", missing(), says="leave it out")
    assert {x.why for x in left.draft.not_measured if x.storey == G and "left" in x.why} == {"A person left this floor out at the second stop."}
    nobody = job(tmp_path / "b", missing()).go(no_answer=True)
    assert not nobody.draft.lines or G not in {x.line.storey for x in nobody.draft.lines}
    assert KEY not in json.dumps(facts(tmp_path / "b"))


def test_every_line_of_the_list_has_its_name_among_what_is_not_supported():
    assert {r.name for r in refusals.REFUSALS} <= set(NOT_SUPPORTED)


def test_a_new_line_of_the_list_is_refused_with_no_change_of_the_run(tmp_path, monkeypatch):
    more = refusals.Refusal("walls that nobody can read", lambda h, st: {"walls": n} if (n := len(h.model.walls)) and st == F else {}, lambda x: f"it has {x['walls']} walls of a kind we do not read")
    monkeypatch.setattr(refusals, "REFUSALS", (*refusals.REFUSALS, more))
    run = job(tmp_path, d.ground())
    run.look()
    done = run.doubts()[1]
    assert G in {x.line.storey for x in done.draft.lines} and F not in {x.line.storey for x in done.draft.lines}
    assert any(x.why.startswith("Not supported: it has ") for x in done.draft.not_measured if x.storey == F)


def test_no_way_back_is_told_where_no_floor_was_refused(tmp_path):
    run = Job(tmp_path, Seen({G: (d.ground(), d.doors())}))
    run.look(Ground={"says": "leave it out"})
    assert "No floor is measured: this draft has no quantities." in run.doubts()[1].notes
