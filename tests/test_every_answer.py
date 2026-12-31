"""Every choice of every question a person can be asked, each given once on a drawn house (W1.478, mark (b); design: architecture/design/questions.md, "What each answer does"),
and what "some of it is there already" does to the numbers (mark (e)). Every value is invented."""
from __future__ import annotations

import json
import re
import shutil
from dataclasses import replace
from pathlib import Path

import pytest

from bim.bimmodel import Basis
from bim.joblist import answers as an
from bim.joblist import asks as ak
from bim.joblist import by_eye as eye
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist import questions as qs
from bim.joblist.stairs import Seen
from bim.run import money
from bim.run.run import Stop
from tests import joblist_house as d
from tests import test_joblist_windows as wi
from tests.test_answers_change_the_draft import (
    DOOR,
    NEW_AFTER,
    draft_of,
    high,
    landing,
    one_floor,
    parted,
    rooms_of,
    through,
)
from tests.test_joblist_answers import read, run, smaller_garage
from tests.test_joblist_doubts import (
    NO_WIDTH,
    SEEN,
    SWING,
    G,
    ask,
    asked,
    get,
    printed,
)
from tests.test_joblist_no_wall import in_the_landing
from tests.test_joblist_not_counted import two_scraps
from tests.test_run_parts import F, Fake, Job, tagged

# ---- the drawn case of each kind ----------------------------------------------------------------------------------------

def with_(a, **more):
    return {**a, **more}


def lone(what, at, **more):
    return {"id": "D7", "at": list(at), "held": False, "what": what, "leaf": "single", "mark": None, **more}


def two_floors(up=None, seen=(), low=None, doors=None, **more):
    return [h.Reading(G, low or d.ground(), d.doors(), 50, "P-1"), h.Reading(F, up or d.upper(), doors or d.doors(), 50, "P-2", seen=tuple(seen), **more)]


def screened():
    u = d.upper()
    u["rooms"]["R2"].update(outline_m2=8.7, loops=[d.loop(((5.1, 0), "wall", "S", "b"), ((8.0, 0), "wall", "E", "b"), ((8.0, 3.0), "other", "S1", None), ((5.1, 3.0), "wall", "P", "b"))])
    u["rooms"]["R3"] = d.room("RG3", ["Ensuite"], d.loop(((5.1, 3.0), "other", "S1", None), ((8.0, 3.0), "wall", "E", "b"), ((8.0, 6.0), "wall", "N", "b"), ((5.1, 6.0), "wall", "P", "b")), 8.7)
    u["names_read"] = [*u["names_read"][:-1], {"name": "Bathroom", "at": d.at(6.5, 1.0)}, {"name": "Ensuite", "at": d.at(6.5, 5.0)}]
    return with_(u, glass=SCREEN)


def no_ring():
    a = d.ground()
    del a["walls"]["N"]
    for e in (e for r in a["rooms"].values() for loop in r["loops"] for e in loop if e["id"] == "N"):
        e["kind"], e["id"] = "open", "G9"
    return a


def assumed_side():
    a = d.upper()
    a["rooms"]["R2"] |= {"outline_m2": 11.4, "loops": [d.loop(((5.1, 0), "wall", "S", "b"), ((7.0, 0), "assumed", "a line our code drew", None), ((7.0, 6.0), "wall", "N", "b"), ((5.1, 6.0), "wall", "P", "b"))]}
    return a


def lost_wall(external, x=9.0):
    a = d.ground()
    a["walls"]["X"] = {**d.wall(((x, 0.0), (x, 1.0)), ((x + 0.02, 0.0), (x + 0.02, 1.0)), external), "id": "X"}
    return a


def no_utility():
    a = d.ground()
    del a["rooms"]["R2"]
    a["names_read"] = [x for x in a["names_read"] if x["name"] != "Utility"]
    return a


