"""The draft take-off (design: architecture/design/draft.md): the list's own numbers, once each, by section, on houses drawn by code."""
from __future__ import annotations

import math
import random
import re
from collections import Counter
from dataclasses import replace

import pytest

from bim.bimmodel import Source
from bim.draft import causes as ca
from bim.draft import sections as se
from bim.draft import takeoff as dr
from bim.joblist import answers as an
from bim.joblist import asks as ak
from bim.joblist import by_eye as eye
from bim.joblist import doubts as db
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist import needs, nrm
from bim.joblist import questions as qs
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


def expanded(refs):
    """The refs of a question, its runs written out."""
    out = set()
    for part in refs.replace("\n", " ").split(", ") if refs else []:
        a, _, b = part.partition(" to ")
        stem, n = a.rsplit(".", 1) if "." in a else (a, "")
        out |= {f"{stem}.{k}" for k in range(int(n), int(b.rsplit(".", 1)[1]) + 1)} if b else {a}
    return out


def sheet_rows(book, name):
    """The rows of a sheet by their first cell; a row that goes on in the next is one again."""
    out, last = {}, None
    for r in book[name].iter_rows(min_row=4, values_only=True):
        if str(r[0]).endswith(" goes on"):
            out[last] = [f"{a}\n{b}" if a and b else a if b is None else b for a, b in zip(out[last], [None, *r[1:]], strict=True)]
        elif r[1] is not None:
            last, out[r[0]] = r[0], list(r)
    return out


def read_back(draft, tmp_path, notes=()):
    openpyxl = pytest.importorskip("openpyxl")
    from bim.draft.workbook import write
    return openpyxl.load_workbook(write(draft, "Drawn", tmp_path / "x.xlsx", notes))


def flat(text):
    return " ".join(str(text or "").split())


def lost(held, got, draft, book):
    """The doubts a person cannot get from their line to their question, or from the question back to the line, in the workbook read back. By words: a question has the doubt's own words in full,
    or those of its kind and the line has all that is special to this one (each number, each text in quotes, a door's fault)."""
    lines, entries, asked = (sheet_rows(book, x) for x in ("Draft take-off", "Not measured", "Questions"))
    on = {x.line.key: lines[x.ref] for x in draft.lines}
    questions, out = [(flat(q[1]), expanded(q[7]) | expanded(q[8]), str(q[0])) for q in asked.values()], set()

    def there(d, row, cell):
        """Whether the row names the question of the doubt, which names the row."""
        words = flat(d.text).removeprefix("Our second reading only: ")
        words, special = re.sub(r" \(Number \d+ like this\.\)$", "", words), [*re.findall(r'"[^"]*"|\d+(?:\.\d+)?', words), *([words.partition(": ")[2].rstrip(".")] if d.asks in ("door", "way") else [])]
        for text, refs, name in questions:
            case = next((m[1] for m in re.finditer(rf"({name}\.\d+) ([^:]*): (.*?)(?=\s{name}\.\d+ |$)", text) if m[2].split(",")[0] == d.storey and (words in m[3] or words.endswith(m[3].split(" (")[0].strip()))), None)
            here = (named_there(case, cell) if case else f"{name}: " in cell) or any(in_run(name, m) for m in re.findall(r"storeys: ([^\n]*?)\.(?:\s|$)", cell))
            if (case or words in text) and (row is None or (row in refs and here)):
                return True
            if text.startswith(qs.ASKED.get(d.asks, (" ",))[0]) and all(x in (cell if row else text) for x in special) and (row is None or (row in refs and here)):
                return True
        return False
    for x in got:
        for d in dict.fromkeys(d for d in (x.own if x.what == li.TOTAL else x.doubts) if not d.settled):
            row = on.get(x.key) or next(r for r in entries.values() if "no quantity" in str(r[3]) and r[2] == x.storey and (x.what in r[1] or x.what == li.TOTAL and "total of" in r[1]))
            if not there(d, row[0], flat(row[8] if x.key in on else row[3])):
                out.add((x.storey, x.item, x.what, d.text))
    carried = {d for x in got for d in (x.own if x.what == li.TOTAL else x.doubts)}
    return out | {("", "", "", d.text) for d in open_doubts(held, got) - carried if not there(d, None, "")}


