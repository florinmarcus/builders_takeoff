"""The single run with no PDF and no AI: made-up steps handed in, the floors of `tests/joblist_house.py` (design: architecture/design/run.md)."""
from __future__ import annotations

import ast
import json
import os
import re
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from bim.joblist import answers, needs
from bim.joblist import lines as li
from bim.joblist import questions as qs
from bim.joblist.doubts import KINDS, SAYS_THE_STAIR, US, Doubt, told
from bim.joblist import not_counted as nc
from bim.joblist.floor_said import FloorAnswer
from bim.joblist.held import Reading, hold
from bim.run import clock, gates, how_high, listing, money, work
from bim.run.gates import Page, Refused
from bim.run.job import Found
from bim.run.listing import Storey
from bim.run.run import ONCE, Done, Read, Stop, go
from bim.run.status import Status
from tests import joblist_house as h

G, F, S = "Ground floor", "First floor", "Second floor"
SHOWN = {"shown": "2026-03-02T09:00:00+00:00", "answered": "2026-03-02T09:01:00+00:00", "pauses": []}


def tagged(first: int, *at: float, doubt: str = ""):
    """Doors in the wall between the two rooms, at these places along it."""
    return h.doors(*(h.door(first + n, "P", (h.P + 0.05, y), **({"doubts": [doubt]} if doubt else {})) for n, y in enumerate(at)))


def house(**changed):
    out = {G: (h.ground(), tagged(1, 1.5)), F: (h.upper(), tagged(11, 1.5)), S: (h.upper(), tagged(21, 1.5))}
    return {k: v for k, v in (out | changed).items() if v}


class Fake:
    """The steps as a test makes them up. `fails`: floors no one can read; `scales`: those the code finds."""

    def __init__(self, floors, fails=(), scales=None):
        self.floors, self.fails, self.scales, self.log = floors, dict(fails), scales or {}, []

    def pages(self):
        return [Page(f"{n}.pdf", 1) for n in (*self.floors, "Site")]

    def show_pages(self, to):
        to.write_bytes(b"picture")

    def mark(self):
        return "all"

    def shut(self):
        return 0

    def what_job(self, at):
        return Found(None, why="The papers are not looked at here.")

    def show_job(self, x, at):
        return "drawn"

    def drop_job(self, at):
        pass

    def key(self, f):
        return f"{f.scale}-{f.sure}"

    def read(self, f, at, tell):
        if f.name in self.fails:
            return Read(50, "", self.fails[f.name])
        if (scale := f.scale or self.scales.get(f.name, 50)) is not None and not at.exists():
            at.mkdir(parents=True)
            self.log.append((f.name, scale))
            tell("01 look", "started")
            tell("01 look", "done")
        return Read(scale, "as the test says")

    def reading(self, f, at):
        return Reading(f.name, *self.floors[f.name], 50, f.number)            # the floors of `joblist_house` are in metres: the real change of scale is in `test_run.py`

    def show_floor(self, f, at, got, to):
        to.write_bytes(b"picture")

    def show_doubt(self, x, floors, to):
        to.write_bytes(b"picture")

    def check(self, floors, answers, to):
        self.given = [*getattr(self, "given", ()), list(answers)]
        self.checked = [*getattr(self, "checked", ()), [f.name for f, *_ in floors]]
        to.mkdir(parents=True)
        return []

    def write(self, d, notes, to, beside):
        self.pictures, self.unused = beside.stops, list(beside.unused)
        to.mkdir(parents=True)
        (to / "draft.txt").write_text("\n".join(notes))
        return to / "draft.txt"

    def names(self):
        return {"made_by": "0000000", "job": "A made-up house", "run": "a1b2"}

    def drawing(self, f, at):
        return {"picture": "data:image/png;base64,AAAA", "box": [-1.0, -1.0, 9.0, 7.0]}


class Job:
    def __init__(self, home: Path, steps: Fake, not_yours=(), kind="new", **more):
        self.home, self.steps = home, steps
        (home / "gate1").mkdir()
        (home / "job" / "all").mkdir(parents=True)
        self.say(home / "job" / "all", says="put right", kind=kind)
        self.say(home / "gate1", floors=[{"name": n, "file": f"{n}.pdf", "box_mm": [0, 0, 100, 100], "number": f"P-{k}"} for k, n in enumerate(steps.floors, 1)], not_yours=list(not_yours), set_up=SHOWN, **more)

    def say(self, folder, **said):
        (folder / "answer.json").write_text(json.dumps({**SHOWN, **said}))

    def go(self, **more):
        return go(self.steps, self.home, **more)

    def look(self, **by_floor):
        """Gate 2: yes, but for what is said of a floor under its first word."""
        for folder in self.go().folders:
            name = json.loads((folder / "question.json").read_text())["floor"]
            self.say(folder, **by_floor.get(name.split()[0], {"says": "yes"}))

    def doubts(self, choice="unknown"):
        out = []
        while isinstance(got := self.go(), Stop):
            assert got.gate == 3
            out.append(json.loads((got.folders[0] / "question.json").read_text()))
            self.say(got.folders[0], choice=choice)
        return out, got


def get(d, storey, item, what=None):
    return [x.line for x in d.lines if (x.line.storey, x.line.item) == (storey, item) and what in (None, x.line.what)]


# ---- the clock -------------------------------------------------------------------------------------------------------------------------------

def test_the_clock_adds_up_a_day_with_a_pause_and_a_missing_time(tmp_path):
    def at(x):
        return f"2026-03-02T{x}+00:00"
    c = clock.Clock(tmp_path / "clock.json")
    c.add(clock.SET_UP, "", "gate1", {"shown": at("08:40:00"), "answered": at("09:00:00")})
    c.add("gate 1", "", "gate1", {"shown": at("09:00:00"), "answered": at("09:12:00"), "pauses": [{"from": at("09:03:00"), "to": at("09:08:00")}, {"from": at("09:06:00"), "to": at("09:10:00")}]})
    c.add("gate 2", G, "a", {"shown": at("09:12:00"), "answered": at("09:13:30")})
    c.add("gate 2", F, "b", {"shown": at("09:14:00")})
    c.add("gate 3", G, "01", {"shown": at("13:00:00"), "answered": "2026-03-02T15:00:30+02:00"})
    c.save()
    rows = {(r.gate, r.floor): (r.minutes, r.timed, r.not_timed) for r in clock.Clock(tmp_path / "clock.json").rows()}
    assert rows == {("gate 1", ""): (5.0, 1, 0), ("gate 2", G): (1.5, 1, 0), ("gate 2", F): (None, 0, 1), ("gate 3", G): (0.5, 1, 0), (clock.SET_UP, ""): (20.0, 1, 0)}
    assert clock.said(c.rows())[-2:] == ["All stops: 7.0 minutes, and 1 answer not timed", "Set-up by hand, apart from them: 20.0 minutes"]
    assert "gate 2, First floor: 1 answer not timed" in clock.said(c.rows())


@pytest.mark.parametrize("t", [{}, {"shown": "2026-03-02T09:00:00", "answered": "2026-03-02T09:01:00"}, {"shown": SHOWN["answered"], "answered": SHOWN["shown"]}, {"shown": "nine", "answered": SHOWN["answered"]},
                               {**SHOWN, "pauses": [{"from": SHOWN["shown"]}]}])
def test_a_time_that_is_missing_or_cannot_be_is_not_timed_and_never_a_zero(t):
    assert clock.minutes(t) is None


def test_an_answer_changed_later_keeps_the_first_ones_minutes(tmp_path):
    c = clock.Clock(tmp_path / "clock.json")
    c.add("gate 2", G, "a", {**SHOWN, "says": "yes"})
    c.add("gate 2", G, "a", {**SHOWN, "says": "yes"})         # the next start of the run
    c.add("gate 2", G, "a", {**SHOWN, "says": "leave it out"})                               # changed, and nobody wrote new times
    c.add("gate 2", G, "a", {**SHOWN, "says": "leave it out"})
    c.add("gate 2", G, "a", {"shown": "2026-03-03T09:00:00+00:00", "answered": "2026-03-03T09:02:00+00:00", "says": "yes"})
    (row,) = c.rows()
    assert (row.minutes, row.timed, row.not_timed) == (3.0, 2, 1)


def test_times_put_right_in_an_answer_take_the_place_of_the_old_ones(tmp_path):
    def at(x):
        return f"2026-03-02T{x}:00+00:00"
    c = clock.Clock(tmp_path / "clock.json")

    def row():
        c.save()
        (r,) = clock.Clock(c.path).rows()
        return r.minutes, r.timed, r.not_timed
    c.add("gate 2", G, "a", {"says": "yes", "shown": at("09:00")})
    assert row() == (None, 0, 1)
    c.add("gate 2", G, "a", {"says": "yes", "shown": at("09:00"), "answered": at("10:00")})
    assert row() == (60.0, 1, 0)
    c.add("gate 2", G, "a", {"says": "yes", "shown": at("09:00"), "answered": at("10:00"), "pauses": [{"from": at("09:01"), "to": at("09:31")}]})
    assert row() == (30.0, 1, 0)
    c.add("gate 2", G, "a", {"says": "yes", "shown": at("09:00"), "answered": at("09:02")})
    assert row() == (2.0, 1, 0)