STRAIGHT = Seen(((0, 0), (0.9, 0), (0.9, 3.0), (0, 3.0)), True, True)                # 2.70 m2, along the landing's west wall
HOLE = eye.Hole("Landing", (3.0, 2.0), SEEN, (0.0, 0.0), below=("Kitchen",))
SCREEN = [{"id": "S1", "start": [5.1, 3.0], "end": [8.0, 3.0], "what": "glass screen", "space": "RG2"}]
LOOK = wi.found(wi.opening(1, wi.SOUTH, 2.0, mark="W1", why=["the column says frame"]), wi.opening(2, wi.SOUTH, 6.5, (1.0, None)), not_held=[wi.not_held(4, "W4", 2.5)], loose=[wi.loose("W8", 6.0)],
                asked=["the plan prints no tag for some window", wi.NO_TAGS])
CASES = {
    "status": lambda: one_floor(), "finish": lambda: one_floor(), "type": lambda: one_floor(), "open_plan": lambda: one_floor(), "ceiling": lambda: one_floor(),
    "no_name": lambda: one_floor(with_(rooms_of(d.ground(), "R2", names=[]), names_read=[x for x in d.ground()["names_read"] if x["name"] != "Utility"])),
    "words": lambda: one_floor(printed(d.ground(), ("Zephyr", 6.5, 1.0))), "screen": lambda: one_floor(d.ground() | {"glass": SCREEN}), "at_screen": lambda: one_floor(screened()),
    "scrap": lambda: one_floor(two_scraps(d.upper())), "side": lambda: one_floor(assumed_side()), "joined": lambda: one_floor(parted()),
    "stair_beside": lambda: one_floor(rooms_of(d.ground(), "R2", ceiling="none") | {"questions": asked("G1, an open line: where does it stand?", "RG1", "RG2")}),
    "stair_in": lambda: one_floor(printed(d.ground(), ("Stair", 6.5, 3.0))), "lift_in": lambda: one_floor(printed(d.ground(), ("Lift", 6.5, 3.0))), "void_in": lambda: one_floor(printed(d.ground(), ("Void", 6.5, 3.0))),
    "stair_off": lambda: two_floors(stairs=(STRAIGHT,)), "stair_more": lambda: two_floors(stairs=(STRAIGHT, Seen(((3.0, 0), (3.9, 0), (3.9, 3.0), (3.0, 3.0)), True, False))),
    "no_stair": lambda: two_floors(rooms_of(d.upper(), "R1", **{"is": "room", "names": ["Living Room"]})),
    "walked": lambda: one_floor(rooms_of(d.upper(), "R2", **{"is": "stair", "ceiling": "none", "names": ["Study"]})), "hole_lost": lambda: one_floor(printed(d.ground(), ("Lift", 5.05, 3.0))),
    "floor_hole": lambda: one_floor(seen=[eye.Hole("Utility", (9.0, 9.0), SEEN, (0.0, 4.0))]), "ceiling_hole": lambda: two_floors(seen=[replace(HOLE, sides=(9.0, 9.0))]),
    "open_above": lambda: two_floors(printed(d.upper(), ("Void", 6.5, 3.0))),
    "all_hole": lambda: one_floor(d.upper(), seen=[eye.Hole("Bathroom", (2.9, 6.0), SEEN, (5.1, 0.0))]),
    "all_open": lambda: two_floors(rooms_of(d.upper(), "R2", **{"is": "void", "ceiling": "none", "names": []}) | {"unsure_texts": printed(d.upper(), ("Void", 6.5, 3.0))["unsure_texts"], "names_read": d.upper()["names_read"][:1]}),
    "drop": lambda: one_floor(rooms_of(d.ground(), "R3", ceiling="sloping or stepped"), DOOR, [high(2.4, "Garage", printed=("Garage",)), high(2.4, "Kitchen", "Utility")]),
    "two_parts": lambda: (one_floor(rooms_of(d.ground(), "R1", printed_m2=20.0)), (ask(4, ak.SPLIT, "one", "two", rooms=((G, "Kitchen"),), corner=(2.1, 3.9)),)),
    "at_hole": lambda: one_floor(d.upper(), seen=[HOLE]), "room_lost": lambda: one_floor(d.ground() | {"not_held": [{"id": "RG8", "what": "room", "names": ["Pantry"], "outline_m2": 3.0, "rule": "rooms-overlap"}]}),
    "no_rooms": lambda: two_floors(d.upper() | {"rooms": {}, "names_read": []}), "space": lambda: one_floor(d.ground() | {"questions": asked("an empty space of 3.20 m2 at (3.00, 2.00) is no room: a shaft?")}),
    "no_ring": lambda: one_floor(no_ring()), "roof_behind": lambda: two_floors(rooms_of(d.upper(), "R2", ceiling="sloping or stepped")),
    "open_end": lambda: one_floor(d.ground() | {"questions": asked("G1, a wall's end that stands open: what stands there?", "P")}), "not_new": lambda: one_floor(in_the_landing(0)),
    "wall_head": lambda: one_floor(seen=[high(2.4)]), "wall_wait": lambda: one_floor(seen=[high(2.4, "Kitchen", "Utility"), eye.Ceiling(("Kitchen", "Garage"), "sloping or stepped", SEEN)]),
    "wall_side": lambda: one_floor(seen=[high(2.4, "Garage")]), "wall_two": lambda: one_floor(seen=[high(2.7, "Garage"), high(2.4)]), "wall_door": lambda: one_floor(doors=DOOR, seen=[high(2.05)]),
    "inside_wall_lost": lambda: one_floor(lost_wall(False, 6.0)), "outside_wall_lost": lambda: one_floor(lost_wall(True)), "reader": lambda: one_floor(landing()), "size_walls": lambda: one_floor(landing()),
    "door": lambda: one_floor(doors=d.doors(d.door(1, "P", (5.05, 3.0), doubts=["two tags"]))),
    "schedule": lambda: one_floor(doors=d.doors(*(d.door(n, "P", (5.05, y), doubts=["TBC is printed beside it"], by_schedule=["TBC is printed beside it"]) for n, y in ((1, 1.0), (2, 4.0))))),
    "way": lambda: one_floor(doors=d.doors(d.door(1, "P", (5.05, 3.0), kind="opening", leaf="not said", leaf_w=None, leaf_h=None, doubts=["the wall is drawn right through"]))),
    **dict.fromkeys(("window", "no_height", "window_lost", "opening_lost", "openings_asked", "windows_asked"), lambda: one_floor(seen=[wi.HIGH], openings=LOOK)),
    "no_width": lambda: one_floor(doors=d.doors(NO_WIDTH)), "inside_door_lost": lambda: one_floor(doors=d.doors(d.door(1, "Z", (5.05, 3.0)))), "outside_door_lost": lambda: one_floor(doors=SWING),
    "door_lost": lambda: one_floor(doors={**d.doors(), "tags_with_no_door": ["D9"]}), "lift_door": lambda: one_floor(doors={**d.doors(), "said": {"D7": "lift door"}, "places": {"D7": {"wall": "P", "at": [5.05, 3.0]}}}),
    "lone_door": lambda: one_floor(doors={**d.doors(), "alone": [lone("door", (3.0, 2.0), held=True, shut=[[2.6, 2.0], [3.4, 2.0]], width_m=0.8)]}),
    "door_in_front": lambda: one_floor(doors={**DOOR, "alone": [lone("door", (4.6, 3.0), faces={"id": "D1", "far_m": 0.4})]}),
    "door_before_way": lambda: one_floor(doors={**d.doors(d.door(1, "P", (5.05, 3.0), kind="opening", leaf="not said", leaf_w=None, leaf_h=None), d.door(2, "P", (5.05, 5.0))), "alone": [lone("door", (4.6, 3.0), faces={"id": "D1", "far_m": 0.4})]}),
    "differ": lambda: (read(), read(smaller_garage())), "second": lambda: (read(), read(doors=d.doors(d.door(1, "P", (5.05, 3.0), hole_w=[0.9, "assumed"])))), "only_second": lambda: (read(no_utility()), read()),
}