def named_there(case, cell):
    """Whether a case, Q6.3, is among those the cell names, also inside a run."""
    return any(case in expanded(m) for m in re.findall(r"((?:Q\d+\.\d+(?: to |, )?)+): ", cell))


def in_run(name, runs):
    n = int(name[1:])
    return any(int(a) <= n <= int(b or a) for a, b in re.findall(r"Q(\d+)(?: to Q(\d+))?", runs))


def told_once(draft, book):
    """Each question's full words stand in one cell of the workbook, on the sheet of questions. One question may begin with the words of another."""
    asked = [flat(r[1]) for r in sheet_rows(book, "Questions").values()]
    others = [flat(c.value) for sheet in book if sheet.title != "Questions" for r in sheet.iter_rows() for c in r if isinstance(c.value, str)]
    return asked == [flat(x.text) for x in draft.causes] and len(set(asked)) == len(asked) and not any(x.text and flat(x.text) in y for x in draft.causes for y in others)


LONG = "Principal bedroom suite with dressing area, bay window and study corner"


def big_house():
    """Three storeys of 14 rooms, each with a long name and a door in doubt, read twice and apart; on every sheet a note not to scale. Nothing on it is measured by hand."""
    def storey(st, by):
        walls = {"S": d.wall(((-0.3, -0.3), (28.3, -0.3)), ((0, 0), (28.0, 0)), True), "E": d.wall(((28.3, -0.3), (28.3, 8.4)), ((28.0, 0), (28.0, 8.1)), True),
                 "N": d.wall(((28.3, 8.4), (-0.3, 8.4)), ((28.0, 8.1), (0, 8.1)), True), "W": d.wall(((-0.3, 8.4), (-0.3, -0.3)), ((0, 8.1), (0, 0)), True)}
        rooms, names, doors = {}, [], []
        for c in range(7):
            x0, x1 = 4.0 * c + (0.1 if c else 0), 4.0 * (c + 1)
            west, east = f"V{c - 1}" if c else "W", f"V{c}" if c < 6 else "E"
            if c < 6:
                walls[east] = d.wall(((x1, 0), (x1, 8.1)), ((x1 + 0.1, 0), (x1 + 0.1, 8.1)))
            walls[f"H{c}"] = d.wall(((x0, 4.0 - by), (x1, 4.0 - by)), ((x0, 4.1 - by), (x1, 4.1 - by)))
            for n, (y0, y1, low, high) in enumerate(((0, 4.0 - by, "S", f"H{c}"), (4.1 - by, 8.1, f"H{c}", "N"))):
                name, i = f"{LONG} {c + 1}{'ab'[n]} on the {st.lower()}", f"R{2 * c + n + 1}"
                rooms[i] = d.room(f"RG{2 * c + n + 1}", [name], d.loop(((x0, y0), "wall", low, "b"), ((x1, y0), "wall", east, "b" if c == 6 else "a"), ((x1, y1), "wall", high, "b" if n else "a"),
                                                                       ((x0, y1), "wall", west, "b")), (x1 - x0) * (y1 - y0), "corridor" if c == 3 else "room")
                names.append((name, ((x0 + x1) / 2, (y0 + y1) / 2)))
                if c < 6:
                    doors.append(d.door(len(doors) + 1, east, (x1 + 0.05, (y0 + y1) / 2), 0.8 + 0.01 * len(doors), doubts=[f"its tag stands {c + 1}{n} mm from another door's, and either may be meant"]))
        a = d.storey(walls, rooms, names)
        a["not_held"] = [{"id": f"X{k}", "what": "room", "rule": "x", "message": f"It lies over another room, number {k}, so it could not be put in."} for k in range(12)]
        a["unsure_texts"] = [{"text": t, "box": [*d.at(4 * c + 1, 2.1), *d.at(4 * c + 1.2, 2)]} for c, t in enumerate(("Lift", "Void", "Stair", "Store", "Lift", "Void", "Plant"))]
        return h.Reading(st, a, d.doors(*doors), 50, "P-1", seen=(HIGH,))
    storeys = G, F, "Second floor"
    one, two = ([storey(st, by) for st in storeys] for by in (0, 0.2))
    w = an.work((one, two), (ask(3, ak.APART, "apart", rooms=tuple((st, f"{LONG} {c}a on the {st.lower()}") for st in storeys for c in range(1, 8))),))
    return w.both[0], w.lines, dr.draft(w.lines, needs.not_measured(w.lines, storeys) + needs.left_out(w.both[0]), w.both[0].doubts)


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
    asks = [x for x in (ask(1, ak.SKIRTING, "all", rooms=(names[0],)), ask(3, ak.APART, "apart", rooms=(by.choice(names),)), ask(5, ak.CEILING, "flat", rooms=(by.choice(names),))) if by.random() < 0.5]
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
def test_every_line_is_once_in_the_draft_and_no_doubt_is_lost_on_a_house_drawn_at_random(seed, tmp_path):
    held = drawn_at_random(seed)
    got, draft = drafted(held)
    assert got
    the_same_numbers(got, draft)
    assert len({x.ref for x in draft.lines}) == len(draft.lines)
    assert any(nothing(x) for x in got) == (seed % 3 == 0)      # some of the houses hold a line that comes to nothing
    book = read_back(draft, tmp_path)
    assert lost(held, got, draft, book) == set()
    assert told_once(draft, book)
    for x in draft.lines:
        assert (x.state in (dr.IN_DOUBT, dr.WAITS)) == any(y.moves(x.line.item) for y in x.line.doubts) == any(x.ref in c.refs for c in draft.causes), x.description


