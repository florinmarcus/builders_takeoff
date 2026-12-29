"""The draft take-off (design: architecture/design/draft.md): the list's own numbers, once each, by section, on houses drawn by code."""
from __future__ import annotations

import math
import random
from collections import Counter
from dataclasses import replace

import pytest

from bim.bimmodel import Source
from bim.draft import sections as se
from bim.draft import takeoff as dr
from bim.joblist import answers as an
from bim.joblist import asks as ak
from bim.joblist import by_eye as eye
from bim.joblist import doubts as db
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist import needs, nrm
from tests import joblist_house as d
from tests.test_joblist_answers import random_house, read, run
from tests.test_joblist_doubts import NO_WIDTH, F, G, ask, random_storey
from tests.test_joblist_no_wall import NO, across, nothing_left_of, with_false_wall

HIGH = eye.Height(2.4, Source("S-1", 1, "read by eye: ceiling height 2400"), (), False)


def drafted(held):
    got = li.lines(held, nrm.HOLES)
    return got, dr.draft(got, needs.not_measured(got, held.model.storeys) + needs.left_out(held), held.doubts)


def small(asks=()):
    out = [{"id": "K1", "wall": "S", "at": [2.0, -0.15], "hole": [1.0, 2.1], "mark": "X1"}]
    return h.hold([h.Reading(G, d.ground(), d.doors(d.door(1, "P", (5.05, 3.0)), outside=out), 50, "P-1", seen=(HIGH,)), h.Reading(F, d.upper(), d.doors(), 50, "P-2")], asks)


def all_door(a, n=9, long=1.0):
    """A stub of wall put into the storey, 150 mm thick and outside every room, with a door as wide and as high as itself: less its opening its area is 0, or for some lengths a speck."""
    a["walls"]["Z"] = {**d.wall(((3.0, -3.0), (3.0 + long, -3.0)), ((3.0, -2.85), (3.0 + long, -2.85))), "id": "Z"}
    return d.door(n, "Z", (3.0 + long / 2, -2.925), long, hole_h=[2.4, "schedule"], doubts=["its tag is not read"])


def nothing(x):
    """A line whose number would be printed as 0.00, or as less than nothing."""
    return not round(x.quantity, 2) > 0


def open_doubts(held, got):
    """Every doubt of the list that no answer settled: the job's, and those the lines alone carry."""
    return {x for x in (*held.doubts, *(y for z in got for y in (*z.doubts, *z.own))) if not x.settled}


def lost(held, got, draft):
    """The doubts of the list that stand nowhere in the draft, by storey and words."""
    line = {(x.line.storey, t) for x in draft.lines for t in (*x.doubts, *x.asked)}
    house = {t for st, t in line if st == li.HOUSE}
    job = {(x.storey, x.text) for x in draft.whole_job}
    return {(x.storey, x.text) for x in open_doubts(held, got) if (x.storey, x.text) not in line | job and x.text not in house
            and not any(n.storey in (x.storey, li.HOUSE) and x.text in n.why for n in draft.not_measured)}


def drawn_at_random(seed):
    """A house of one to three storeys with doors, some in doubt, lifts, lost rooms, heights and answers."""
    by, readings, names = random.Random(seed), [], []
    for st in (G, F, "Second floor")[:by.randint(1, 3)]:
        a, info, _ = random_storey(by)
        doors = []
        for p, q in ((p, q) for p in info for q in info if abs(p[3] + 0.1 - q[2]) < 1e-6):
            low, high = max(p[4], q[4]), min(p[5], q[5])
            if high - low > 1.2 and by.random() < 0.6:
                wall = next(n for n, w in a["walls"].items() if n[0] == "V" and w["face_a"][0][0] == p[3])
                doors.append(d.door(len(doors) + 1, wall, ((p[3] + q[2]) / 2, (low + high) / 2), doubts=["two tags"] * (by.random() < 0.3)))
        a["not_held"] = [{"id": "X", "what": "room", "rule": "x", "message": "It lies over another."}] * (by.random() < 0.2)
        stub = seed % 3 == 0 and not readings
        if stub:
            doors.append(all_door(a, len(doors) + 1, 1.0 if seed % 2 else 0.7))
        readings.append(h.Reading(st, a, d.doors(*doors), 50, "P-1", seen=(HIGH,) * (stub or by.random() < 0.5)))
        names += [(st, x[1]) for x in info]
    asks = [x for x in (ask(1, ak.SCALING, "yes"), ask(3, ak.APART, "apart", rooms=(by.choice(names),)), ask(5, ak.CEILING, "flat", rooms=(by.choice(names),))) if by.random() < 0.5]
    return h.hold(readings, ak.answered(asks, {str(x.number): by.choice(ak.CHOICES[x.kind]) for x in asks if by.random() < 0.6}))