def test_the_set_up_counts_again_only_when_somebody_set_something_up_again(tmp_path):
    c = clock.Clock(tmp_path / "clock.json")
    c.add(clock.SET_UP, "", "gate1", {"floors": [1]}, SHOWN)
    c.add(clock.SET_UP, "", "gate1", {"floors": [1, 2]}, SHOWN)
    assert [(r.minutes, r.timed, r.not_timed) for r in c.rows()] == [(1.0, 1, 0)]
    c.add(clock.SET_UP, "", "gate1", {"floors": [1, 2]}, {"shown": "2026-03-03T09:00:00+00:00", "answered": "2026-03-03T09:05:00+00:00"})
    assert [(r.minutes, r.timed, r.not_timed) for r in c.rows()] == [(6.0, 2, 0)]


# ---- what an answer may hold -----------------------------------------------------------------------------------------------------------------

FLOOR = {"name": G, "file": "a.pdf", "page": 1, "box_mm": [1, 2, 3, 4], "number": "P-1"}
PAGES = [Page("a.pdf", 1)]


@pytest.mark.parametrize(("got", "why"), [
    ({"floors": []}, "no floor"), ({"floors": [FLOOR], "by": "somebody"}, "may not hold 'by'"), ({"floors": [{**FLOOR, "seen_by": "somebody"}]}, "may not hold"), ({"floors": [FLOOR, {**FLOOR, "name": G.upper()}]}, "one name"),
    ({"floors": [{**FLOOR, "name": "Level -1"}, {**FLOOR, "name": "Level 1"}]}, "'Level -1' and 'Level 1' differ in signs alone"),
    ({"floors": [{**FLOOR, "page": 2}]}, "no page of the folder"), ({"floors": [{k: v for k, v in FLOOR.items() if k != "box_mm"}]}, "box_mm"), ({"floors": [{**FLOOR, "box_mm": [3, 2, 1, 4]}]}, "box_mm"),
    ({"floors": [{**FLOOR, "scale": "50"}]}, "a number"), ({"floors": [{**FLOOR, "number": ""}]}, "own number"), ({"floors": [FLOOR], "not_yours": ["Rooves"]}, "no kind of work"), ({"floors": [{**FLOOR, "schedules": [{"file": "b.pdf"}]}]}, "no page"),
    ({"floors": [{**FLOOR, "ceilings": {"file": "a.pdf", "by": "somebody"}}]}, "may not hold 'by'"), ({"floors": [FLOOR], "set_up": {"pauses": [{"from": "", "to": "", "by": "somebody"}]}}, "a pause: it may not hold 'by'"),
    ({"floors": [FLOOR], "pauses": "none"}, "must be a list")])
def test_gate_1_refuses_what_it_cannot_use(got, why):
    with pytest.raises(Refused, match=why):
        gates.sheets(got, PAGES, work.NAMES)


ALL = (gates.YES, gates.SCALE, gates.WRONG, gates.OUT)


@pytest.mark.parametrize(("got", "says", "why"), [({"says": "ok"}, ALL, "one of"), ({"says": "outline wrong"}, ALL, "where the outline"), ({"says": "another scale"}, ALL, "a number"), ({"says": "yes", "where": "x"}, ALL, "may not hold"),
                                                   ({"says": "yes"}, ALL[1::2], "one of")])
def test_gate_2_refuses_what_it_cannot_use(got, says, why):
    with pytest.raises(Refused, match=why):
        gates.look(got, G, says)


@pytest.mark.parametrize(("got", "why"), [({}, "one choice"), ({"choice": "a", "places": {}}, "one choice"), ({"choice": "c"}, "no choice"), ({"places": {"p": "a"}}, "each of")])
def test_gate_3_refuses_what_it_cannot_use(got, why):
    with pytest.raises(Refused, match=why):
        gates.doubt(got, ["p", "q"], ["a", "b"])


# ---- the status file ------------------------------------------------------------------------------------------------------------------------------

def facts(home):
    return [json.loads(x) for x in (home / "status.jsonl").read_text().splitlines()]


def test_the_status_file_says_floor_step_state_and_the_gate_it_waits_at_and_is_only_added_to(tmp_path):
    job = Job(tmp_path, Fake({G: house()[G], F: house()[F]}, fails={F: "refused twice"}))
    job.go()
    first, got = (tmp_path / "status.jsonl").read_text(), facts(tmp_path)
    assert got[0].items() >= {"floor": "", "step": "run", "state": "started"}.items() and all(clock._time(x["time"]) for x in got)
    of = {n: [(x["step"], x["state"]) for x in got if x["floor"] == n] for n in (G, F)}
    assert of[G][:4] == [("reading", "started"), ("01 look", "started"), ("01 look", "done"), ("reading", "done")] and of[G][-1] == ("gate 2, scale and outline", "waiting")
    assert of[F][-1] == ("reading", "failed") and any(x.get("why") == "refused twice" for x in got)
    assert (tmp_path / got[-2]["at"] / "question.json").exists() and (got[-1]["step"], got[-1]["state"]) == ("run", "done")
    job.look()
    job.doubts()
    now = facts(tmp_path)
    assert (tmp_path / "status.jsonl").read_text().startswith(first) and now[-2].items() >= {"step": "draft", "state": "done", "at": "draft/draft.txt"}.items()
    last = now[max(n for n, x in enumerate(now) if (x["step"], x["state"]) == ("run", "started")):]
    assert not any(x["state"] == "waiting" for x in last) and {x["floor"] for x in last if x["step"] == "reading"} == {G, F}      # the last start alone tells how all stands


def test_a_floor_with_no_known_scale_is_not_told_as_read(tmp_path):
    job = Job(tmp_path, Fake({G: house()[G]}, scales={G: None}))
    job.go()
    assert [(x["state"], x.get("why")) for x in facts(tmp_path) if x["step"] == "reading"] == [("started", None), ("waiting", "as the test says")] * 2
    job.look(Ground={"says": "leave it out"})
    job.doubts()
    assert [(x["state"], x.get("why")) for x in facts(tmp_path) if x["step"] == "reading"][-1] == ("failed", "A person left this floor out at the second stop.")


def test_a_floor_left_out_is_told_so_while_another_still_waits(tmp_path):
    job = Job(tmp_path, Fake({G: house()[G], F: house()[F]}))
    ground = next(x for x in job.go().folders if "ground" in x.name)
    job.say(ground, says="leave it out")
    assert len(job.go().folders) == 1
    assert {x["floor"]: x["state"] for x in facts(tmp_path) if x["step"] == "reading"} == {G: "failed", F: "done"}


def test_with_no_answer_a_floor_nobody_looked_at_is_not_told_as_waiting(tmp_path):
    Job(tmp_path, Fake({G: house()[G], F: house()[F]}, scales={G: None})).go(no_answer=True)
    last = {x["floor"]: x["state"] for x in facts(tmp_path) if x["step"] == "reading"}
    assert last == {G: "failed", F: "failed"} and not any(x["state"] == "waiting" for x in facts(tmp_path)[-3:])


def test_a_status_file_that_cannot_be_written_changes_nothing_in_the_draft(tmp_path):
    out = []
    for name in ("well", "ill"):
        (home := tmp_path / name).mkdir()
        if name == "ill":
            (home / "status.jsonl").mkdir()
        job = Job(home, Fake(house()))
        job.look()
        _, done = job.doubts()
        *said, edition = done.path.read_text().splitlines()
        assert edition.startswith("Edition 1, ")              # it has the minute in it, and the two are not made in the same one each time
        out.append((done.draft, done.notes, said))
    assert out[0] == out[1]
    s = Status(tmp_path / "ill" / "status.jsonl")
    s.tell("run", "started")
    assert "could not be written" in s.fault


def test_a_run_that_stops_with_a_fault_says_so_and_a_line_cut_short_spoils_no_other(tmp_path):
    job = Job(tmp_path, Fake(house()), by="somebody")
    (tmp_path / "status.jsonl").write_text('{"time": "20')
    with pytest.raises(Refused):
        job.go()
    lines = (tmp_path / "status.jsonl").read_text().splitlines()
    assert [x["state"] for x in map(json.loads, lines[1:]) if x["step"] == "run"] == ["started", "failed"] and "may not hold" in json.loads(lines[-1])["why"]


# ---- the kinds of work, and which doubt --------------------------------------------------------------------------------------------------------