def the_whole_draft(work, tmp_path):
    """The draft of a list made with answers; every mark of this page holds on it."""
    held, got = work.both[0], work.lines
    draft = dr.draft(got, needs.not_measured(got, held.model.storeys) + needs.left_out(held), held.doubts)
    the_same_numbers(got, draft)
    book = read_back(draft, tmp_path)
    assert len({x.key for x in got}) == len(got) and lost(held, got, draft, book) == set() and told_once(draft, book)
    return draft


def test_a_house_with_a_wall_said_to_be_none_gives_a_draft_with_every_line_once(tmp_path):
    """W1.327. The false wall is in no line, the room it cut is one line of 5.0 x 6.0 m, and "not measured" says that it was left out."""
    reading = read(across(), d.doors(d.door(1, "P", (5.05, 1.0))), seen=(HIGH,))
    was, now = the_whole_draft(run(reading), tmp_path), the_whole_draft(run(reading, said=NO), tmp_path)
    landing, = [x for x in now.lines if x.line.item == li.FLOOR and x.line.what == "Landing"]
    assert landing.line.quantity == pytest.approx(30.0) and "no wall" in landing.how and landing.ref.startswith("28.")
    assert "Room with no name read" in {x.line.what for x in was.lines} and "Room with no name read" not in {x.line.what for x in now.lines}
    assert sum(x.line.quantity for x in was.lines if x.line.item == li.INSIDE_WALL) == pytest.approx(sum(x.line.quantity for x in now.lines if x.line.item == li.INSIDE_WALL) + 5.0)
    assert [x.name for x in now.not_measured if "wall left out" in x.name] == ["A wall left out by your answer"]


@pytest.mark.parametrize("seed", range(20))
def test_every_line_is_once_in_the_draft_after_a_wall_said_to_be_none_on_a_house_drawn_at_random(seed, tmp_path):
    by, a = random.Random(seed), None
    while a is None:                                          # until a house has a room long enough for the false wall
        pair, asks = random_house(by)
        seat = by.getrandbits(32)
        a, b = (with_false_wall(x[0].answers, random.Random(seat)) for x in pair)
    pair[0][0], pair[1][0] = replace(pair[0][0], answers=a), replace(pair[1][0], answers=b)
    work = an.work(pair, asks, (), NO)
    draft = the_whole_draft(work, tmp_path)
    assert nothing_left_of(work)
    assert "A wall left out by your answer" in {x.name for x in draft.not_measured}


def test_a_line_without_a_source_a_measure_or_a_basis_is_refused():
    got, _ = drafted(small())
    known = next(x for x in got if x.basis is not li.Basis.ASSUMED and not x.doubts)
    for bad in ({"sources": ()}, {"sources": (Source(" ", 1, "x"),)}, {"sources": (Source("P-1", 0, "x"),)}, {"how": " "}, {"known": li.Basis.MISSING}):
        with pytest.raises(dr.NoSource, match=known.item.split(",")[0]):
            dr.draft([replace(known, **bad)], ())