def the_same_numbers(got, draft):
    """The mark: each line of the list with a quantity once, with its number and unit; so each item's sum. One that comes to nothing is once under "not measured"."""
    empty = [x for x in got if nothing(x)]
    assert [n.storey for n in draft.not_measured if "which is no quantity" in n.why] == [x.storey for x in empty]
    got = [x for x in got if not nothing(x)]
    assert Counter((x.key, x.quantity, x.unit) for x in got) == Counter((x.line.key, x.line.quantity, x.line.unit) for x in draft.lines)
    for item in {x.item for x in got}:
        assert math.fsum(x.quantity for x in got if x.item == item) == math.fsum(x.line.quantity for x in draft.lines if x.line.item == item)


# ---- the marks ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("seed", range(40))
def test_every_line_is_once_in_the_draft_and_no_doubt_is_lost_on_a_house_drawn_at_random(seed):
    held = drawn_at_random(seed)
    got, draft = drafted(held)
    assert got
    the_same_numbers(got, draft)
    assert len({x.ref for x in draft.lines}) == len(draft.lines)
    assert any(nothing(x) for x in got) == (seed % 3 == 0)      # some of the houses hold a line that comes to nothing
    assert lost(held, got, draft) == set()
    for x in draft.lines:
        assert (x.state in (dr.IN_DOUBT, dr.WAITS)) == bool(x.doubts), x.description


def the_whole_draft(work):
    """The draft of a list made with answers; every mark of this page holds on it."""
    held, got = work.both[0], work.lines
    draft = dr.draft(got, needs.not_measured(got, held.model.storeys) + needs.left_out(held), held.doubts)
    the_same_numbers(got, draft)
    assert len({x.key for x in got}) == len(got) and lost(held, got, draft) == set()
    return draft


def test_a_house_with_a_wall_said_to_be_none_gives_a_draft_with_every_line_once():
    """W1.327. The false wall is in no line, the room it cut is one line of 5.0 x 6.0 m, and "not measured" says that it was left out."""
    reading = read(across(), d.doors(d.door(1, "P", (5.05, 1.0))), seen=(HIGH,))
    was, now = the_whole_draft(run(reading)), the_whole_draft(run(reading, said=NO))
    landing, = [x for x in now.lines if x.line.item == li.FLOOR and x.line.what == "Landing"]
    assert landing.line.quantity == pytest.approx(30.0) and "no wall" in landing.how and landing.ref.startswith("28.")
    assert "Room with no name read" in {x.line.what for x in was.lines} and "Room with no name read" not in {x.line.what for x in now.lines}
    assert sum(x.line.quantity for x in was.lines if x.line.item == li.INSIDE_WALL) == pytest.approx(sum(x.line.quantity for x in now.lines if x.line.item == li.INSIDE_WALL) + 5.0)
    assert [x.name for x in now.not_measured if "wall left out" in x.name] == ["A wall left out by your answer"]


@pytest.mark.parametrize("seed", range(20))
def test_every_line_is_once_in_the_draft_after_a_wall_said_to_be_none_on_a_house_drawn_at_random(seed):
    by, a = random.Random(seed), None
    while a is None:                                          # until a house has a room long enough for the false wall
        pair, asks = random_house(by)
        seat = by.getrandbits(32)
        a, b = (with_false_wall(x[0].answers, random.Random(seat)) for x in pair)
    pair[0][0], pair[1][0] = replace(pair[0][0], answers=a), replace(pair[1][0], answers=b)
    work = an.work(pair, asks, (), NO)
    draft = the_whole_draft(work)
    assert nothing_left_of(work)
    assert "A wall left out by your answer" in {x.name for x in draft.not_measured}


def test_a_line_without_a_source_a_measure_or_a_basis_is_refused():
    got, _ = drafted(small())
    known = next(x for x in got if x.basis is not li.Basis.ASSUMED and not x.doubts)
    for bad in ({"sources": ()}, {"sources": (Source(" ", 1, "x"),)}, {"sources": (Source("P-1", 0, "x"),)}, {"how": " "}, {"known": li.Basis.MISSING}):
        with pytest.raises(dr.NoSource, match=known.item.split(",")[0]):
            dr.draft([replace(known, **bad)], ())


