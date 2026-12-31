"""The single run with no PDF and no AI: made-up steps handed in, the floors of `tests/joblist_house.py` (design: architecture/design/run.md)."""
from __future__ import annotations

import json
import re
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from bim.joblist import answers, needs
from bim.joblist import lines as li
from bim.joblist import questions as qs
from bim.joblist.doubts import KINDS, US
from bim.joblist.held import Reading
from bim.run import clock, gates, listing, money, work
from bim.run.gates import Page, Refused
from bim.run.listing import Storey
from bim.run.proposed import Search, Shown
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

    def __init__(self, floors, fails=(), scales=None, finds=Search()):
        self.floors, self.fails, self.scales, self.log, self.finds, self.searched, self.shown = floors, dict(fails), scales or {}, [], finds, [], []

    def pages(self):
        return [Page(f"{n}.pdf", 1) for n in (*self.floors, "Site", *(("Doors", "More") if self.finds != Search() else ()))]

    def search_key(self, floors):
        return "-".join(f"{f.plan.page}{f.box_mm[0]:g}" for f in floors)

    def schedules(self, floors, at):
        if not at.exists():
            at.mkdir(parents=True)
            self.searched.append(at.name)
        return self.finds

    def show_some(self, pages, to):
        self.shown.append(list(pages))
        to.write_bytes(b"picture")

    def show_pages(self, to):
        to.write_bytes(b"picture")

    def key(self, f):
        return "-".join(map(str, (f.scale, f.sure, *(p.file for p in (*f.schedules, *f.found)))))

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
        self.checked = [*getattr(self, "checked", ()), [f.name for f, *_ in floors]]
        to.mkdir(parents=True)
        return []

    def write(self, d, notes, to):
        to.mkdir(parents=True)
        (to / "draft.txt").write_text("\n".join(notes))
        return to / "draft.txt"


class Job:
    def __init__(self, home: Path, steps: Fake, not_yours=(), **more):
        self.home, self.steps = home, steps
        (home / "gate1").mkdir()
        self.sheets(not_yours, **more)

    def sheets(self, not_yours=(), schedules=(), left=0, **more):
        """Gate 1. `schedules`: the files listed on every floor; None: nobody says a word of them. `left`: of the plans' boxes."""
        of = {} if schedules is None else {"schedules": [{"file": f, "page": 1} for f in schedules]}
        self.say(self.home / "gate1", floors=[{"name": n, "file": f"{n}.pdf", "box_mm": [left, 0, 100, 100], "number": f"P-{k}", **of} for k, n in enumerate(self.steps.floors, 1)], not_yours=list(not_yours), set_up=SHOWN, **more)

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


# ---- the schedules nobody listed (W1.469) ------------------------------------------------------------------------------------------------------

DOORS, MORE = Page("Doors.pdf", 1), Page("More.pdf", 1)
BOTH = Search((Shown(DOORS, ("D1",)), Shown(MORE, ("D2",))), ("2 schedule sheets found on 5 pages", "Site.pdf, page 1: left out"))


def second(job):
    """The second question of gate 1, and its folder."""
    got = job.go()
    assert isinstance(got, Stop) and got.gate == 1 and got.folders != (job.home / "gate1",), got
    return got.folders[0], json.loads((got.folders[0] / "question.json").read_text())


def read_with(job):
    """The pages each floor was read with, as listed and as found: from the marks of the readings."""
    assert job.go().gate == 2
    return {json.loads((f / "question.json").read_text())["floor"]: f.name.split("False")[-1].strip("-").split("-") for f in job.go().folders}


@pytest.mark.parametrize(("listed", "asks"), [(None, ["Doors.pdf", "More.pdf"]), ([], ["Doors.pdf", "More.pdf"]), (["Doors.pdf"], ["More.pdf"]), (["Doors.pdf", "More.pdf"], None)])
def test_only_the_schedules_nobody_listed_are_proposed(tmp_path, listed, asks):
    job = Job(tmp_path, Fake(house(), finds=BOTH), schedules=listed)
    if asks is None:
        assert job.go().gate == 2 and not job.steps.shown
        return
    folder, q = second(job)
    assert [p["file"] for p in q["pages"]] == asks and [p.file for p in job.steps.shown[0]] == asks and "D2" in q["pages"][-1]["tags"]
    assert q["says"] == ["yes", "no", "changed"] and any("left out" in x for x in q["search"]) and not job.steps.log                 # no floor is read before the answer
    second(job)
    assert len(job.steps.searched) == len(job.steps.shown) == 1                             # started again: no second search, the same question