def test_the_doubts_of_a_line_that_comes_to_nothing_stand_beside_it(tmp_path):
    a = d.ground()
    held = h.hold([h.Reading(G, a, d.doors(all_door(a)), 50, "P-1", seen=(HIGH,))])
    got, draft = drafted(held)
    line, = [x for x in got if not x.quantity > 0]
    assert (line.item, line.quantity) == (li.WALL_NET, 0.0) and line.doubts
    entry, = [x for x in draft.not_measured if "no quantity" in x.why]
    assert {c.text for c in draft.causes if entry.ref in c.named} >= {db.text("wall_head"), db.text("type")} and any(x.endswith("a door to check: its tag is not read.") for x in entry.words)
    assert lost(held, got, draft, read_back(draft, tmp_path)) == set()


@pytest.mark.parametrize("number", [0.0, -1.0])
@pytest.mark.parametrize("on", ["doubts", "own"])
def test_a_doubt_that_only_a_line_come_to_nothing_or_a_total_carries_is_not_lost(number, on, tmp_path):
    held = small()
    got, _ = drafted(held)
    one = db.Doubt("ask apart", G, "Only here?", waits=7)
    n = next(i for i, x in enumerate(got) if x.item == li.FLOOR and x.storey == G and (x.what == li.TOTAL) == (on == "own"))
    more = {"doubts": (*got[n].doubts, one)} | ({"own": (*got[n].own, one)} if on == "own" else {})
    got[n] = replace(got[n], quantity=number, **more)
    draft = dr.draft(got, (), held.doubts)
    only, = [x for x in draft.causes if x.text == "Only here?"]
    assert only.named == (draft.not_measured[0].ref,) and lost(held, got, draft, read_back(draft, tmp_path)) == set()


def test_a_doubt_a_total_alone_carries_and_does_not_say_as_its_own_is_found_from_its_question(tmp_path):
    held = small()
    got, _ = drafted(held)
    n = next(i for i, x in enumerate(got) if x.item == li.FLOOR and x.what == li.TOTAL)
    got[n] = replace(got[n], doubts=(*got[n].doubts, db.Doubt("ask apart", G, "Only here?", waits=7)))
    draft = dr.draft(got, (), held.doubts)
    only, = [x for x in draft.causes if x.text == "Only here?"]
    total = next(x for x in draft.lines if x.ref == only.refs[0])
    assert total.is_total and any(only.name in x for x in total.words) and lost(held, got, draft, read_back(draft, tmp_path)) == set()


@pytest.mark.parametrize("number", [0.0, -1.0, float("nan")])
def test_a_line_that_comes_to_nothing_is_not_measured_and_no_zero(number):
    got, _ = drafted(small())
    draft = dr.draft([replace(got[0], quantity=number), *got[1:]], ())
    assert len(draft.lines) == len(got) - 1 and all(x.line.quantity > 0 for x in draft.lines)
    one, = draft.not_measured
    assert "no quantity" in one.why and got[0].what in one.name and one.storey == got[0].storey and "P-1, page 1" in one.where


@pytest.mark.parametrize("long", [0.7, 0.83, 1.06])
def test_a_wall_all_door_is_no_line_of_0_also_when_the_sum_leaves_a_speck(long, tmp_path):
    a = d.ground()
    held = h.hold([h.Reading(G, a, d.doors(all_door(a, long=long)), 50, "P-1", seen=(HIGH,))])
    got, draft = drafted(held)
    line, = [x for x in got if x.item == li.WALL_NET and nothing(x)]
    assert 0 < line.quantity < 1e-12                          # what is left of 2.4 x its length less the same
    the_same_numbers(got, draft)
    assert lost(held, got, draft, read_back(draft, tmp_path)) == set()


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
    assert set(se.ITEMS) == {*db.ROOM, *db.A_DOOR, db.WINDOW, *db.WALLS, *db.AREAS, *db.PART_OF}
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
    number = {x.short: x.name for x in draft.causes}
    assert (door.how, door.sheets, door.state, door.words) == ("Counted: D1.", ("P-1, page 1",), dr.NO_DOUBT, ())
    garage, asked = of[G, li.FLOOR, "Garage"], number["whether this room counts"]
    assert garage.state == dr.WAITS and garage.words == (f"{asked}: whether this room counts.",) and garage.description.endswith("Garage (listed apart, in no total)")
    total = of[G, li.FLOOR, li.TOTAL]
    assert f"{asked}: all of it waits" not in total.how and f"{asked}: waits, listed apart" in total.how and "question 3" not in total.how      # one numbering, not the list's beside it
    walls = of[G, li.ROOM_WALLS, li.TOTAL]
    assert walls.sheets == ("P-1, page 1", "S-1, page 1 (read by eye: ceiling height 2400)") and walls.description.endswith("total of the storey")
    assert walls.state == dr.IN_DOUBT and all(x.startswith("By the lines of its rooms or storeys: Q") for x in walls.words)
    assert of[li.HOUSE, li.FLOOR, li.TOTAL].description.endswith("total of the whole house") and of[li.HOUSE, li.FLOOR, li.TOTAL].storey == li.HOUSE