def test_every_need_of_a_house_is_in_one_kind_of_work_and_every_doubt_has_a_size():
    assert sorted(n for w in work.WORKS for n in w.needs) == sorted(n.name for n in needs.NEEDS)


@pytest.mark.parametrize("not_yours", [(), ("Inside walls",), ("Ceilings", "Floors")])
def test_the_extras_of_dry_lining_are_said_once_to_be_not_measured(tmp_path, not_yours):
    """W1.592: the draft measures plain walls. A firm that prices inside walls is told that the casings, beads, trims and free ends are not in it."""
    job = Job(tmp_path, Fake(house()), not_yours=not_yours)
    job.look()
    (said,) = [x for x in job.doubts()[1].draft.not_measured if x.name.startswith("Dry lining extras: casings round beams and columns, angles and corner beads")]
    assert said.storey is None and said.why == (work.RULED_OUT if "Inside walls" in not_yours else work.NOT_COVERED) and ("Inside walls" in not_yours or "NRM 2, 20" in said.where)
    asked = [k for k in qs.ASKED if KINDS[k].who != US]
    assert sorted(money.SIZE) == sorted(asked) and sum(map(len, money.SIZES.values())) == len(money.SIZE)


YES = qs.C("yes", "Yes", qs.SETTLES)


def ask_of(kind, item, quantity, room_m2, places=1, choices=(YES,)):
    """A made-up list with one line and one open doubt that can change it."""
    about = tuple(f"R{n}" for n in range(1, places + 1))
    spots = tuple(SimpleNamespace(place=f"{kind}|{r}", storey=G, text="", choices=choices, about=((r,), ()), moves=(1,)) for r in about)
    model = SimpleNamespace(storeys=(G,), rooms={r: SimpleNamespace(outline_area=room_m2) for r in about})
    return SimpleNamespace(both=[SimpleNamespace(model=model)], lines=[SimpleNamespace(item=item, quantity=quantity, what="x")], open=[q := SimpleNamespace(id=kind, text=kind, spots=spots)], questions=[q])


def test_a_doubt_is_put_in_words_a_person_can_act_on():
    flat, wall = (ask_of(kind, li.FLOOR, 9, 9) for kind in ("ceiling", "reader"))
    wall.open[0].spots[0].text = "R2 is 16.50 m2 between its walls and 18.20 m2 printed: a wall that is none, or in the wrong place?"
    said = {x.question: x for x in money.doubts([flat, wall], work.kept(()))}
    assert "This is a floor plan" in said["ceiling"].text and "look at the section" in said["ceiling"].text
    assert said["reader"].says == ("R2 is 16.50 m2 between its walls and 18.20 m2 printed: we may have drawn a wall that is not there, or put one in the wrong place.",)


def test_the_biggest_money_is_asked_first_and_a_small_doubt_never():
    items = work.kept(())
    works = [ask_of("open_plan", li.FLOOR, 90, 90), ask_of("joined", li.FLOOR, 10, 10), ask_of("side", li.FLOOR, 1, 1.5), ask_of("outside_wall_lost", li.CEILING, 1, 9), ask_of("ceiling", li.CEILING, 99, 40),
             ask_of("status", li.FLOOR, 1, 9), ask_of("at_hole", li.PERIMETER, 50, 50)]
    found = money.doubts(works, items)
    assert [(x.question, x.size) for x in found] == [("status", "big"), ("outside_wall_lost", "big"), ("ceiling", "medium"), ("joined", "medium"), ("open_plan", "small"), ("side", "small")]     # skirting alone: not here
    assert money.to_ask(found, 0).question == "status" and money.to_ask(found, money.MOST) is None
    assert money.to_ask(found[4:], 0) is None                 # never to fill up the ten


def test_ten_doubts_a_job_are_put_to_a_person_and_the_rest_are_marks_and_said(tmp_path):
    many = {n: (a, tagged(10 * k, 0.6, 1.8, 3.0, 4.2, 5.4, doubt="two tags at one door")) for k, (n, a) in enumerate({G: h.upper(), F: h.upper(), S: h.upper()}.items(), 1)}
    job = Job(tmp_path, Fake(many))
    job.look()
    asked, done = job.doubts()
    assert len(asked) == 10 and asked[0]["question"] == "ceiling" and {q["size"] for q in asked} == {"medium"}
    assert any("not put to a person (10 a job is the most)" in x for x in done.notes)
    assert sum("door" in w for x in done.draft.lines if x.line.item == li.INSIDE_DOOR for w in x.words) >= 3
    assert (job.go().path.parent.parent / "earlier").exists() and not list((tmp_path / "gate3").glob("11"))


# ---- ten questions that each change something, and each once (W1.471) -----------------------------------------------------------------------------

def listed(*floors):
    return listing.works([Storey(n, Reading(n, a, d, 50, f"P-{k}")) for k, (n, (a, d)) in enumerate(floors, 1)], {})


def wrong_size(**more):
    """The Landing, 30.00 m2, is printed 25.00: the validator's own words and the floor check's, of one room and one size. `more`: other questions, by id."""
    a = h.upper()
    a["questions"] = [{"id": "Q1", "cause": "outline 30.00 m2, the sheet gives 25 m2 (printed: beside its name)", "elements": ["RG1"]},
                      {"id": "Q2", "cause": "R1 is 30.00 m2 between its walls and 25.00 m2 printed: an inside wall missed?", "elements": ["R1", "S", "P", "N", "W"]},
                      *({"id": k, **x} for k, x in more.items())]
    return a


def test_a_question_that_moves_no_number_is_none_of_the_ten_and_stands_in_the_draft(tmp_path):
    job = Job(tmp_path, Fake(house()), kind="mix")
    job.look()
    asked, done = job.doubts()
    assert not {"finish", "type"} & {q["question"] for q in asked} and len(asked) >= 3
    said = [x for x in done.notes if x.startswith("To confirm: ")]
    assert [next(w for w in ("finish", "type of wall") if w in x) for x in said] == ["finish", "type of wall"]          # each once, over three floors
    kinds = {c.short for c in done.draft.causes}
    assert {"all new work or not", "which finishes", "which wall type"} <= kinds                                                                # and still a question there


def test_with_nobody_to_say_what_the_job_is_the_draft_says_that_some_of_it_may_stay(tmp_path):
    job = Job(tmp_path, Fake(house()))                        # said, it is the answer to "Is all of this new work?": tests/test_run_job.py
    job.look()
    assert money.MAY_STAY not in job.go(no_answer=True).notes
    (tmp_path / "job" / "all" / "answer.json").unlink()
    got = job.go(no_answer=True)
    assert money.MAY_STAY in got.notes and not any("new work" in n for n in got.notes if n != money.MAY_STAY)
    assert not any("new work" in y for x in got.draft.lines for y in x.words)


def test_every_question_asked_makes_some_number_a_guess():
    got = listed((G, (h.ground(), tagged(1, 1.5, doubt="two tags at one door"))), (F, (wrong_size(), tagged(11, 1.5))))
    items = work.kept(())
    assert money.doubts(got, items)[0].question == money.ALWAYS                # the one exception: no line of ours reads "existing" off a sheet
    for x in money.doubts(got, items)[1:]:
        assert any(w.lines[n - 1].item in items for w, s in x.on for n in s.moves), x.question


def test_an_answer_the_code_can_use_comes_before_one_only_written_down():
    used, only = ask_of("ceiling", li.CEILING, 1, 9), ask_of("wall_wait", li.CEILING, 99, 90, choices=(qs.C("yes", "Yes"), qs.C("no", "No")))
    assert [x.question for x in money.doubts([only, used], work.kept(()))] == ["ceiling", "wall_wait"]


def test_one_size_in_two_wordings_is_one_question_and_one_answer_settles_both():
    got = listed((F, (wrong_size(), tagged(1, 1.5))))
    items = work.kept(())
    x, = (x for x in money.doubts(got, items) if x.question == "reader")
    assert x.says == ("Landing is 30.00 m2 between its walls and 25.00 m2 printed: an inside wall missed?",)
    both = {s.place for q in got[0].open if q.id == "reader" for s in q.spots}
    for key in ("yes", "no", "unknown"):
        more, = money.follow(got, said := {x.places[0]: key})
        assert more == {next(iter(both - set(x.places))): key}
        after = listing.works([Storey(F, Reading(F, wrong_size(), tagged(1, 1.5), 50, "P-1"))], said | more)
        floor = next(y for y in after[0].lines if y.item == li.FLOOR and y.what == "Landing")
        told = {d.answer for d in floor.doubts if d.asks == "reader"}
        assert len(told) == 1 and not [z for z in money.doubts(after, items) if z.question == "reader"]                                         # never a yes and a no


def counted():
    a = h.upper()
    a["rooms"]["R2"] |= {"is": "stair", "ceiling": "none", "names": ["Study"]}
    return a