def case(kind):
    """The two readings, the questions by hand, the answers given before, the list so far, and every place of the kind it asks about."""
    got, asks, said = CASES[kind](), (), {}
    if isinstance(got, tuple) and got[1] and isinstance(got[1][0], ak.Ask):
        got, asks = got
    pair = got if isinstance(got, tuple) else (got, got)
    if kind == "size_walls":
        said = {s.place: "yes" for q in an.work(pair).open if q.id == "reader" for s in q.spots}
    w = an.work(pair, asks, (), said)
    return pair, asks, said, w, [s for q in w.open if q.id == kind for s in q.spots]


def test_every_question_a_person_is_asked_has_its_drawn_case():
    assert set(CASES) | {"looked"} == set(qs.ASKED)           # "looked": what a session saw on the marked plans, below
    assert [k for k in CASES if not case(k)[4]] == []


def test_the_table_of_the_design_page_says_what_each_answer_does():
    page = Path("architecture/design/questions.md").read_text().partition("### What each answer does")[2].partition("**What was answered of the parts")[0]
    rows = [[c.strip() for c in x.strip("|\n").split("|")] for x in page.splitlines() if x.startswith("| `")]
    said = {k: (not settles.startswith("none"), {x for x in re.findall(r"`([^`]+)`", changes)}) for kinds, settles, changes in rows for k in re.findall(r"`(\w+)`", kinds)}
    code = {k: (any(c.does == qs.SETTLES for c in cs), {c.does for c in cs} - {qs.SETTLES, qs.KEPT}) for k, (_, cs) in qs.ASKED.items()}
    code["no_name"] = False, {qs.NAMES}
    assert said == code