def test_an_answered_question_keeps_no_number_of_the_draft():
    held = small(ak.answered([ask(3, ak.SKIRTING, "all", rooms=((G, "Garage"),))], {"3": "not wet"}))
    gone, = [x for x in drafted(held)[1].not_measured if x.name == "Skirting: Garage"]
    assert gone.why == "Left out by the answer to an earlier question (3)."


# ---- the questions -----------------------------------------------------------------------------------------------

def made(*lines):
    """Lines of the list with these doubts and no others: (item, what, number, unit, doubts, a total's own)."""
    src = (Source("P-1", 1, "x"),)
    return dr.draft([li.Line(st, item, what, n, unit, li.Basis.CALCULATED, (), src, "measured", None if what == li.TOTAL else what, doubts=tuple(ds), own=tuple(own)) for st, item, what, n, unit, ds, own in lines], ())


FLAT, SIDE, KIND = db.Doubt("ceiling", G, db.text("ceiling")), db.Doubt("side", G, db.text("side")), db.Doubt("type", G, db.text("type"))


def test_a_question_says_what_hangs_on_it_and_the_biggest_comes_first():
    draft = made((G, li.CEILING, "A", 10.0, "m2", [FLAT, SIDE], []), (G, li.CEILING, "B", 30.0, "m2", [FLAT], []), (G, li.CEILING, li.TOTAL, 40.0, "m2", [FLAT, SIDE], []),
                 (G, li.PERIMETER, "A", 5.0, "m", [SIDE], []), (G, li.PERIMETER, "B", 45.0, "m", [], []), (G, li.INSIDE_WALL, "thin", 7.0, "m", [KIND], []))
    flat_, side, kind = draft.causes
    assert (flat_.text, flat_.refs, flat_.alone, flat_.amount) == (FLAT.text, ("X.1", "X.2", "X.3"), 1, {"m2": 40.0})      # the total is not added to its rooms
    assert (side.text, len(side.refs), side.alone, side.amount) == (SIDE.text, 3, 1, {"m2": 10.0, "m": 5.0})
    assert (kind.text, kind.refs, kind.amount, len(kind.named)) == (KIND.text, (), {}, 1)
    total = next(x for x in draft.lines if x.is_total)
    assert total.words == ("By the lines of its rooms or storeys: Q1, Q2.",)


@pytest.mark.parametrize(("own_of", "much"), [(G, 40.0 + 7.0), (li.HOUSE, 90.0)])
def test_a_total_with_the_question_as_its_own_stands_for_all_its_lines(own_of, much):
    gone = db.Doubt("room_lost", G, "A room was lost.")
    lines = [(G, li.FLOOR, "A", 10.0, "m2", [gone], []), (G, li.FLOOR, "B", 30.0, "m2", [], []), (F, li.FLOOR, "C", 7.0, "m2", [gone], []), (F, li.FLOOR, "D", 43.0, "m2", [], [])]
    totals = [(st, li.FLOOR, li.TOTAL, n, "m2", [gone], [gone] if st == own_of else []) for st, n in ((G, 40.0), (F, 50.0), (li.HOUSE, 90.0))]
    one, = made(*lines, *totals).causes
    assert one.amount == {"m2": much}