@pytest.mark.parametrize(("listed", "said", "files"), [
    (None, {"says": "yes"}, ["Doors.pdf", "More.pdf"]), (["Doors.pdf"], {"says": "yes"}, ["Doors.pdf", "More.pdf"]),
    (["Doors.pdf"], {"says": "no"}, ["Doors.pdf"]), ([], {"says": "no"}, [""]),
    (None, {"says": "changed", "take_off": [{"file": "More.pdf", "page": 1}]}, ["Doors.pdf"]),
    ([], {"says": "changed", "take_off": [{"file": "More.pdf", "page": 1}], "add": [{"file": "Site.pdf", "page": 1}]}, ["Site.pdf", "Doors.pdf"])])
def test_the_floors_are_read_with_the_schedules_a_person_said(tmp_path, listed, said, files):
    job = Job(tmp_path, Fake(house(), finds=BOTH), schedules=listed)
    folder, _ = second(job)
    job.say(folder, **said)
    assert list(read_with(job).values()) == [files] * 3
    assert {r["gate"]: r["minutes"] for r in json.loads((tmp_path / "clock.json").read_text())["rows"]}["gate 1, sheets and scope"] == 2                 # a minute for each question
    job.sheets(schedules=listed, left=5)                                                    # other boxes: another search, and the question again
    second(job)
    assert len(job.steps.searched) == 2


def test_an_answer_changed_reads_the_floors_again_and_put_back_finds_the_old_ones(tmp_path):
    job = Job(tmp_path, Fake(house(), finds=BOTH), schedules=None)
    folder, _ = second(job)
    for said, read in (("yes", 3), ("no", 6), ("yes", 6)):
        job.say(folder, says=said)
        assert job.go().gate == 2 and len(job.steps.log) == read


def test_a_list_given_after_the_answer_asks_only_when_other_pages_are_left_to_show(tmp_path):
    job = Job(tmp_path, Fake(house(), finds=BOTH), schedules=None)
    folder, _ = second(job)
    job.say(folder, says="no")
    job.sheets(schedules=[])                                                                # the same pages are left to show: answered already
    assert job.go().gate == 2
    job.sheets(schedules=["Doors.pdf"])
    assert second(job)[0] != folder and len(job.steps.searched) == 1


@pytest.mark.parametrize("listed", [None, [], ["Doors.pdf"]])
def test_none_found_is_said_only_where_nobody_said_a_word_of_schedules(tmp_path, listed):
    job = Job(tmp_path, Fake(house(), finds=Search((), ("no schedule found on 5 pages",))), schedules=listed)
    if listed is not None:
        assert job.go().gate == 2
        return
    folder, q = second(job)
    assert "no schedule found on 5 pages" in q["text"].lower() and q["pages"] == [] and q["says"] == ["no", "changed"]
    job.say(folder, says="changed", add=[{"file": "More.pdf", "page": 1}])
    assert list(read_with(job).values()) == [["More.pdf"]] * 3


def test_a_copy_of_a_listed_page_is_no_new_page(tmp_path):
    job = Job(tmp_path, Fake(house(), finds=Search((Shown(MORE, ("D1",), (DOORS,)),))), schedules=["Doors.pdf"])
    assert job.go().gate == 2


@pytest.mark.parametrize("listed", [None, ["Doors.pdf"]])
def test_a_search_that_fails_leaves_the_lists_as_given_and_says_so_in_the_draft(tmp_path, listed):
    job = Job(tmp_path, Fake(house(), finds=Search(failed="a fault in the program")), schedules=listed)
    job.look()
    _, got = job.doubts()
    assert len([n for n in got.notes if "schedules" in n and "a fault in the program" in n]) == 1
    told = [json.loads(x) for x in (tmp_path / "status.jsonl").read_text().splitlines()]
    assert [x["state"] for x in told if x["step"] == "schedules"][-1] == "failed"


@pytest.mark.parametrize(("said", "why"), [
    ({"says": "perhaps"}, "it is one of"), ({"says": "yes", "add": []}, "may not hold 'add'"), ({"says": "changed"}, "adds nothing and takes nothing off"),
    ({"says": "changed", "add": [{"file": "Lost.pdf", "page": 1}]}, "no page of the folder"), ({"says": "changed", "take_off": [{"file": "Site.pdf", "page": 1}]}, "is not proposed")])