@pytest.mark.parametrize(("kind", "key"), [(k, c.key) for k in CASES for c in qs.ASKED[k][1]])
def test_each_choice_of_each_question_ends_in_the_draft_and_is_never_asked_again(kind, key):
    """The one answer is given at every place of the question that offers it."""
    pair, asks, said, was, spots = case(kind)
    spots = [s for s in spots if key in {c.key for c in s.choices}]
    places, choice = {s.place for s in spots}, qs.pick(spots[0].choices, key)
    now = an.work(pair, asks, (), said | dict.fromkeys(places, key))
    before, after = ({(q.id, s.place) for q in w.open for s in q.spots} for w in (was, now))
    assert places and not places & {p for _, p in after} and {k for k, _ in after - before} <= NEW_AFTER.get((kind, key), set())
    d_now = draft_of(now)
    replies = [r for r in d_now.replies if r.said == choice.words]
    assert replies and {r.did for r in replies} == {choice.then}
    left = "\n".join(c.text for c in d_now.causes)             # its words are on the sheet of open questions no more
    others = {y.text for y in now.both[0].doubts if not y.did and not y.settled}
    assert not [s.text for s in spots if s.text in left and s.text not in others]
    moved = {x.key for x in was.lines if any(y.asks == kind and y.place in places and y.moves(x.item) for y in (x.own if x.what == li.TOTAL else x.doubts))}
    lines, numbers = {x.key: x for x in now.lines}, [{x.key: x.quantity for x in w.lines} for w in (was, now)]
    if choice.does == qs.KEPT:                                # the number stays in doubt, and its line says what became of the answer
        assert numbers[0] == numbers[1]
        assert all(lines[k].basis is Basis.ASSUMED and f"you said: {choice.words[0].lower()}{choice.words[1:]} (written down" in lines[k].how for k in moved)
        assert all(any(r.name in w and choice.words in w for r in replies for w in x.words) for x in d_now.lines if x.line.key in moved)
    else:
        assert not [y for x in now.lines for y in (*x.doubts, *x.own) if y.place in places and not y.settled]
        assert choice.does == qs.NAMES or (numbers[0] == numbers[1]) == (choice.does == qs.SETTLES)          # else a number or a line moved, as the choice says