def test_the_run_puts_one_answer_on_both_wordings(tmp_path):
    job = Job(tmp_path, Fake({F: (wrong_size(), tagged(1, 1.5))}))
    job.look()
    asked = []
    while isinstance(got := job.go(), Stop):
        q = json.loads((got.folders[0] / "question.json").read_text())
        asked.append(q)
        job.say(got.folders[0], choice="yes" if q["question"] == "reader" else "unknown")
    assert [q["question"] for q in asked].count("reader") == 1
    floor, = get(got.draft, F, li.FLOOR, "Landing")
    assert len([n for n in got.notes if n.startswith("Your answer on ") and "the sheet gives 25 m2" in n and "asked once" in n]) == 1
    assert all(d.settled for d in floor.doubts if d.asks == "reader") and floor.how.count("you said: yes, it looks right") >= 1


def test_the_two_sizes_are_read_out_of_the_very_words_of_the_code_that_writes_them():
    """No copy of the words: the f-strings of `space_doubts.py` and `rooms.py`, taken out of their source, and what `floor_check._by_print` says."""
    from bim.bimmodel import floor_check
    from bim.joblist.doubts import sizes
    source = "\n".join((Path("bim/reader/floor") / x).read_text().replace("from __future__ import annotations", "") for x in ("space_doubts.py", "rooms.py"))
    space, how = SimpleNamespace(area=30.0), "printed: beside its name"
    names = {"r": space, "own": (25.0, how), "x": SimpleNamespace(region=space, area=SimpleNamespace(number=25.0), area_from=how)}
    said = [eval(compile(ast.Expression(n), "build", "eval"), names) for n in ast.walk(ast.parse(source)) if isinstance(n, ast.JoinedStr)
            and any(x in ast.unparse(n) for x in ("m2, the sheet gives", "{own[0]:g} m2 ("))]
    assert len(said) == 2 and [sizes(x) for x in said] == [((30.0, 25.0),)] * 2
    room = SimpleNamespace(id="R1", names=["Landing"], outline_area=30.0, printed_area=SimpleNamespace(number=25.0), loops=[], label_at=[(0, 0)])
    one, = floor_check._by_print([room])
    assert [sizes(x) for x in vars(one).values() if isinstance(x, str) and "printed:" in x] == [((30.0, 25.0),)]


def test_a_question_over_more_rooms_follows_theirs_and_two_rooms_with_the_same_sizes_stay_two():
    wide = {"cause": "the sheet gives more area than the space has: which is right? RG1 40 m2 (printed: beside its name), the space is 30.00 m2; RG2 20 m2 (printed: beside its name), the space is 17.40 m2", "elements": ["RG1", "RG2"]}
    a = h.upper()
    a["questions"] = [{"id": "Q1", **wide}, {"id": "Q2", "cause": "R1 is 30.00 m2 between its walls and 40.00 m2 printed: a wall that is none, or in the wrong place?", "elements": ["R1", "S"]},
                      {"id": "Q3", "cause": "R2 is 17.40 m2 between its walls and 20.00 m2 printed: a wall that is none, or in the wrong place?", "elements": ["R2", "S"]}]
    got = listed((F, (a, tagged(1, 1.5))))
    asked = [x for x in money.doubts(got, work.kept(())) if x.question == "reader"]
    assert len(asked) == 2
    one, two = (x.places[0] for x in asked)
    assert money.follow(got, {one: "yes"}) == [{}]            # one of its rooms is open still
    assert [list(money.follow(got, {one: "yes", two: x})[0].values()) for x in ("yes", "no", "unknown")] == [["yes"], ["no"], ["unknown"]]
    a["questions"] = a["questions"][:1]                       # nobody else asks it: it is asked itself
    assert len([x for x in money.doubts(listed((F, (a, tagged(1, 1.5)))), work.kept(())) if x.question == "reader"]) == 1


def test_a_room_that_is_as_large_as_another_is_no_other_wording_of_it():
    a, b = wrong_size(), wrong_size()
    del a["questions"][1], b["questions"][0]
    got = listed((F, (a, tagged(1, 1.5))), (S, (b, tagged(11, 1.5))))                                                                           # the same two sizes, a floor apart
    assert len([x for x in money.doubts(got, work.kept(())) if x.question == "reader"]) == 2 and money.follow(got, {}) == [{}]


def test_the_flat_ceiling_is_asked_once_for_the_job_and_a_stair_on_each_floor():
    def stair(a, i):
        a["rooms"][i]["names"] = ["Stair Hall"]
        a["names_read"].append({"name": "Stair", "at": h.at(1.0, 1.0)})
        return a
    got = listed((G, (stair(h.upper(), "R1"), tagged(1, 1.5))), (F, (stair(h.upper(), "R1"), tagged(11, 1.5))), (S, (h.upper(), tagged(21, 1.5))))
    asked = money.doubts(got, work.kept(()))
    ceiling, = (x for x in asked if x.question == "ceiling")
    assert ceiling.storeys == (G, F, S) and len(ceiling.places) == len(set(ceiling.places)) >= 5
    stairs = [x for x in asked if x.question.startswith("stair")]
    assert [len(x.storeys) for x in stairs] == [1] * len(stairs) and {x.storeys[0] for x in stairs} >= {G, F}
    one = next(x for x in stairs if x.storeys == (G,))
    after = listing.works([Storey(n, Reading(n, stair(h.upper(), "R1"), tagged(k, 1.5), 50, f"P-{k}")) for k, n in ((1, G), (11, F))] + [Storey(S, Reading(S, h.upper(), tagged(21, 1.5), 50, "P-21"))], dict.fromkeys(one.places, "none"))
    assert {x.storeys[0] for x in money.doubts(after, work.kept(())) if x.question == one.question} == {x.storeys[0] for x in stairs if x.question == one.question} - {G}


def test_one_answer_may_say_flat_below_and_sloping_in_the_loft(tmp_path):
    job = Job(tmp_path, Fake(house()))
    job.look()
    while isinstance(got := job.go(), Stop):
        q = json.loads((got.folders[0] / "question.json").read_text())
        if q["question"] == "ceiling":
            assert "an answer for each numbered place" in q["text"] and list(q["stands_on"]) == [G, F, S]
            job.say(got.folders[0], places={p: "slopes" if S in p else "flat" for p in q["places"]})
        else:
            job.say(got.folders[0], choice="unknown")
    told = {st: {(d.answer, d.settled) for x in get(got.draft, st, li.CEILING) if x.what != li.TOTAL for d in x.doubts if d.kind in ("ceiling", "slope_said")} for st in (G, F, S)}
    assert told == {G: {("Yes, flat", True)}, F: {("Yes, flat", True)}, S: {("No, it slopes or steps all over", True)}}
    assert {x.state for x in got.draft.lines if (x.line.storey, x.line.item) == (S, li.CEILING)} == {"In doubt"} and not any(x.name.startswith("Ceiling: ") for x in got.draft.not_measured)             # W1.522


class Anew(Fake):
    """A floor may be read again. `unread`: the marks of the readings that do not end."""
    unread = ()

    def key(self, f):
        return super().key(f) + ("-again" if f.again else "")

    def read(self, f, at, tell):
        return Read(50, "", "no answer") if at.name in self.unread else super().read(f, at, tell)


def read_again(home):
    """As `--read-again` does: the reading that stop 2 showed last."""
    again, stands = (home / "floors" / f"ground-floor {x}.txt" for x in ("read again", "stands"))
    again.write_text(f"{again.read_text() if again.exists() else ''}\n{stands.read_text()}")
    assert all(x.is_dir() for x in (home / "floors" / "ground-floor").iterdir())           # all that stands there is a reading


@pytest.mark.parametrize("ends", [True, False])
def test_what_came_of_a_second_reading_is_not_said_of_one_at_another_scale(tmp_path, ends):
    """W1.519, from the architect's reading: the first of two readings stood at 1:50, by a word or as the second did not end; then the scale was put right."""
    steps = Anew({G: house()[G]})
    steps.unread = () if ends else ("None-False-again",)
    job = Job(tmp_path, steps)
    job.look()
    read_again(tmp_path)
    if ends:
        job.look(Ground={"says": "the first reading"})
    first = tmp_path / "gate2" / "ground-floor-None-False"
    job.say(first, says="another scale", scale=100)
    job.look()
    _, got = job.doubts()
    note, = (x for x in got.notes if x.startswith(f"{G} ("))
    assert "1:100" in note and "read twice" not in note and "did not end" not in note
    read_again(tmp_path)
    (folder,) = job.go().folders
    assert folder.name == "ground-floor-100-False-again" and (G, 100) in steps.log[-1:] and len(steps.log) == 3 + ends
    job.say(folder, says="yes")
    note, = (x for x in job.doubts()[1].notes if x.startswith(f"{G} ("))
    assert "the draft stands on the second reading" in note and "did not end" not in note