def test_the_doubts_of_a_line_that_comes_to_nothing_stand_beside_it_also_one_that_waits_for_an_answer():
    a = d.ground()
    held = h.hold([h.Reading(G, a, d.doors(all_door(a)), 50, "P-1", seen=(HIGH,))], [ask(1, ak.SCALING, "yes")])
    got, draft = drafted(held)
    line, = [x for x in got if not x.quantity > 0]
    assert (line.item, line.quantity) == (li.WALL_NET, 0.0) and line.waits == (1,)
    entry, = [x for x in draft.not_measured if "no quantity" in x.why]
    assert all(x.text in entry.why for x in line.doubts) and "Question 1?" in entry.why
    assert lost(held, got, draft) == set()


@pytest.mark.parametrize("number", [0.0, -1.0])
@pytest.mark.parametrize("on", ["doubts", "own"])
def test_a_doubt_that_only_a_line_come_to_nothing_or_a_total_carries_is_not_lost(number, on):
    held = small()
    got, _ = drafted(held)
    one = db.Doubt("ask apart", G, "Only here?", waits=7)
    n = next(i for i, x in enumerate(got) if x.item == li.FLOOR and x.storey == G and (x.what == li.TOTAL) == (on == "own"))
    more = {"doubts": (*got[n].doubts, one)} | ({"own": (*got[n].own, one)} if on == "own" else {})
    got[n] = replace(got[n], quantity=number, **more)
    draft = dr.draft(got, (), held.doubts)
    assert "Only here?" in next(x.why for x in draft.not_measured) and lost(held, got, draft) == set()


def test_a_doubt_a_total_alone_carries_and_does_not_say_as_its_own_is_said_of_the_job():
    held = small()
    got, _ = drafted(held)
    n = next(i for i, x in enumerate(got) if x.item == li.FLOOR and x.what == li.TOTAL)
    got[n] = replace(got[n], doubts=(*got[n].doubts, db.Doubt("ask apart", G, "Only here?", waits=7)))
    draft = dr.draft(got, (), held.doubts)
    assert "Only here?" in {x.text for x in draft.whole_job} and lost(held, got, draft) == set()


@pytest.mark.parametrize("number", [0.0, -1.0, float("nan")])
def test_a_line_that_comes_to_nothing_is_not_measured_and_no_zero(number):
    got, _ = drafted(small())
    draft = dr.draft([replace(got[0], quantity=number), *got[1:]], ())
    assert len(draft.lines) == len(got) - 1 and all(x.line.quantity > 0 for x in draft.lines)
    one, = draft.not_measured
    assert "no quantity" in one.why and got[0].what in one.name and one.storey == got[0].storey and "P-1, page 1" in one.where


@pytest.mark.parametrize("long", [0.7, 0.83, 1.06])
def test_a_wall_all_door_is_no_line_of_0_also_when_the_sum_leaves_a_speck(long):
    a = d.ground()
    held = h.hold([h.Reading(G, a, d.doors(all_door(a, long=long)), 50, "P-1", seen=(HIGH,))])
    got, draft = drafted(held)
    line, = [x for x in got if x.item == li.WALL_NET and nothing(x)]
    assert 0 < line.quantity < 1e-12                          # what is left of 2.4 x its length less the same
    the_same_numbers(got, draft)
    assert lost(held, got, draft) == set()


@pytest.mark.parametrize(("number", "kept"), [(0.004, False), (0.006, True)])
def test_a_number_too_small_to_print_is_not_measured(number, kept):
    got, _ = drafted(small())
    draft = dr.draft([replace(got[0], quantity=number), *got[1:]], ())
    assert (number in [x.line.quantity for x in draft.lines]) == kept == (not draft.not_measured)


# ---- the sections -----------------------------------------------------------------------------------------------

def test_the_groups_stand_in_the_order_of_the_sections_and_the_unsettled_last():
    _, draft = drafted(small())
    assert [g.section for g in draft.groups] == [24, 28, None]
    assert {x.line.item for x in draft.groups[0].lines} == {li.INSIDE_DOOR, li.OUTSIDE_DOOR}
    assert list(dict.fromkeys(x.line.item for x in draft.groups[1].lines)) == [li.FLOOR, li.DOORWAY, li.ROOM_WALLS]      # the floor's two lines stand together
    assert draft.groups[-1].title == "Section not settled" and [x.ref for x in draft.groups[0].lines] == ["24.1", "24.2"]