def test_an_answer_on_schedules_that_cannot_be_used_is_refused_with_the_reason(tmp_path, said, why):
    job = Job(tmp_path, Fake(house(), finds=BOTH), schedules=None)
    folder, _ = second(job)
    job.say(folder, **said)
    with pytest.raises(gates.Refused, match=why):
        job.go()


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
    assert clock.said(c.rows())[-2:] == ["All gates: 7.0 minutes, and 1 answer not timed", "Set-up by hand, apart from them: 20.0 minutes"]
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
    assert [(x["state"], x.get("why")) for x in facts(tmp_path) if x["step"] == "reading"][-1] == ("failed", "A person left this floor out at gate 2.")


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
        out.append((done.draft, done.notes, done.path.read_text()))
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
    assert [json.loads(x)["state"] for x in lines[1:]] == ["started", "failed"] and "may not hold" in json.loads(lines[-1])["why"]


# ---- the kinds of work, and which doubt --------------------------------------------------------------------------------------------------------

def test_every_need_of_a_house_is_in_one_kind_of_work_and_every_doubt_has_a_size():
    assert sorted(n for w in work.WORKS for n in w.needs) == sorted(n.name for n in needs.NEEDS)
    asked = [k for k in qs.ASKED if KINDS[k].who != US]
    assert sorted(money.SIZE) == sorted(asked) and sum(map(len, money.SIZES.values())) == len(money.SIZE)


def ask_of(kind, item, quantity, room_m2, places=1):
    """A made-up list with one line and one open doubt that can change it."""
    about = tuple(f"R{n}" for n in range(1, places + 1))
    spots = tuple(SimpleNamespace(place=f"{kind}|{r}", storey=G, text="", choices=(), about=((r,), ()), moves=(1,)) for r in about)
    model = SimpleNamespace(rooms={r: SimpleNamespace(outline_area=room_m2) for r in about})
    return SimpleNamespace(both=[SimpleNamespace(model=model)], lines=[SimpleNamespace(item=item, quantity=quantity, what="x")], open=[SimpleNamespace(id=kind, text=kind, spots=spots)])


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
    assert len(asked) == 10 and [q["question"] for q in asked[:3]] == ["status", "finish", "type"] and {q["size"] for q in asked} == {"big", "medium"}
    assert any("not put to a person (10 a job is the most)" in x for x in done.notes)
    assert sum("door" in w for x in done.draft.lines if x.line.item == li.INSIDE_DOOR for w in x.words) >= 3
    assert (job.go().path.parent.parent / "earlier").exists() and not list((tmp_path / "gate3").glob("11"))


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
    assert {(c.value, c.fill.fgColor.rgb[-6:]) for c in cells if c.value in workbook.STATE and c.column == workbook.TRUST and c.parent.title == "Draft take-off"} == {(x.state, workbook.STATE[x.state]) for x in done.draft.lines}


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
    assert any(x.startswith("NOT MEASURED: First floor. A total of the whole house is without it.") for x in done.notes)
    assert job.steps.checked == [[G], [S]]                    # apart: the second floor does not stand on the ground floor
    ceilings = get(done.draft, G, li.CEILING)
    assert ceilings and all(any(d.kind == "open_above" and not d.settled for d in x.doubts) for x in ceilings)
    assert not any(d.kind == "open_above" for x in get(done.draft, S, li.CEILING) for d in x.doubts)


def test_a_stair_under_a_floor_nobody_measured_leaves_the_ceiling_below_it_in_doubt():
    up = h.upper()
    up["rooms"]["R1"] |= {"is": "stair", "names": ["Stairs"], "ceiling": "none"}
    of = [Storey(n, Reading(n, a, h.doors(), 50, "P")) for n, a in ((G, h.ground()), (F, up))]
    text = listing.STAIR_ABOVE.format(F)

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
    of = [Storey(n, Reading(n, h.upper(), tagged(k, 1.5), 50, "P"), note=note) for k, n, note in ((1, G, ""), (11, F, "scale 1:50 given by a person at gate 2"))]
    works = listing.works(of, {})
    d = listing.draft(of, works)
    known = {(x.storey, x.item, x.what): x.known.value for x in (y.line for y in d.lines)}
    assert known[G, li.FLOOR, "Landing"] == known[G, li.FLOOR, li.TOTAL] == known[F, li.INSIDE_DOOR, "single leaf 826 x 2040 mm"] == "calculated"
    assert {known[k] for k in ((F, li.FLOOR, "Landing"), (F, li.FLOOR, li.TOTAL), (li.HOUSE, li.FLOOR, li.TOTAL), (F, li.INSIDE_WALL, "60 to 120 mm thick"))} == {"said by the estimator"}