def test_an_answer_for_all_floors_stands_on_the_others_when_one_is_read_again(tmp_path):
    """W1.519, from the review: one answer is given for three floors, and only the floor read again is asked anew."""
    job = Job(tmp_path, Anew(house()))
    job.look()
    while isinstance(got := job.go(), Stop):
        q = json.loads((got.folders[0] / "question.json").read_text())
        job.say(got.folders[0], choice="flat" if q["question"] == "ceiling" else "unknown")
    was = {st: get(got.draft, st, li.CEILING) for st in (G, F, S)}
    read_again(tmp_path)
    job.look()
    asked, got = job.doubts()
    (ceiling,) = [q for q in asked if q["question"] == "ceiling"]
    assert list(ceiling["stands_on"]) == [G] and {s for q in asked for s in q["stands_on"]} == {G}
    assert all(get(got.draft, st, li.CEILING) == was[st] for st in (F, S)) and get(got.draft, G, li.CEILING) != was[G]
    notes = [x for x in got.notes if x.startswith("An answer at the third stop was not used")]
    assert len(notes) == 3 and all("its floor was read again" in x and f"{G}. Where" in x and F not in x and S not in x for x in notes), notes


def test_a_space_that_the_rule_counts_is_asked_once_and_in_no_other_words():
    """W1.462: read as a stair, with a room's name printed in it."""
    got = listed((F, (counted(), tagged(1, 1.5))))
    asked = [x for x in money.doubts(got, work.kept(())) if "Study" in "".join(x.says) or x.question in ("walked", "stair_in", "no_stair")]
    assert [(x.question, len(x.places), x.size) for x in asked] == [("walked", 1, "medium")]
    after = listing.works([Storey(F, Reading(F, counted(), tagged(1, 1.5), 50, "P-1"))], {asked[0].places[0]: "yes"})
    assert not [x for x in money.doubts(after, work.kept(())) if x.question == "walked"]


def test_what_an_answer_may_take_off_is_never_one_fact_of_the_job():
    assert [k for k, x in KINDS.items() if x.one_fact] == ["ceiling", "no_ring"] and not any(qs.touches(k) for k, x in KINDS.items() if x.one_fact)


def test_no_word_and_no_colour_of_the_draft_says_that_two_readings_agree(tmp_path):
    """The list is given one reading twice. Only the first sheet speaks of a second reading, to say that there is none; a colour says no more than the word in its cell."""
    openpyxl = pytest.importorskip("openpyxl")
    from bim.draft import workbook
    job = Job(tmp_path, Fake(house()))
    job.look()
    _, done = job.doubts()
    book = openpyxl.load_workbook(workbook.write(done.draft, "Drawn", tmp_path / "x.xlsx", done.notes))
    cells = [c for ws in book for row in ws.iter_rows() for c in row]
    said = [str(t) for c in cells for t in (c.value, c.comment and c.comment.text) if t]
    assert [t for t in said if re.search(r"agree|two readings|second reading|both readings|read twice", t, re.IGNORECASE)] == [ONCE]
    assert {x.state for x in done.draft.lines} <= set(workbook.STATE)
    trust = next(c.column for c in book["Draft take-off"][3] if c.value == "How far to trust it")
    assert {(c.value, c.fill.fgColor.rgb[-6:]) for c in cells if c.value in workbook.STATE and c.column == trust and c.parent.title == "Draft take-off"} == {(x.state, workbook.STATE[x.state]) for x in done.draft.lines}


# ---- floors that are not measured ------------------------------------------------------------------------------------------------------------

def test_an_outline_said_to_be_wrong_gives_no_quantity_and_the_draft_names_the_floor_the_reason_and_the_place(tmp_path):
    job = Job(tmp_path, Fake(house()))
    job.look(First={"says": "outline wrong", "where": "the wall by the stairs"})
    asked, done = job.doubts()
    assert {x.line.storey for x in done.draft.lines} == {G, S, li.HOUSE} and not any(F in q["stands_on"] for q in asked)
    (gone,) = [x for x in done.draft.not_measured if x.storey == F]
    assert (gone.name, "outline is wrong" in gone.why, "the wall by the stairs" in gone.where) == (listing.NO_FLOOR, True, True)
    total, = get(done.draft, li.HOUSE, li.FLOOR)
    assert total.quantity == pytest.approx(sum(x.quantity for s in (G, S) for x in get(done.draft, s, li.FLOOR, li.TOTAL))) and "without First floor, not measured" in total.how
    assert any(x.startswith("NOT MEASURED: First floor. So no total is of the whole house.") for x in done.notes)
    assert job.steps.checked == [[G], [S]]                    # apart: the second floor does not stand on the ground floor
    ceilings = get(done.draft, G, li.CEILING)
    assert ceilings and all(any(d.kind == "open_above" and not d.settled for d in x.doubts) for x in ceilings)
    assert not any(d.kind == "open_above" for x in get(done.draft, S, li.CEILING) for d in x.doubts)


def test_a_stair_under_a_floor_nobody_measured_leaves_the_ceiling_below_it_in_doubt():
    up = h.upper()
    up["rooms"]["R1"] |= {"is": "stair", "names": ["Stairs"], "ceiling": "none"}
    of = [Storey(n, Reading(n, a, h.doors(), 50, "P")) for n, a in ((G, h.ground()), (F, up))]
    text = listing.STAIR_ABOVE.format(F, "not measured")

    def doubted(storeys):
        d = listing.draft(storeys, listing.works(storeys, {}))
        return [x for x in get(d, G, li.CEILING, li.TOTAL) if text in x.questions]
    assert doubted([*of, Storey(S, None, "left out", "P-3")]) and not doubted(of)


def test_a_floor_left_alone_by_a_gap_still_asks_where_the_stair_is():
    a = h.upper()
    a["rooms"]["R2"] = {**a["rooms"]["R2"], "names": ["Store"]}
    none = h.copy(a)
    none["rooms"]["R1"] |= {"names": ["Bedroom"], "is": "room"}
    own = h.copy(a)
    own["rooms"]["R1"] |= {"names": ["Stairs"], "is": "stair", "ceiling": "none"}

    def doubted(answers, *more):
        of = [Storey(G, Reading(G, answers, h.doors(), 50, "P")), *more]
        lines = [x.line for x in listing.draft(of, listing.works(of, {})).lines if x.line.item == li.FLOOR]
        return {(d.kind, x.what) for x in lines for d in x.doubts if d.kind in ("stair_in", "no_stair")}
    gone = Storey(F, None, "left out", "P-2")
    assert doubted(a, gone) == {("stair_in", "Landing"), ("stair_in", li.TOTAL)} and doubted(none, gone) == {("no_stair", li.TOTAL)}
    assert doubted(own, gone) == doubted(a) == doubted(none) == set()                        # a stair of its own, and a house of one floor


def test_a_line_measured_at_a_persons_scale_is_no_better_than_said_and_so_are_its_totals():
    of = [Storey(n, Reading(n, h.upper(), tagged(k, 1.5), 50, "P"), note=note) for k, n, note in ((1, G, ""), (11, F, "scale 1:50 typed by you at the second stop"))]
    works = listing.works(of, {})
    d = listing.draft(of, works)
    known = {(x.storey, x.item, x.what): x.known.value for x in (y.line for y in d.lines)}
    assert known[G, li.FLOOR, "Landing"] == known[G, li.FLOOR, li.TOTAL] == known[F, li.INSIDE_DOOR, "single leaf 826 x 2040 mm"] == "calculated"
    assert {known[k] for k in ((F, li.FLOOR, "Landing"), (F, li.FLOOR, li.TOTAL), (li.HOUSE, li.FLOOR, li.TOTAL), (F, li.INSIDE_WALL, "60 to 120 mm thick"))} == {"said by the estimator"}