def test_the_table_knows_every_item_of_the_list_and_says_why_one_is_not_settled():
    assert set(se.ITEMS) == {*db.ROOM, *db.A_DOOR, *db.WALLS, *db.AREAS}
    assert all(x.section in se.NAMES if x.section else x.note for x in se.ITEMS.values())


def test_the_floor_in_the_doorways_stands_with_the_floors_and_is_in_no_total():
    """W1.327. One door, 0.9 m of hole in a wall 0.1 m thick: 0.09 m2."""
    _, draft = drafted(small())
    line, = [x for x in draft.lines if x.line.item == li.DOORWAY]
    assert line.ref.startswith("28.") and line.line.quantity == pytest.approx(0.9 * 0.1) and not line.is_total
    assert "no total" in line.how and "no total" in se.ITEMS[li.DOORWAY].note and line.sheets == ("P-1, page 1",)
    floors = [x for x in draft.lines if x.line.item == li.FLOOR]
    house = next(x for x in floors if x.line.storey == li.HOUSE)
    assert house.line.quantity == pytest.approx(sum(x.line.quantity for x in floors if not x.is_total))


def test_an_item_the_table_does_not_know_is_shown_and_not_forced():
    got, _ = drafted(small())
    draft = dr.draft([*got, replace(got[0], item="Roof covering")], ())
    last = draft.groups[-1]
    assert last.section is None and last.lines[-1].line.item == "Roof covering" and "no section" in last.items[-1][0].note


# ---- the words ---------------------------------------------------------------------------------------------------

def test_a_line_says_how_where_and_what_is_in_doubt():
    _, draft = drafted(small([ask(3, ak.APART, "apart", rooms=((G, "Garage"),))]))
    of = {(x.line.storey, x.line.item, x.line.what): x for x in draft.lines}
    door = next(x for x in draft.lines if x.line.item == li.INSIDE_DOOR)
    assert (door.how, door.sheets, door.state, door.doubts) == ("Counted: D1.", ("P-1, page 1",), dr.NO_DOUBT, ())
    garage = of[G, li.FLOOR, "Garage"]
    assert garage.state == dr.WAITS and garage.doubts == ("Question 3?",) and garage.description.endswith("Garage (listed apart, in no total)")
    walls = of[G, li.ROOM_WALLS, li.TOTAL]
    assert walls.sheets == ("P-1, page 1", "S-1, page 1 (read by eye: ceiling height 2400)") and walls.description.endswith("total of the storey")
    assert walls.state == dr.IN_DOUBT and walls.doubts == ("The doubts on the lines of its rooms or storeys reach it too.",)
    assert of[li.HOUSE, li.FLOOR, li.TOTAL].description.endswith("total of the whole house")


def test_each_way_a_number_is_known_has_its_own_words():
    got, _ = drafted(small())
    plain = next(x for x in got if x.item == li.FLOOR and x.what == "Garage" and not x.doubts)
    answered = db.Doubt("side", G, "What stands there?", settled=True)
    waits = db.Doubt("ask apart", G, "Question 3?", waits=3)
    cases = (({}, dr.NO_DOUBT), ({"known": li.Basis.SCHEDULE}, dr.NO_DOUBT), ({"known": li.Basis.BY_EYE}, dr.BY_EYE), ({"known": li.Basis.SAID}, dr.SAID), ({"doubts": (answered,)}, dr.SAID),
             ({"known": li.Basis.BY_EYE, "doubts": (answered,)}, dr.BY_EYE), ({"known": li.Basis.BY_EYE, "doubts": (waits,)}, dr.WAITS), ({"doubts": (replace(answered, settled=False), waits)}, dr.IN_DOUBT))
    for change, state in cases:
        one, = dr.draft([replace(plain, **change)], ()).lines
        assert one.state == state, change


def test_not_measured_goes_by_money_and_names_every_need():
    assert set(dr.MONEY) == {n.name for n in needs.NEEDS} and len(set(dr.MONEY)) == len(dr.MONEY)
    held = h.hold([h.Reading(G, d.ground(), d.doors(NO_WIDTH), 50, "P-1")])
    names = [x.name for x in drafted(held)[1].not_measured]
    assert names[0] == dr.MONEY[0] and names.index("Roof: covering, timbers, gutters, downpipes") < names.index("Stairs, balustrades, lift") < names.index("Skirting: Garage")