def test_every_kind_of_doubt_has_its_few_words_and_all_that_a_case_adds_is_in_them():
    assert set(ca.SHORT) == set(db.KINDS)
    for kind in ca.EACH:
        n = db.KINDS[kind].text.count("{}")
        assert kind in qs.ASKED and {f"{{{k}}}" for k in range(n)} == set(re.findall(r"\{\d\}", ca.SHORT[kind])), kind
        d_ = db.Doubt(kind, G, db.text(kind, *(f"case {k}" for k in range(n))))
        assert all(f"case {k}" in ca.short(d_) for k in range(n)) and ca.key(d_) == ca.key(db.Doubt(kind, F, db.text(kind, *["other"] * n)))


def test_doors_with_faults_of_their_own_are_one_question_and_each_line_says_its_fault():
    a, b = (db.Doubt("door", G, db.text("door", why)) for why in ("two tags", "no swing"))
    draft = made((G, li.INSIDE_DOOR, "A", 1, "nr", [a], []), (G, li.INSIDE_DOOR, "B", 2, "nr", [b], []))
    one, = draft.causes
    assert [x.words for x in draft.lines] == [("Q1: a door to check: two tags.",), ("Q1: a door to check: no swing.",)] and one.amount == {"nr": 3}


def test_what_the_second_reading_alone_doubts_is_the_same_question_and_the_line_says_so():
    second = db.Doubt("second", G, db.text("second", FLAT.text), of="ceiling")
    draft = made((G, li.CEILING, "A", 1.0, "m2", [FLAT], []), (G, li.CEILING, "B", 2.0, "m2", [second], []))
    one, = draft.causes
    assert one.text == FLAT.text and one.refs == ("X.1", "X.2") and draft.lines[1].words == ("Q1: our second reading only: the ceiling is taken as flat.",)
    alone, = made((G, li.CEILING, "B", 2.0, "m2", [second], [])).causes
    assert alone.text == second.text


def test_a_line_with_many_cases_of_one_kind_says_their_beginning_once():
    """The floor in the doorways has every door of its storey (W1.327)."""
    a, b, c = (db.Doubt("door", G, db.text("door", why)) for why in ("two tags", "no swing", "one more: a size guessed"))
    second = db.Doubt("second", G, db.text("second", db.text("door", "no leaf")), of="door")
    line, = made((G, li.DOORWAY, "all", 1.0, "m2", [a, b, second, c], [])).lines
    assert line.words == ("Q1: a door to check: two tags; no swing; one more: a size guessed; our second reading only: a door to check: no leaf.",)


def test_two_things_lost_in_the_same_words_are_counted_and_a_case_on_no_line_is_said_at_its_question():
    held = small()
    for _ in range(2):
        held.lost(G, "room_lost", "It lies over another.")
        held.lost(G, "hole_lost", '"Lift"')
    got, draft = drafted(held)
    lost_, = [x for x in draft.causes if "It lies over another." in x.text]
    assert lost_.text.endswith("(2 like this.)") and not lost_.cases
    bare = dr.draft([x for x in got if x.item == li.INSIDE_DOOR], (), held.doubts)
    hole, = [x for x in bare.causes if x.text.startswith(qs.ASKED["hole_lost"][0])]
    assert not hole.refs and f'On no line: {G}, the sheet prints "Lift" where we hold no room.' in hole.text and "(number 2 like this)" in hole.text


def test_a_kind_whose_cases_are_long_says_them_once_at_the_question_and_the_lines_name_them_by_number():
    a, b, c = (db.Doubt("inside_wall_lost", st, db.text("inside_wall_lost", why)) for st, why in ((G, "It crosses another."), (G, "It has no thickness."), (F, "It crosses another.")))
    second = db.Doubt("second", G, db.text("second", db.text("inside_wall_lost", "It is too short.")), of="inside_wall_lost")
    draft = made((G, li.FLOOR, "A", 1.0, "m2", [a, b], []), (G, li.FLOOR, "B", 1.0, "m2", [b, second], []), (F, li.FLOOR, "C", 1.0, "m2", [c], []))
    one, = draft.causes
    assert one.text.split("\n") == [qs.ASKED["inside_wall_lost"][0], f"Q1.1 {G}: It crosses another.", f"Q1.2 {G}: It has no thickness.", f"Q1.3 {G}, our second reading only: It is too short.", f"Q1.4 {F}: It crosses another."]
    said = "a wall was found and could not be held."
    assert [x.words for x in draft.lines] == [(f"Q1.1, Q1.2: {said}",), (f"Q1.2, Q1.3: {said}",), (f"Q1.4: {said}",)]