@pytest.mark.parametrize("floors", [(G,), (G, F)])
def test_stairs_that_were_not_read_put_every_floor_and_ceiling_of_that_floor_in_doubt_and_change_no_number(floors):
    of = [Storey(n, Reading(n, h.upper(), tagged(1 + 10 * k, 1.5), 50, "P")) for k, n in enumerate(floors)]
    unread = [*of[:-1], replace(of[-1], no_stairs="step 21 stairs: made up.", where="P-9")]
    was, now = (listing.draft(x, listing.works(x, {})) for x in (of, unread))
    assert [(x.line.storey, x.line.item, x.line.what, x.line.quantity) for x in was.lines] == [(x.line.storey, x.line.item, x.line.what, x.line.quantity) for x in now.lines]
    new = [x for x in now.lines if listing.UNREAD in x.line.how]
    assert {(x.line.storey, x.line.item, x.line.what) for x in new} == {(floors[-1], i, what) for i in (li.FLOOR, li.CEILING) for what in ("Landing", "Bathroom", li.TOTAL)}
    assert {x.state for x in new} == {"In doubt"} and all(x.line.how.count(listing.UNREAD) == 1 for x in new)
    rooms = [x for x in was.lines if x.line.storey == floors[-1] and x.line.item == li.FLOOR and x.line.what != li.TOTAL]
    assert "No doubt found" in {x.state for x in rooms}       # with the stairs read: today's silent line, on the floor that holds the stair
    under = [x for x in now.lines if x.line.what != li.TOTAL and any(d.kind == "open_above" for d in x.line.doubts)]                       # W1.574: a stair nobody read may open their ceiling
    assert len(under) > len([x for x in was.lines if x.line.what != li.TOTAL and any(d.kind == "open_above" for d in x.line.doubts)]) or len(floors) == 1
    assert {(x.line.storey, x.line.what) for x in under} == ({(G, "Landing"), (G, "Bathroom")} if len(floors) > 1 else set()) and all(x.line.item == li.CEILING and x.state == "In doubt" for x in under)
    other = [(a, b) for a, b in zip(was.lines, now.lines, strict=True) if b not in new and b.line.storey != li.HOUSE and not (under and (b.line.storey, b.line.item) == (G, li.CEILING))]
    assert other and all((a.state, a.line.how) == (b.state, b.line.how) for a, b in other)                    # no wall, no door, no skirting, and of another floor the ceilings below alone
    assert [(x.storey, x.why, x.where) for x in now.not_measured if x.name == listing.NO_STAIRS] == [(floors[-1], "step 21 stairs: made up.", "P-9")]
    if len(floors) > 1:
        assert all(not x.line.clear for x in now.lines if x.line.storey == li.HOUSE and x.line.item in (li.FLOOR, li.CEILING))


def unread(answers, said=None, floor_said=()):
    """The states on the floor lines and the ceiling lines of a floor over another, its stairs not read, by room. And the draft."""
    of = [Storey(G, Reading(G, h.ground(), tagged(1, 1.5), 50, "P-1")), Storey(F, Reading(F, answers, tagged(11, 1.5), 50, "P-2", floor_said=floor_said), no_stairs="made up")]
    given = {s.place: said[q.id] for w in listing.works(of, {}) for q in w.questions if q.id in (said or {}) for s in q.spots if s.storey == F}
    d = listing.draft(of, listing.works(of, given))
    marked = {(x.line.item, x.line.what) for x in d.lines if x.line.storey == F and listing.UNREAD in x.line.how}
    return marked, d


def test_one_doubt_says_it_of_all_rooms_and_the_sheet_of_questions_says_it_once():
    marked, d = unread(h.upper())
    assert len(marked) == 6
    of = {x for y in d.lines for x in (*y.line.doubts, *y.line.own) if x.found == listing.UNREAD}
    assert len(of) == 1 and len([c for c in d.causes if "stairs could not be read" in c.text.lower()]) == 1


def test_a_room_that_a_person_said_holds_no_stair_keeps_it():
    """A little too careful, and never silent (P1352)."""
    a = h.upper()
    a["unsure_texts"].append({"text": "STAIR", "box": [*h.at(2.9, 2.1), *h.at(3.1, 1.9)]})
    assert unread(a, {"stair_in": "none"})[0] == unread(a)[0] and len(unread(a)[0]) == 6


def test_an_answer_that_is_not_used_any_more_takes_it_off_no_room():
    of = [Storey(n, Reading(n, a, tagged(k, 1.5), 50, "P"), no_stairs=why) for n, a, k, why in ((G, h.ground(), 1, ""), (F, h.upper(), 11, "made up"))]
    done = listing.works(of, {})
    done[0].both[0].doubts.append(told(Doubt("no_effect", F, "Is it in one of the rooms?", of="no_stair"), "yes, one of them holds it", True, answers.NEEDLESS))
    marked = {(x.line.item, x.line.what) for x in listing.draft(of, done).lines if x.line.storey == F and listing.UNREAD in x.line.how}
    assert marked == {(i, what) for i in (li.FLOOR, li.CEILING) for what in ("Landing", "Bathroom", li.TOTAL)}


def test_a_room_with_the_m2_of_its_stair_said_keeps_it_on_its_ceiling():
    """The person spoke of the floor alone."""
    a = h.upper()
    a["unsure_texts"].append({"text": "STAIR", "box": [*h.at(2.9, 2.1), *h.at(3.1, 1.9)]})
    of = [Storey(G, Reading(G, h.ground(), tagged(1, 1.5), 50, "P-1")), Storey(F, Reading(F, a, tagged(11, 1.5), 50, "P-2"), no_stairs="made up")]
    place, = (s.place for w in listing.works(of, {}) for q in w.questions if q.id == "stair_in" for s in q.spots if s.storey == F)
    lines = listing.draft(of, listing.works(of, {place: "some"}, {place: 4.2})).lines
    says = {x.line.item: listing.UNREAD in x.line.how for x in lines if (x.line.storey, x.line.what) == (F, "Landing")}
    assert (says[li.FLOOR], says[li.CEILING]) == (False, True)


def unread_with_m2(*printed, m2=1.5):
    """The same floor, with these words printed in its bathroom or its landing, and each question on them answered with m2. The state and the words on those two floor lines."""
    a = h.upper()
    for word, (x, y) in printed:
        a["unsure_texts"].append({"text": word, "box": [*h.at(x - 0.1, y + 0.1), *h.at(x + 0.1, y - 0.1)]})
    of = [Storey(G, Reading(G, h.ground(), tagged(1, 1.5), 50, "P-1")), Storey(F, Reading(F, a, tagged(11, 1.5), 50, "P-2"), no_stairs="made up")]
    spots = [(q.id, s) for w in listing.works(of, {}) for q in w.questions for s in q.spots if s.storey == F and s.most_m2 and q.id in {f"{t.lower()}_in" for t, _ in printed}]
    said = {s.place: next(c.key for c in s.choices if c.key in ("some", "stops")) for _, s in spots}
    assert {i for i, _ in spots} == {f"{t.lower()}_in" for t, _ in printed}
    d = listing.draft(of, listing.works(of, said, dict.fromkeys(said, m2)))
    return {x.line.what: (x.state, listing.UNREAD in x.line.how, x.line.quantity) for x in d.lines if x.line.storey == F and x.line.item == li.FLOOR}


BATH, LANDING = (6.5, 3.0), (3.0, 2.0)


@pytest.mark.parametrize("word", ["LIFT", "VOID"])
def test_the_m2_of_a_lift_or_a_void_say_nothing_of_a_stair_and_the_room_keeps_it(word):
    """W1.508 takes m2 for these too. In the bathroom no other question stands on the line, so without the mark it would be too big and say nothing."""
    assert unread_with_m2((word, BATH))["Bathroom"] == ("In doubt", True, pytest.approx(17.4 - 1.5))


def test_the_m2_of_a_stair_take_it_off_and_beside_a_lift_answered_too_only_where_they_are_the_ones_used():
    assert unread_with_m2(("STAIR", BATH))["Bathroom"] == ("By your answer", False, pytest.approx(17.4 - 1.5))
    stair, lift = ("STAIR", BATH), ("LIFT", (6.0, 1.0))       # one number a room, the first: the other is written down, and its doubt stays
    assert unread_with_m2(stair, lift)["Bathroom"] == ("In doubt", False, pytest.approx(17.4 - 1.5))
    assert unread_with_m2(lift, stair)["Bathroom"] == ("In doubt", True, pytest.approx(17.4 - 1.5))
    assert unread_with_m2(("STAIR", LANDING), ("LIFT", BATH))["Bathroom"][:2] == ("In doubt", True)


@pytest.mark.parametrize("kind", sorted(k for k, (_, choices) in qs.ASKED.items() if any(c.takes_m2 for c in choices)))
def test_of_all_kinds_that_take_m2_only_those_of_a_stair_take_it_off_and_only_off_that_rooms_floor(kind):
    from tests import test_no_floor_there as nofloor          # it may import from here itself
    make, room, _, key = nofloor.CASES[kind]
    of = [Storey(x.storey, x, no_stairs="made up" if x.storey == F else "") for x in nofloor.house(make()[0], **make()[1])]
    join = {s.place: "yes" for w in listing.works(of, {}) for q in w.open if q.id == "joined" and kind == "stair_beside" for s in q.spots}
    place, = (s.place for w in listing.works(of, {}) for q in w.questions if q.id == kind for s in q.spots if s.storey == F)

    def marked(said, m2):
        return {(x.line.item, x.line.what) for x in listing.draft(of, listing.works(of, said, m2)).lines if x.line.storey == F and listing.UNREAD in x.line.how}
    was, now = marked(join, {}), marked({**join, place: key}, {place: 1.5})
    assert {(li.CEILING, room), (li.FLOOR, li.TOTAL)} <= was and ((li.FLOOR, room) in was) == (kind != "all_hole")          # a floor all hole has no line before the answer
    assert ((li.FLOOR, room) in now) == (kind not in SAYS_THE_STAIR)
    assert was - now == ({(li.FLOOR, room)} if kind in SAYS_THE_STAIR else set())