def test_the_list_does_not_know_the_draft():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1] / "bim"
    assert not [p for part in ("bimmodel", "joblist") for p in (root / part).glob("*.py") if "bim.draft" in p.read_text(encoding="utf-8")]


# ---- the workbook --------------------------------------------------------------------------------------------------

def rows(sheet, first=4):
    return [r for r in sheet.iter_rows(min_row=first, values_only=True) if r[1] is not None]


def test_the_workbook_holds_every_line_every_gap_and_every_question(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    from bim.draft.workbook import write
    got, draft = drafted(small())
    book = openpyxl.load_workbook(write(draft, "Drawn", tmp_path / "x.xlsx", ["The scale was not checked."]))
    assert book.sheetnames == ["Read me first", "Draft take-off", "Not measured", "Asked of the job"]
    assert "The scale was not checked." in [r[0] for r in book["Read me first"].iter_rows(values_only=True)]
    lines = rows(book["Draft take-off"])
    assert [(r[0], r[1], r[2], r[4], r[5], r[7]) for r in lines] == [(x.ref, x.line.storey, x.description, x.line.unit, x.how, x.state) for x in draft.lines]
    assert len(lines) == len(got) and [r[3] for r in lines] == pytest.approx([x.line.quantity for x in draft.lines], rel=1e-14)      # a workbook keeps 16 digits
    assert all(t in r[8] for r, x in zip(lines, draft.lines, strict=True) for t in (*x.doubts, *x.asked)) and all(r[6] for r in lines)
    assert [r[0] for r in rows(book["Not measured"])] == [x.name for x in draft.not_measured]
    asked = rows(book["Asked of the job"])
    assert {r[1] for r in asked} == {x.text for x in draft.whole_job} and len(asked) == len({r[1] for r in asked}) and f"{G}, {F}" in {r[0] for r in asked}
    assert {r[2] for r in asked if r[1] in (db.text("status"), db.text("finish"))} == {"You"}
    assert {r[1] for r in rows(book["Not measured"])} >= {"Whole house"}
    heads = [r[0] for r in book["Draft take-off"].iter_rows(min_row=4, values_only=True) if r[1] is None]
    assert [x for x in heads if x.startswith(("NRM 2", "Section"))] == [g.title for g in draft.groups]
    assert "NOBODY HAS CHECKED" in book["Draft take-off"]["A2"].value


def test_no_row_is_higher_than_a_workbook_can_hold(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    from bim.draft.workbook import write
    got, draft = drafted(small())
    many = "\n".join(f"Doubt {n}" for n in range(60))
    long = replace(draft, not_measured=(needs.NotMeasured("Roof", None, many, "The plan."),), whole_job=(db.Doubt("reader", G, many),))
    book = openpyxl.load_workbook(write(long, "Drawn", tmp_path / "x.xlsx", [many]))
    assert max(r.height or 0 for s in book for r in s.row_dimensions.values()) == 409


def test_a_name_off_a_drawing_is_never_a_formula(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    from bim.draft.workbook import write
    a = d.ground()
    a["rooms"]["R3"]["names"] = ["=1+1\x07"]
    _, draft = drafted(h.hold([h.Reading("=G", a, d.doors(), 50, "=P")]))
    sheet = openpyxl.load_workbook(write(draft, "=job", tmp_path / "x.xlsx"))["Draft take-off"]
    assert "f" not in {c.data_type for r in sheet.iter_rows() for c in r} and any("=1+1" in str(c.value) for r in sheet.iter_rows() for c in r)


def test_the_one_command_gives_the_draft_of_the_list_it_saves(tmp_path):
    pytest.importorskip("pymupdf")
    pytest.importorskip("numpy")
    import json
    from pathlib import Path

    from tests.test_joblist import drawn_house
    house, setting, saved = drawn_house(tmp_path)
    draft = house.main(Path(saved("house.json", setting)), tmp_path / "out")
    got = json.loads((tmp_path / "out" / "list.json").read_text())
    assert Counter((x["storey"], x["item"], x["what"], x["quantity"], x["unit"]) for x in got["lines"]) == Counter((x.line.storey, x.line.item, x.line.what, x.line.quantity, x.line.unit) for x in draft.lines)
    assert {x["name"] for x in got["not_measured"]} == {x.name for x in draft.not_measured}
    assert all(any(t in y.text for y in draft.whole_job) or any(t in (*y.doubts, *y.asked) for y in draft.lines) for q in got["questions"] for t in q["says"] if "" in q["answers"])