@pytest.mark.parametrize("floors", [(G,), (G, F)])
def test_stairs_that_were_not_read_put_the_floor_and_ceiling_totals_of_that_floor_in_doubt_and_change_no_number(floors):
    of = [Storey(n, Reading(n, h.upper(), tagged(1 + 10 * k, 1.5), 50, "P")) for k, n in enumerate(floors)]
    unread = [*of[:-1], replace(of[-1], no_stairs="step 21 stairs: made up.", where="P-9")]
    was, now = (listing.draft(x, listing.works(x, {})) for x in (of, unread))
    assert [(x.line.storey, x.line.item, x.line.what, x.line.quantity) for x in was.lines] == [(x.line.storey, x.line.item, x.line.what, x.line.quantity) for x in now.lines]
    new = [x.line for a, x in zip(was.lines, now.lines, strict=True) if a.line.own != x.line.own]
    assert {(x.storey, x.item, x.what) for x in new} == {(floors[-1], i, li.TOTAL) for i in (li.FLOOR, li.CEILING)}
    assert all("the stairs could not be read, no stair is taken off this floor" in x.how and not x.clear for x in new)
    assert [(x.storey, x.why, x.where) for x in now.not_measured if x.name == listing.NO_STAIRS] == [(floors[-1], "step 21 stairs: made up.", "P-9")]
    if len(floors) > 1:
        assert all(not x.line.clear for x in now.lines if x.line.storey == li.HOUSE and x.line.item in (li.FLOOR, li.CEILING))


def test_a_floor_that_cannot_be_read_and_one_left_out_are_in_the_draft_by_name(tmp_path):
    job = Job(tmp_path, Fake(house(), fails={F: "step 02 trace_walls: refused twice"}))
    job.look(Second={"says": "leave it out"})
    _, done = job.doubts()
    assert {x.storey: x.why for x in done.draft.not_measured if x.storey} | {G: ""} == {G: "", F: "It could not be read: step 02 trace_walls: refused twice", S: "A person left this floor out at gate 2."}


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


# ---- kinds of work ---------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("not_yours", [(), ("Ceilings", "Roof"), ("Floors", "Ceilings", "Inside walls", "Inside doors")])
def test_no_kind_of_work_is_missing_with_no_reason(tmp_path, not_yours):
    job = Job(tmp_path, Fake(house()), not_yours)
    job.look()
    asked, done = job.doubts()
    d, why = done.draft, {x.name: x.why for x in done.draft.not_measured}
    for w in work.WORKS:
        there = any(x.line.item in w.items for x in d.lines)
        assert there == (bool(w.items) and w.name not in not_yours)
        reason = work.RULED_OUT if w.name in not_yours else work.NOT_COVERED if not w.items else None
        assert reason is None or [why[n] for n in w.needs] == [reason] * len(w.needs)
    assert {x.line.item for x in d.lines} <= {i for w in work.WORKS if w.name not in not_yours for i in w.items}
    assert ("ceiling" in [q["question"] for q in asked]) == ("Ceilings" not in not_yours)
    assert not not_yours or any(f"Ruled out at gate 1, as not your work: {', '.join(not_yours)}." == x for x in done.notes)
    assert "Pages of the folder that were not used: Site.pdf page 1." in done.notes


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
    assert all("scale 1:100 given by a person at gate 2" in x.how for x in rooms if x.what != li.TOTAL)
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
    assert sorted(states) == ["By your answer", "In doubt"]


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


@pytest.mark.parametrize("left", [[], ["Stairs, 30.00 m2", "Void, 2.10 m2"]])
def test_gate_2_asks_with_the_spaces_it_leaves_out(tmp_path, left):
    steps = Fake({G: (h.upper(), tagged(1, 1.5))})
    steps.read = lambda f, at, tell: Read(50, "as the test says", seen={"not_counted": left})
    (folder,) = Job(tmp_path, steps).go().folders
    said = ' Not counted on this floor: Stairs, 30.00 m2; Void, 2.10 m2. "yes" goes on without them, and the draft names them. If any of it should count, add its m2 to the floor and ceiling totals of the draft yourself, less what another room already covers: no answer can put it in yet.' if left else ""
    assert json.loads((folder / "question.json").read_text())["text"] == f"Is the scale right, and does the outline follow the walls?{said}"