def test_a_space_that_a_person_gave_as_floor_at_gate_2_does_not_get_it():
    a = h.upper()
    a["rooms"]["R1"] |= {"is": "stair", "names": ["Riser"], "ceiling": "none"}
    low, high = Reading(G, h.ground(), tagged(1, 1.5), 50, "P-1"), Reading(F, a, tagged(11, 1.5), 50, "P-2")
    space = nc.asked(hold([low, high]))[0]["space"]
    for m2, has in ((None, False), (10.0, False)):
        marked, d = unread(a, floor_said=(FloorAnswer(space, m2, True, "2026-03-02T09:02:00+00:00"),))
        assert {x.line.item for x in d.lines if x.line.storey == F and x.line.what == "Riser"} >= {li.FLOOR, li.CEILING}              # its lines are there
        assert {(i, "Riser") in marked for i in (li.FLOOR, li.CEILING)} == {has} and (li.FLOOR, "Bathroom") in marked


def test_a_floor_that_cannot_be_read_and_one_left_out_are_in_the_draft_by_name(tmp_path):
    job = Job(tmp_path, Fake(house(), fails={F: "step 02 trace_walls: refused twice"}))
    job.look(Second={"says": "leave it out"})
    _, done = job.doubts()
    assert {x.storey: x.why for x in done.draft.not_measured if x.storey} | {G: ""} == {G: "", F: "It could not be read: step 02 trace_walls: refused twice", S: "A person left this floor out at the second stop."}


def test_with_no_floor_measured_the_draft_has_no_number_and_says_all(tmp_path):
    job = Job(tmp_path, Fake({G: house()[G]}))
    done = job.go(no_answer=True)
    assert isinstance(done, Done) and done.draft.lines == () and "Nobody answered" in done.draft.not_measured[-1].why
    assert {x.name for x in done.draft.not_measured} >= {listing.NO_FLOOR, "Skirting length"}


def test_no_answer_at_gate_3_leaves_the_doubts_on_their_lines(tmp_path):
    job = Job(tmp_path, Fake(house()))
    assert job.go().gate == 2
    job.look()
    done = job.go(no_answer=True)
    assert any("the run was told not to wait" in x for x in done.notes) and any(x.state == "In doubt" for x in done.draft.lines) and not (tmp_path / "gate3").exists()


@pytest.mark.parametrize(("not_yours", "says"), [((), True), (("Inside doors",), False)])
def test_the_first_sheet_says_once_how_many_doors_have_no_printed_size_read(tmp_path, not_yours, says):
    """W1.532: in place of a question at each. A door with a further reason is not among them."""
    def bare(n, y, *more):
        return h.door(n, "P", (h.P + 0.05, y), hole_w=[0.9, "scaled"], hole_h=[None, "missing"], leaf_w=None, leaf_h=None, mark=None, doubts=[*more, "no size is printed for it"])
    made = house(**{G: (h.ground(), h.doors(bare(1, 1.5), bare(2, 4.0, "no swing is drawn and no tag stands by it"))), F: (h.upper(), h.doors(bare(11, 1.5)))})
    job = Job(tmp_path, Fake(made), not_yours)
    job.go()
    job.look()
    done = job.go(no_answer=True)
    assert [x for x in done.notes if "no printed size was read" in x] == (["2 inside doors: no printed size was read, their widths are as drawn."] if says else [])
    got = {(x.line.storey, x.line.what): (x.line.quantity, x.state) for x in done.draft.lines if x.line.item == li.INSIDE_DOOR and "900 mm" in x.line.what}
    size = "opening 900 mm wide, height not read, "
    assert got == ({(G, size + "as drawn: no printed size read"): (2, "In doubt"), (F, size + "width as drawn, no printed size read"): (1, "No doubt found")} if says else {})
    assert [len(x.refs) > 0 for x in done.draft.causes if x.text.startswith("Is this door right?")] == [True]          # the one with a further reason: also where the doors are not ours, as skirting stops at it


# ---- kinds of work ---------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("not_yours", [(), ("Ceilings", "Roof"), ("Floors", "Ceilings", "Inside walls", "Inside doors")])
def test_no_kind_of_work_is_missing_with_no_reason(tmp_path, not_yours):
    job = Job(tmp_path, Fake(house()), not_yours)
    job.look()
    asked, done = job.doubts()
    d, why = done.draft, {x.name: x.why for x in done.draft.not_measured}
    for w in work.WORKS:
        there = any(x.line.item in w.items for x in d.lines)
        assert there == (bool(w.items) and w.name not in (*not_yours, "Wall finishes"))               # those need a height, and nobody gave one here
        reason = work.RULED_OUT if w.name in not_yours else work.NOT_COVERED if not w.items else None
        assert reason is None or [why[n] for n in w.needs] == [reason] * len(w.needs)
    assert {x.line.item for x in d.lines} <= {i for w in work.WORKS if w.name not in not_yours for i in w.items}
    assert ("ceiling" in [q["question"] for q in asked]) == ("Ceilings" not in not_yours)
    assert not not_yours or any(f"Ruled out at the first stop, as not your work: {', '.join(not_yours)}." == x for x in done.notes)
    assert "1 page of the folder was not used: see the sheet 'Pages not used'." in done.notes and job.steps.unused == [("Site.pdf", 1, "")]


# ---- going on, and a changed answer ----------------------------------------------------------------------------------------------------------

def test_a_changed_scale_reads_its_own_floor_again_and_an_answer_about_it_is_not_used(tmp_path):
    job = Job(tmp_path, Fake(house()))
    job.look()
    _, before = job.doubts()
    assert sorted(job.steps.log) == [(F, 50), (G, 50), (S, 50)]
    first = next((tmp_path / "gate2").glob("first-floor-*"))
    was = (first / "answer.json").read_text()
    job.say(first, says="another scale", scale=100, sure=True)
    assert job.go().gate == 2 and job.steps.log[3:] == [(F, 100)] and not (tmp_path / "draft").exists()              # the old draft does not stand beside new answers
    job.look()
    _, after = job.doubts()
    assert job.steps.log[3:] == [(F, 100)]
    assert [x.quantity for x in get(after.draft, G, li.FLOOR)] == [x.quantity for x in get(before.draft, G, li.FLOOR)]
    rooms = get(after.draft, F, li.FLOOR)
    assert all("scale 1:100 typed by you at the second stop" in x.how for x in rooms if x.what != li.TOTAL)
    assert any("was not used, as its floor was read again" in x and F in x for x in after.notes)
    (first / "answer.json").write_text(was)                   # back again: the old reading is still there
    _, back = job.doubts()
    assert len(job.steps.log) == 4 and [x.line.quantity for x in back.draft.lines] == [x.line.quantity for x in before.draft.lines]


def test_a_scale_nobody_knows_is_asked_with_no_outline_to_say_yes_to(tmp_path):
    job = Job(tmp_path, Fake({G: house()[G]}, scales={G: None}))
    (folder,) = job.go().folders
    assert json.loads((folder / "question.json").read_text())["says"] == ["another scale", "leave it out"] and job.steps.log == []
    job.say(folder, says="another scale", scale=50)
    (after,) = job.go().folders
    assert after != folder and job.steps.log == [(G, 50)]
    job.say(after, says="another scale", scale=50)
    with pytest.raises(Refused, match="given before"):
        job.go()


def test_an_answer_that_settles_changes_the_line_and_one_changed_later_the_same(tmp_path):
    job = Job(tmp_path, Fake({F: house()[F]}))
    job.look()
    asked = []
    while isinstance(got := job.go(), Stop):
        q = json.loads((got.folders[0] / "question.json").read_text())
        asked.append((q["question"], got.folders[0]))
        job.say(got.folders[0], choice="flat" if q["question"] == "ceiling" else "unknown")
    assert {x.state for x in got.draft.lines if x.line.item == li.CEILING} == {"By your answer"}
    folder = dict(asked)["ceiling"]
    places = json.loads((folder / "question.json").read_text())["places"]
    job.say(folder, places={places[0]: "flat", places[1]: "slopes"})
    states = [x.state for x in job.go().draft.lines if x.line.item == li.CEILING and x.line.what != li.TOTAL]
    assert states == ["By your answer", "In doubt"]           # the one that slopes is at least the plan under it (W1.522)


def test_a_question_is_written_once_and_asked_again_unchanged(tmp_path):
    job = Job(tmp_path, Fake(house()))
    first = {f: (f / "question.json").stat().st_mtime_ns for f in job.go().folders}
    assert {f: (f / "question.json").stat().st_mtime_ns for f in job.go().folders} == first and len(job.steps.log) == 3