def test_a_question_from_a_look_at_the_plans_is_closed_by_a_yes_and_written_down_by_a_no():
    seen = [an.Seen(G, "Is this one room?", (li.FLOOR,), ("R3",))]
    for key, does in (("yes", qs.SETTLES), ("no", qs.KEPT)):
        now = run(seen=seen, said={seen[0].place: key})
        reply, = draft_of(now).replies
        assert reply.did == qs.THEN[does] and "looked" not in {q.id for q in now.open} and (get(now.lines, G, li.FLOOR, "Garage").basis is Basis.SAID) == (does == qs.SETTLES)


# ---- some of it is there already (mark (e)) -------------------------------------------------------------------------------

TOTALS, EACH = (li.FLOOR, li.CEILING), (li.INSIDE_WALL, li.INSIDE_DOOR)


def test_some_is_there_already_puts_the_totals_and_each_wall_and_door_in_doubt_and_moves_no_number(tmp_path):
    floors = {G: (d.ground(), tagged(1, 1.5)), F: (d.upper(), tagged(11, 1.5))}
    got = {}
    for key in ("mixed", "new", "unknown"):
        (home := tmp_path / key).mkdir()
        got[key] = through(home, floors, lambda q, key=key: {"choice": key if q["question"] == "status" else "flat" if q["question"] == "ceiling" else "unknown"})
    lines = {k: {(x.line.storey, x.line.item, x.line.what): x for x in v[1].draft.lines} for k, v in got.items()}
    assert {k: x.line.quantity for k, x in lines["mixed"].items()} == {k: x.line.quantity for k, x in lines["new"].items()}
    assert [q["places"] for q in got["mixed"][0]] == [q["places"] for q in got["new"][0]]       # nothing more is asked
    for (st, item, what), x in lines["mixed"].items():
        if st == li.HOUSE:                                    # it names the question of its storeys by number
            assert x.state == "In doubt"
            continue
        told = any("there already" in w for w in x.words)
        assert told == (item in EACH or item in TOTALS and what == li.TOTAL), (st, item, what)  # a room's own m2 is right: what nobody knows is whether it is work
        assert not told or x.state == "In doubt"
        for other in ("new", "unknown"):
            assert not any("there already" in w for w in lines[other][st, item, what].words)
    assert any(lines["new"][k].state != "In doubt" and lines["mixed"][k].state == "In doubt" for k in lines["new"] if k[1] == li.INSIDE_WALL)
    assert money.SAID_MIXED in got["mixed"][1].notes