def test_refs_that_follow_on_are_one_run():
    assert dr.runs(["28.1", "28.2", "28.3", "28.9", "X.10", "X.11"]) == "28.1 to 28.3, 28.9, X.10, X.11" and dr.runs([]) == ""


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

def test_the_workbook_holds_every_line_every_gap_and_every_question(tmp_path):
    got, draft = drafted(small())
    book = read_back(draft, tmp_path, ["The scale was not checked."])
    assert book.sheetnames == ["Read me first", "Draft take-off", "Questions", "Not measured"]
    assert "The scale was not checked." in [r[0] for r in book["Read me first"].iter_rows(values_only=True)]
    lines, gaps, asked = (list(sheet_rows(book, x).values()) for x in ("Draft take-off", "Not measured", "Questions"))
    assert [(r[0], r[1], r[2], r[4], r[5], r[7]) for r in lines] == [(x.ref, x.line.storey, x.description, x.line.unit, x.how, x.state) for x in draft.lines]
    assert len(lines) == len(got) and [r[3] for r in lines] == pytest.approx([x.line.quantity for x in draft.lines], rel=1e-14)      # a workbook keeps 16 digits
    assert [r[8] or "" for r in lines] == ["\n".join(x.words) for x in draft.lines] and all(r[6] for r in lines)
    assert [(r[0], r[1]) for r in gaps] == [(f"N.{n}", x.name) for n, x in enumerate(draft.not_measured, 1)] and "Whole house" in {r[2] for r in gaps}
    assert [(r[0], r[1], r[4]) for r in asked] == [(f"Q{n}", x.text, len(x.refs)) for n, x in enumerate(draft.causes, 1)]
    assert {r[2] for r in asked if r[1] in (db.text("status"), db.text("finish"))} == {"You"} and f"{G}, {F}" in {r[3] for r in asked}
    heads = [r[0] for r in book["Draft take-off"].iter_rows(min_row=4, values_only=True) if r[1] is None]
    assert [x for x in heads if x.startswith(("NRM 2", "Section"))] == [g.title for g in draft.groups]
    assert "NOBODY HAS CHECKED" in book["Draft take-off"]["A2"].value


def test_a_house_of_42_rooms_with_long_names_cuts_nothing_off_and_says_each_cause_once(tmp_path):
    held, got, draft = big_house()
    assert sum(x.line.item == li.FLOOR and not x.is_total for x in draft.lines) == 42 and len(draft.lines) > 200
    the_same_numbers(got, draft)
    book = read_back(draft, tmp_path)
    assert max(r.height or 0 for s in book for r in s.row_dimensions.values()) < 409
    assert told_once(draft, book) and lost(held, got, draft, book) == set()


def test_words_too_long_for_one_row_go_on_in_the_next_and_none_is_lost(tmp_path):
    _, draft = drafted(small())
    many = "\n".join(f"Doubt {n}" for n in range(60))
    first = draft.groups[0].lines[0]
    long = replace(draft, not_measured=(dr.Gap("Roof", None, many, "The plan.", "N.1"),), causes=(replace(draft.causes[0], text=many),),
                   groups=(replace(draft.groups[0], lines=(replace(first, how=many), replace(first, description="Next"))),))
    book = read_back(long, tmp_path, [many])
    assert max(r.height or 0 for s in book for r in s.row_dimensions.values()) < 409
    assert sheet_rows(book, "Not measured")["N.1"][3] == sheet_rows(book, "Questions")[draft.causes[0].name][1] == many
    assert "\n".join(c.value for c in book["Read me first"]["A"] if "Doubt" in c.value) == many
    lines = [r for r in book["Draft take-off"].iter_rows(min_row=6, values_only=True)]
    assert [r[0] for r in lines] == [first.ref, f"{first.ref} goes on", f"{first.ref} goes on", first.ref] and [r[3] for r in lines] == [first.line.quantity, None, None, first.line.quantity]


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
    every = " ".join((*(x.text for x in draft.causes), *(t for x in draft.lines for t in x.words)))
    assert all(re.sub(r" \(Number .*", "", t) in every for q in got["questions"] if q["id"] not in ca.EACH | ca.LISTED for t in q["says"] if "" in q["answers"])