def test_blocks_are_the_floors_with_none_missing_between():
    r = Reading(G, h.ground(), h.doors(), 50, "P")
    of = [Storey(n, r if n != "c" else None) for n in "abcd"]
    assert [[s.name for s in b] for b in listing.blocks(of)] == [["a", "b"], ["d"]] and listing.blocks([replace(of[2])]) == []


def test_the_draft_holds_every_line_of_the_list_worked_out_by_hand_and_no_other(tmp_path):
    """The kinds the run covers, line by line, on two floors with every answer; from PDFs: `test_run.py`."""
    job = Job(tmp_path, Fake({k: house()[k] for k in (G, F)}))
    job.look()
    asked, done = job.doubts()
    readings = [Reading(n, *house()[n], 50, f"P-{k}") for k, n in enumerate((G, F), 1)]
    hand = answers.work([readings, readings], said={p: "unknown" for q in asked for p in q["places"]}).lines
    order = {id(x): n for n, x in enumerate(hand)}
    mine = sorted((x.line for x in done.draft.lines), key=lambda x: next(order[id(y)] for y in hand if y.key == x.key))
    assert mine == [x for x in hand if x.item in work.kept(())] and len(mine) >= 15


ANSWERS = ('"Yes": it is measured. "Nearly": it is measured as it stands and marked in doubt; say in one line what is wrong, and about how much if you know. '
           '"Outline wrong" or "leave it out": this floor is in no number, and you measure it by hand.')


@pytest.mark.parametrize("left", [[], ["Stairs, 30.00 m2", "Void, 2.10 m2"]])
def test_gate_2_asks_with_the_spaces_it_leaves_out(tmp_path, left):
    steps = Fake({G: (h.upper(), tagged(1, 1.5))})
    steps.read = lambda f, at, tell: Read(50, "as the test says", seen={"not_counted": left})
    (folder,) = Job(tmp_path, steps).go().folders
    said = ' Not counted on this floor: Stairs, 30.00 m2; Void, 2.10 m2. "yes" goes on without them, and the draft names them. If any of it should count, add its m2 to the floor and ceiling totals of the draft yourself, less what another room already covers: no answer can put it in yet.' if left else ""
    assert json.loads((folder / "question.json").read_text())["text"] == f"Is the scale right, and does the outline follow the walls? {ANSWERS}{said}{how_high.ASK}{how_high.DOORS}"


# ---- W1.470: how much of a space that is not counted is floor ----------------------------------------------------------------------------------

def with_stair():
    up = h.upper()
    up["rooms"]["R1"] |= {"is": "stair", "names": ["Stairs"], "ceiling": "none"}
    return up


def found(d):
    return next((x for x in d.lines if (x.line.storey, x.line.item, x.line.what) == (F, li.FLOOR, "Stairs")), None)


class Spaces(Fake):
    """As the real steps do: the question names the spaces as they are held, and the reading takes what was said of them."""
    def read(self, f, at, tell):
        held = hold([self.reading(f, at)])
        return Read(50, "as the test says", seen={"not_counted": nc.named(nc.not_counted(held)), "spaces": nc.asked(held)})

    def reading(self, f, at):
        return replace(super().reading(f, at), floor_said=f.said)


def with_spaces(tmp_path, **spaces):
    job = Job(tmp_path, Spaces({G: (h.ground(), tagged(1, 1.5)), F: (with_stair(), tagged(2, 1.5))}))
    place = json.loads((next(p for p in job.go().folders if "first" in p.name) / "question.json").read_text())["spaces"][0]["space"]
    job.look(First={"says": "yes", **({"spaces": {spaces.pop("at", place): spaces}} if spaces else {})})
    return job


def test_gate_2_asks_of_each_space_how_much_is_floor_and_says_how_to_answer(tmp_path):
    q = [json.loads((p / "question.json").read_text()) for p in Job(tmp_path, Spaces({F: (with_stair(), tagged(2, 1.5))})).go().folders][0]
    (x,) = q["spaces"]
    assert (x["letter"], x["called"], x["most_m2"]) == ("A", "Stairs, 30.00 m2", 30.0) and x["space"].startswith("30.00 m2 at ")
    assert "The grey space A (Stairs) is 30.00 m2. How much of it is floor: none, all, or how many m2? And has that floor a ceiling?" in q["text"]
    assert not any(x in q["text"] for x in ('"spaces"', '"space"', "true", "At most")) and '"ceiling": true or false' in q["how_to_answer"]      # how to write it down is not for a person
    assert nc.ADD[1:] not in q["text"]                        # only of a scrap or a refused room, and there is none


@pytest.mark.parametrize(("said", "floor"), [({"floor": "none"}, None), ({"floor": "all", "ceiling": True}, 30.0), ({"floor": 12.5}, 12.5), ({}, None)])
def test_what_is_said_of_a_space_at_gate_2_goes_into_the_draft(tmp_path, said, floor):
    job = with_spaces(tmp_path, **said)
    _, done = job.doubts()
    x = found(done.draft)
    assert (x and x.line.quantity) == floor and (x is None or x.state == "By your answer" and "yped by you at the second stop, 2026-" in x.how)
    names = [y.name for y in done.draft.not_measured]
    assert ("Not counted: Stairs, 30.00 m2" in names) is (not said) and ("No floor, by your answer: Stairs, 30.00 m2" in names) is (said.get("floor") == "none")


@pytest.mark.parametrize(("said", "why"), [
    ({"floor": 30.02}, "30.02 m2 is more than the 30.00 m2 that can be floor there: its size, less what another room or hole covers"), ({"floor": 0}, "floor is 'none', 'all', or a number of m2 over 0"), ({"floor": True}, "floor is 'none'"),
    ({"floor": "some"}, "floor is 'none'"), ({"floor": "none", "ceiling": True}, "only over a floor"), ({"floor": "all", "ceiling": "yes"}, "ceiling is true or false"), ({"floor": "all", "by": "someone"}, "it may not hold 'by'")])
def test_what_cannot_be_floor_is_refused_in_plain_words(tmp_path, said, why):
    with pytest.raises(Refused, match=re.escape(why)):
        with_spaces(tmp_path, **said).go()


@pytest.mark.parametrize("when", [None, "2026-03-02", "2026-03-02T09:01:00"])
def test_an_answer_on_a_space_needs_its_date_time_and_offset(tmp_path, when):
    job = with_spaces(tmp_path, floor="all")
    path = next(p for p in (tmp_path / "gate2").glob("first*")) / "answer.json"
    path.write_text(json.dumps({**json.loads(path.read_text()), "answered": when}))
    with pytest.raises(Refused, match="say when it was answered"):
        job.go()


def test_an_answer_on_a_space_that_is_not_there_is_not_used_and_the_draft_says_so(tmp_path):
    _, done = with_spaces(tmp_path, at="24.00 m2 at 1.00;1.00", floor="all").doubts()
    assert found(done.draft) is None and any("What was said there of the space of 24.00 m2 at 1.00;1.00 is not used" in n for n in done.notes)


@pytest.mark.parametrize("name", ["A", "Stairs", "someone said 30.00 m2 at 2.50;3.00"])
def test_a_space_named_by_its_letter_or_other_words_is_refused_and_told_how(tmp_path, name):
    with pytest.raises(Refused, match="not by its letter or other words"):
        with_spaces(tmp_path, at=name, floor="all").go()


def test_a_floor_read_again_does_not_use_what_was_said_of_its_spaces(tmp_path):
    job = with_spaces(tmp_path, floor="all")
    job.doubts()
    key = job.steps.key
    job.steps.key = lambda f: key(f) + ("again" if f.name == F else "")
    (again,) = job.go().folders
    job.say(again, says="yes")
    _, done = job.doubts()
    assert found(done.draft) is None and "Not counted: Stairs, 30.00 m2" in [y.name for y in done.draft.not_measured]


def test_two_starts_that_save_at_once_both_get_through(tmp_path, monkeypatch):
    """One start writes its clock or its question while another does the same: neither takes the other's file away, and nobody reads half of one."""
    mine, other = clock.Clock(tmp_path / "clock.json"), clock.Clock(tmp_path / "clock.json")
    real, pid, late = Path.replace, os.getpid(), []

    def in_between(p, to):                                    # all that the other one does falls between this one's writing and its moving
        if not late:
            late.append(p)
            monkeypatch.setattr(os, "getpid", lambda: pid + 1)
            other.begin()
            gates.ask(tmp_path, {"text": "?"}, None)
            monkeypatch.setattr(os, "getpid", lambda: pid)
        return real(p, to)
    monkeypatch.setattr(Path, "replace", in_between)
    mine.begin()
    late.clear()
    gates.ask(tmp_path, {"text": "!"}, None)
    assert late and json.loads((tmp_path / "clock.json").read_text())["starts"]
    assert json.loads((tmp_path / gates.QUESTION).read_text()) == {"text": "!"} and not list(tmp_path.glob("*.new"))