def test_the_sheet_of_questions_does_not_ask_what_some_is_there_already_has_answered(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    from bim.draft import workbook
    counts = {}
    for key in ("mixed", "new"):
        (home := tmp_path / key).mkdir()
        _, got = through(home, {F: (d.upper(), tagged(1, 1.5))}, lambda q, key=key: {"choice": key if q["question"] == "status" else "unknown"})
        book = openpyxl.load_workbook(workbook.write(got.draft, "Drawn", home / "x.xlsx", got.notes))
        counts[key] = len(got.draft.causes)
        open_, answers = (" ".join(str(c.value) for row in book[n].iter_rows() for c in row) for n in ("Questions", "Your answers"))
        assert "there already" not in open_ and "all of this new work" not in open_
        assert f"{counts[key]} questions are open" in " ".join(str(r[0].value) for r in book["Read me first"].iter_rows())
        assert answers.count("Is all of this new work?") == 1
    assert counts["mixed"] == counts["new"]


def test_no_answer_and_all_new_make_no_such_doubt():
    for said in ({}, {"status||": "new"}, {"status||": "unknown"}):
        assert not [x for x in run(said=said).both[0].doubts if x.kind == "some_there"]
    assert "some_there" not in {q.id for q in run(said={"status||": "mixed"}).open}


def test_all_new_is_on_the_sheet_of_answers_and_not_on_the_sheet_of_questions(tmp_path):
    """Seen on real houses: the answer was held and the sheet still asked."""
    openpyxl = pytest.importorskip("openpyxl")
    from bim.draft import workbook
    _, got = through(tmp_path, {F: (d.upper(), tagged(1, 1.5))}, lambda q: {"choice": "new" if q["question"] == "status" else "unknown"})
    book = openpyxl.load_workbook(workbook.write(got.draft, "Drawn", tmp_path / "x.xlsx", got.notes))
    sheets = {ws.title: " ".join(str(c.value) for row in ws.iter_rows() for c in row) for ws in book}
    assert "all of this new work" not in sheets["Questions"] and "Is all of this new work? Yes, all new" in sheets["Your answers"].replace("None ", "")
    assert f"{len(got.draft.causes)} questions are open" in sheets["Read me first"]


# ---- what a run on a real house showed (31 Dec 2026) ----------------------------------------------------------------------

def test_an_answer_that_is_not_used_any_more_names_its_room():
    a = parted()
    a["questions"].append({"id": "Q2", "cause": "R4 is 18.00 m2 between its walls and 25.00 m2 printed: a wall that is none, or in the wrong place?", "elements": ["R4", "S", "P", "N"]})
    r = read(a)
    size, = (s.place for q in run(r).open if q.id == "reader" for s in q.spots)
    reply, = (x for x in draft_of(run(r, said={size: "no", f"joined|{G}|R1,R4": "one"})).replies if x.said == "No, something is wrong")
    assert reply.did == an.NEEDLESS and reply.about.endswith("(Study)") and "18.00 m2" in reply.about


PRINTED = "R{} is {:.2f} m2 between its walls and 30.00 m2 printed: a wall that is none, or in the wrong place?"


def in_two():
    """A bedroom of 27.00 m2 read as two, 12.00 and 15.00 m2, and 30.00 m2 printed for it by the name in the first."""
    a = d.upper()
    a["walls"]["P"] = {**d.wall(((4.5, 0), (4.5, 6.0)), ((4.6, 0), (4.6, 6.0))), "id": "P"}
    a["rooms"]["R1"] = d.room("RG1", ["Bedroom"], d.loop(((0, 0), "wall", "S", "b"), ((2, 0), "open", "G1", None), ((2, 6), "wall", "N", "b"), ((0, 6), "wall", "W", "b")), 12.0)
    a["rooms"]["R1"] |= {"printed_m2": 30.0, "outline_basis": "assumed"}
    a["rooms"]["R4"] = d.room("RG4", [], d.loop(((2, 0), "wall", "S", "b"), ((4.5, 0), "wall", "P", "a"), ((4.5, 6), "wall", "N", "b"), ((2, 6), "open", "G1", None)), 15.0)
    a["rooms"]["R2"] = d.room("RG2", ["Bathroom"], d.loop(((4.6, 0), "wall", "S", "b"), ((8, 0), "wall", "E", "b"), ((8, 6), "wall", "N", "b"), ((4.6, 6), "wall", "P", "b")), 20.4)
    a["names_read"] = [{"name": "Bedroom", "at": d.at(1.0, 3.0)}, {"name": "Bathroom", "at": d.at(6.5, 3.0)}]
    a["questions"] = [*asked("G1, an open line: where does it stand?", "RG1", "RG4"), {"id": "Q2", "cause": PRINTED.format(1, 12.0), "elements": ["R1", "S", "N", "W"]},
                      {"id": "Q3", "cause": "outline 12.00 m2, the sheet gives 30 m2 (printed: beside its name)", "elements": ["RG1"]}]
    return a


def replayed(tmp_path, first, floors=None):
    """A run whose saved answers are, in this order: they are one space, and "something is wrong" of the bedroom's size; then what it still asks, up to the draft."""
    job = Job(tmp_path, Fake(floors or {F: (in_two(), d.doors())}))
    job.look()
    saved, put = {}, []
    while set(saved) != {"joined", "reader"}:                 # each question as the run writes it, with nothing said but "I don't know"
        folder, = job.go().folders
        q = json.loads((folder / "question.json").read_text())
        saved |= {q["question"]: q} if q["question"] in ("joined", "reader") else {}
        job.say(folder, choice="unknown")
    shutil.rmtree(tmp_path / "gate3")
    for n, k in enumerate((first, *({"joined", "reader"} - {first})), 1):
        (folder := tmp_path / "gate3" / f"{n:02}").mkdir(parents=True)
        (folder / "question.json").write_text(json.dumps(saved[k]))
        job.say(folder, choice={"joined": "one", "reader": "no"}[k])
    while isinstance(got := job.go(), Stop):
        put.append(json.loads((got.folders[0] / "question.json").read_text()))
        job.say(got.folders[0], choice="unknown")
    return job, put, got


@pytest.mark.parametrize("first", ["joined", "reader"])
def test_an_answer_whose_room_another_answer_joined_is_told_with_its_name_and_settles_nothing(tmp_path, first):
    _, put, got = replayed(tmp_path, first)
    lost, = (x for x in got.draft.replies if x.said == "No, something is wrong" and "between its walls" in x.about)
    assert lost.did == an.NEEDLESS and lost.about.endswith("(Bedroom)") and not any("nothing asks it any more" in n for n in got.notes)
    size, = (q for q in put if q["question"] == "reader")     # the joined room beside the print is a new question, and is asked
    assert "27.00 m2" in size["says"][0] and "30.00 m2 printed" in size["says"][0]
    x, = (x for x in got.draft.lines if x.line.item == li.FLOOR and x.line.what == "Bedroom")
    assert x.line.quantity == pytest.approx(27.0) and x.state == "In doubt" and "something is wrong" not in x.how


def test_the_same_answers_in_another_order_give_the_same_draft(tmp_path):
    out = []
    for first in ("joined", "reader"):
        (home := tmp_path / first).mkdir()
        _, put, got = replayed(home, first)
        out.append((put, got.draft, sorted(got.notes)))
    assert out[0] == out[1]


def test_an_answer_to_a_floor_that_was_read_again_is_still_dropped_with_its_sentence(tmp_path):
    job, _, _ = replayed(tmp_path, "joined")
    gate = next(p for p in (tmp_path / "gate2").glob("*") if (p / "answer.json").exists())
    job.say(gate, says="another scale", scale=100)
    job.look()
    while isinstance(got := job.go(), Stop):
        job.say(got.folders[0], choice="unknown")
    assert any("not used, as its floor was read again" in n for n in got.notes) and an.NEEDLESS not in {x.did for x in got.draft.replies}


def test_the_same_answer_to_two_questions_stands_once_on_a_line_and_on_its_total():
    a = landing()
    a["questions"] += [{"id": f"Q{n}", "cause": c, "elements": ["RG1"]} for n, c in ((7, "outline 30.00 m2, the sheet gives 25 m2 (printed: beside its name)"), (8, "A flight of stairs is drawn across RG1: is it one room?"))]
    r = read(a)
    places = [s.place for q in run(r).open if q.id == "reader" for s in q.spots]
    now = run(r, said=dict.fromkeys(places, "yes"))
    assert len(places) == 3 and all(x.how.count("you said: yes, it looks right") <= 1 for x in now.lines)
    assert get(now.lines, G, li.FLOOR, "Landing").how.count("you said: yes, it looks right") == 1 and [x.said for x in draft_of(now).replies].count("Yes, it looks right") == 3
