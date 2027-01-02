"""A person gives the ceiling height of a floor at the second stop, and the areas of the inside walls follow (W1.518; design: architecture/design/run.md,
"How high the ceiling is"). The house is `joblist_house.py`, every size invented: downstairs the walls P 6.0 m, U and V 2.0 m each with corners, a door of
0.9 x 2.1 m in P; numbers by hand."""
from __future__ import annotations

import json
import re
from dataclasses import replace
from types import SimpleNamespace

import pytest

from bim.joblist import lines as li
from bim.joblist.height_said import HeightSaid, rooms_of, seen
from bim.joblist.held import Reading, hold
from bim.joblist.scope import Cut
from bim.run.gates import Refused
from bim.run.run import Stop
from tests import joblist_house as d
from tests.test_joblist_doubts import F, G
from tests.test_run_parts import Fake
from tests.test_run_parts import Job as Base

DOOR = d.doors(d.door(1, "P", (5.05, 3.0)))                   # 1.89 m2 off the wall between the kitchen and the garage
ASKS = "How high is the ceiling on this floor, and do the inside walls stop at it?"
AREAS = (li.WALL_GROSS, li.WALL_NET)


class Rooms(Fake):
    """As the real steps do: the question names the rooms as they are held, and the reading takes the height."""
    def read(self, f, at, tell):
        got = super().read(f, at, tell)
        return replace(got, seen={**got.seen, "height": {"rooms": rooms_of(hold([super().reading(f, at)]))}})

    def reading(self, f, at):
        self.asked = [*(x for x in getattr(self, "asked", ()) if x.name != f.name), f]
        r = super().reading(f, at)
        return replace(r, seen=seen(f.told.get("height"), r.sheet, r.page))


class Job(Base):
    def height(self, **by_floor):
        """Every floor is right; with this height, by its first word."""
        self.look(**{k: {"says": "yes", "height": v} for k, v in by_floor.items()})
        return self

    def end(self):
        self.put = []
        while isinstance(got := self.go(), Stop):
            assert got.gate == 3
            self.put.append(json.loads((got.folders[0] / "question.json").read_text())["question"])
            self.say(got.folders[0], choice="unknown")
        return got


def job(tmp_path, ground=None, upper=None, not_yours=()):
    return Job(tmp_path, Rooms({G: (ground or d.ground(), DOOR), F: (upper or d.upper(), d.doors())}), not_yours)


def areas(got, st=G):
    return {x.line.item: (round(x.line.quantity, 2), x.state) for x in got.draft.lines if x.line.storey == st and x.line.item in AREAS}


def cells(got):
    return [(x.ref, x.line, x.state, x.how) for x in got.draft.lines], got.draft.causes, got.draft.replies, got.draft.not_measured, got.notes


def long(got, st=G):
    return sum(x.line.quantity for x in got.draft.lines if x.line.storey == st and x.line.item == li.INSIDE_WALL)


def test_the_stop_asks_once_a_floor_and_names_the_rooms(tmp_path):
    for folder in job(tmp_path).go().folders:
        q = json.loads((folder / "question.json").read_text())
        assert q["text"].count(ASKS) == 1 and "If some rooms are higher or lower, name them." in q["text"] and '"height"' not in q["text"]
        assert '"ceiling_m"' in q["how_to_answer"] and list(q["height"]["rooms"]) == (
            ["Kitchen + Dining Room", "Utility", "Garage"] if q["floor"] == G else ["Landing", "Bathroom"])


def test_the_areas_are_the_length_times_the_height_by_your_answer_and_nobody_is_asked_again(tmp_path):
    got = job(tmp_path).height(Ground={"ceiling_m": 2.4, "walls_stop": "yes"}).end()
    gross = round(long(got) * 2.4, 2)
    assert areas(got) == {li.WALL_GROSS: (gross, "By your answer"), li.WALL_NET: (round(gross - 1.89, 2), "By your answer")} and areas(got, F) == {}
    x = next(x for x in got.draft.lines if x.line.item == li.WALL_NET)
    assert re.search(r"x 2\.400 m high, .*typed by you at the second stop, 2026-", x.how) and "read by eye" not in x.how
    assert {(r.about, r.said) for r in got.draft.replies} >= {("Do the inside walls stop at the ceiling?", "Yes, at the ceiling")}


def test_not_known_whether_they_stop_there_leaves_the_areas_in_doubt_and_takes_none_of_the_ten(tmp_path):
    j = job(tmp_path).height(Ground={"ceiling_m": 2.4, "walls_stop": "unknown"}, First={"ceiling_m": 2.4})
    got = j.end()
    assert {state for st in (G, F) for _, state in areas(got, st).values()} == {"In doubt"} and len(areas(got)) == 2 == len(areas(got, F))
    assert not [q for q in j.put if q.startswith("wall_")]


@pytest.mark.parametrize(("given", "left"), [({}, [(G, F)]), ({"Ground": {"ceiling_m": 2.4}}, [(F,)]), ({"Ground": {"ceiling_m": 2.4}, "First": {"ceiling_m": 2.3}}, []),
                                            ({"Ground": {"ceiling_m": 2.4, "rooms": {"Utility": "unknown"}}, "First": {"ceiling_m": 2.3}}, [(G,)])])
def test_a_floor_whose_height_was_given_is_not_asked_for_it_on_the_sheet_of_questions(tmp_path, given, left):
    """Nobody is asked twice. A room that was named with no height still is: that one is not known."""
    got = job(tmp_path).height(**given).end()
    assert [c.storeys for c in got.draft.causes if c.text.startswith("What heights does this storey have?")] == left


def test_a_house_total_without_a_floor_names_it_and_says_why(tmp_path):
    """W1.537: only the ground floor has a height, so the first floor's rooms are in no total of their walls."""
    got = job(tmp_path).height(Ground={"ceiling_m": 2.4, "walls_stop": "yes"}).end()
    totals = {x.line.item: x for x in got.draft.lines if (x.line.storey, x.line.what) == (li.HOUSE, li.TOTAL)}
    walls = totals[li.ROOM_WALLS]
    assert walls.description.endswith("total of the floors measured, without First floor") and "the First floor is not in it: no ceiling height" in walls.how
    assert not any("without" in x.description or "is not in it" in x.how for i, x in totals.items() if i not in (li.ROOM_WALLS, li.LINING))
    (two := tmp_path / "two").mkdir()
    both = job(two).height(Ground={"ceiling_m": 2.4}, First={"ceiling_m": 2.4}).end()
    assert not any("without" in x.description or "is not in it" in x.how for x in both.draft.lines)


def test_a_floor_whose_only_line_is_listed_apart_is_not_in_the_total_either():
    from bim.joblist.held import Reading
    from bim.run import listing
    from bim.run.listing import Storey
    high = seen(HeightSaid(2.4, True, "2026-03-02T09:02"), "P-1", 1)
    of = [Storey(st, Reading(st, a, d.doors(), 50, "P-1", seen=high)) for st, a in ((G, d.ground()), (F, d.upper()))]
    works = listing.works(of, {})
    lines = [replace(x, apart=True) if (x.storey, x.item) == (G, li.CEILING) and x.room else x for x in works[0].lines]
    now = {x.item: x for x in listing._without(lines, (), works, Cut(lines)) if (x.storey, x.what) == (li.HOUSE, li.TOTAL)}
    assert now[li.CEILING].without == (G,) and now[li.CEILING].how.endswith("the Ground floor is not in it: none is counted there") and now[li.ROOM_WALLS].without == ()


def test_a_floor_that_is_not_measured_is_in_the_name_of_each_house_total(tmp_path):
    from tests.test_run_parts import house
    j = Base(tmp_path, Fake(house()))
    j.look(First={"says": "leave it out"})
    done = j.doubts()[1]
    names = [x.description for x in done.draft.lines if x.line.storey == li.HOUSE]
    assert names and all(x.endswith("total of the floors measured, without First floor") for x in names)
    openpyxl = pytest.importorskip("openpyxl")                # the column beside it says the same, and no line of the sheet speaks of a whole house
    from bim.draft import workbook
    rows = [r for r in openpyxl.load_workbook(workbook.write(done.draft, "Drawn", tmp_path / "x.xlsx", done.notes))["Draft take-off"].iter_rows(values_only=True) if r[3] is not None]
    assert sum(r[1] == "Floors measured" for r in rows) == len(names) and not any("whole house" in f"{r[1]} {r[2]}".lower() for r in rows)


def test_the_first_sheet_names_the_heights_that_were_typed(tmp_path):
    got = job(tmp_path).height(Ground={"ceiling_m": 2.4, "walls_stop": "yes", "rooms": {"Garage": 3.0, "Utility": "unknown"}}).end()
    ground, first = (next(x for x in got.notes if x.startswith(f"{f} (")) for f in (G, F))
    assert "You typed its ceiling height: 2.4 m; Garage 3 m; Utility not known. The inside walls stop there." in ground and "ceiling height" not in first


def test_what_is_still_in_the_walls_is_always_named_on_the_first_sheet(tmp_path):
    """The windows beside the doors, however few lines they touch."""
    openpyxl = pytest.importorskip("openpyxl")
    from bim.draft import workbook
    door = d.door(1, "P", (5.05, 1.0), hole_h=[None, "missing"], leaf_h=[None, "missing"])
    got = Job(tmp_path, Rooms({G: (d.ground(), d.doors(door)), F: (d.upper(), d.doors())})).height(Ground={"ceiling_m": 2.4}).end()
    workbook.TOP, was = 1, workbook.TOP
    try:
        book = openpyxl.load_workbook(workbook.write(got.draft, "Drawn", tmp_path / "x.xlsx", got.notes))
    finally:
        workbook.TOP = was
    said = [str(r[0].value) for r in book["Read me first"].iter_rows() if "it can change" in str(r[0].value)]
    assert len(said) == 3 and any("windows are not taken off" in x for x in said) and any("doors or open ways" in x for x in said)


def test_no_word_that_a_person_reads_says_gate(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    from bim.draft import workbook
    j = job(tmp_path, not_yours=("Roof",))
    asked = " ".join(json.loads((x / "question.json").read_text())["text"] for x in j.go().folders)
    j.look(Ground={"says": "yes", "height": {"ceiling_m": 2.4, "walls_stop": "yes"}}, First={"says": "another scale", "scale": 100, "sure": True})
    j.look(Ground={"says": "yes", "height": {"ceiling_m": 2.4, "walls_stop": "yes"}})
    got = j.end()
    book = openpyxl.load_workbook(workbook.write(got.draft, "Drawn", tmp_path / "x.xlsx", got.notes))
    cells_ = [str(c.value) for ws in book for r in ws.iter_rows() for c in r if c.value]
    assert not [x for x in (asked, *cells_) if re.search(r"\bgates?\b(?!,? garden)", x) and "Outside works" not in x and "fences" not in x]
    assert any("typed by you at the second stop" in x for x in cells_)


def test_walls_that_go_on_have_no_area_and_the_draft_says_why(tmp_path):
    j = job(tmp_path).height(Ground={"ceiling_m": 2.4, "walls_stop": "no"})
    got = j.end()
    assert areas(got) == {} and not [q for q in j.put if q.startswith("wall_")]
    assert any(x.storey == G and "do not stop at the ceiling" in x.why for x in got.draft.not_measured)


@pytest.mark.parametrize("height", [None, {"ceiling_m": "unknown"}, {"ceiling_m": "unknown", "walls_stop": "unknown"}, {}])
def test_with_no_height_the_draft_is_as_it_was(tmp_path, height):
    (one := tmp_path / "one").mkdir()
    (two := tmp_path / "two").mkdir()
    was = Job(one, Fake({G: (d.ground(), DOOR), F: (d.upper(), d.doors())}))
    was.look()
    now = job(two).height(**({} if height is None else {"Ground": height, "First": height}))
    got = now.end()
    assert cells(got) == cells(was.end()) and any(x.name == "Inside walls, area" for x in got.draft.not_measured)


@pytest.mark.parametrize(("height", "says"), [
    ({"ceiling_m": 24}, "24 m is no ceiling height: from floor to ceiling a room is 1.8 to 6 m. Give it in metres, as 2.4"),
    ({"ceiling_m": 0.24}, "0.24 m is no ceiling height"), ({"ceiling_m": 2400}, "2400 m is no ceiling height"),
    ({"ceiling_m": "high"}, "a number of metres, or 'unknown'"), ({"ceiling_m": True}, "a number of metres, or 'unknown'"),
    ({"ceiling_m": 2.4, "rooms": {"Garage": 9}}, "Garage: 9 m is no ceiling height"), ({"ceiling_m": 2.4, "rooms": {"Attic": 2.2}}, "'Attic' is no room of this floor. They are Kitchen"),
    ({"ceiling_m": 2.4, "rooms": ["Garage"]}, "rooms names each room that differs, with its height"), ({"ceiling_m": 2.4, "rooms": 3}, "rooms names each room"),
    ({"ceiling_m": [2.4]}, "a number of metres, or 'unknown'"),
    ({"ceiling_m": 2.4, "walls_stop": ["yes"]}, "walls_stop is 'yes', 'no' or 'unknown'"), ({"ceiling_m": 2.4, "walls_stop": {}}, "walls_stop is"),
    ({"ceiling_m": 2.4, "walls_stop": "maybe"}, "walls_stop is 'yes', 'no' or 'unknown'"), ({"ceiling_m": 2.4, "who": "me"}, "may not hold 'who'"), (2.4, "is no answer")])
def test_what_cannot_be_is_refused_in_a_plain_sentence(tmp_path, height, says):
    j = job(tmp_path).height(Ground=height)
    with pytest.raises(Refused, match=re.escape(says)):
        j.go()


def test_a_room_that_differs_has_its_own_height_and_the_wall_beside_two_goes_up_to_the_higher(tmp_path):
    """The garage is 3.0 m high, the kitchen and the utility 2.4: P stands beside both."""
    got = job(tmp_path).height(Ground={"ceiling_m": 2.4, "walls_stop": "yes", "rooms": {"Garage": 3.0}}).end()
    walls = {x.line.what: x.line.quantity for x in got.draft.lines if x.line.storey == G and x.line.item == li.INSIDE_WALL}
    p = 6.0
    assert areas(got)[li.WALL_GROSS] == (round((sum(walls.values()) - p) * 2.4 + p * 3.0, 2), "In doubt")                  # where P stops is asked, as before


def test_a_room_named_with_no_height_gets_none_and_no_other_stands_in(tmp_path):
    """The utility: its two walls take the kitchen's side, in doubt."""
    j = job(tmp_path).height(Ground={"ceiling_m": 2.4, "walls_stop": "yes", "rooms": {"Utility": "unknown"}})
    j.end()
    f = next(x for x in j.steps.asked if x.name == G)
    m = hold([j.steps.reading(f, tmp_path)]).model
    assert {r.names: r.height.number for r in m.rooms.values()} == {("Kitchen", "Dining Room"): 2.4, ("Utility",): None, ("Garage",): 2.4}


def test_a_sloping_ceiling_gets_no_flat_area(tmp_path):
    up = d.upper()
    up["rooms"]["R1"]["ceiling"] = "sloping or stepped"
    j = job(tmp_path, upper=up).height(First={"ceiling_m": 2.4, "walls_stop": "yes"})
    j.end()
    held = hold([j.steps.reading(next(x for x in j.steps.asked if x.name == F), tmp_path)])
    assert {x.what for x in li.lines(held) if x.item == li.ROOM_WALLS and x.what != li.TOTAL} == {"Bathroom"}


def test_two_rooms_of_one_name_are_told_apart_by_their_place(tmp_path):
    a = d.ground()
    a["rooms"]["R3"]["names"] = ["Utility"]
    j = job(tmp_path, ground=a)
    q = next(q for q in (json.loads((f / "question.json").read_text()) for f in j.go().folders) if q["floor"] == G)
    names = [x for x in q["height"]["rooms"] if x.startswith("Utility")]
    assert len(names) == 2 and all(re.fullmatch(r"Utility at \d+\.\d\d;\d+\.\d\d", x) for x in names)


WINDOWS = "windows are not taken off, so it is too large"


def finishes(got):
    return {(x.line.storey, x.line.what.split(" (")[0]): (round(x.line.quantity, 2), x.state, any(WINDOWS in w for w in x.words)) for x in got.draft.lines if x.line.item == li.ROOM_WALLS}


@pytest.mark.parametrize("stop", ["yes", "no"])
def test_the_walls_of_each_room_to_finish_are_too_large_by_the_windows_and_say_so(tmp_path, stop):
    """By hand, 2.4 m high: the kitchen is 5 by 6 m, the utility 2 by 2, the garage 5 by 6 less the utility's corner and its walls. The door, 1.89 m2, comes off two rooms."""
    got = job(tmp_path).height(Ground={"ceiling_m": 2.4, "walls_stop": stop}).end()
    now = finishes(got)
    kitchen, utility = 2 * (5 + 6) * 2.4 - 1.89, 4 * 2 * 2.4
    assert now[G, "Kitchen + Dining Room"] == (pytest.approx(kitchen, abs=0.01), "In doubt", True) and now[G, "Utility"][0] == pytest.approx(utility, abs=0.01)
    rooms = [v for (st, what), v in now.items() if st == G and what != li.TOTAL]
    assert len(rooms) == 3 and now[G, li.TOTAL][:2] == (pytest.approx(sum(x[0] for x in rooms), abs=0.01), "In doubt")
    assert {st for st, _ in now} <= {G, li.HOUSE} and not any(x.name.startswith("Walls of the rooms") and x.storey == G for x in got.draft.not_measured)
    assert any(x.storey == F and x.name.startswith("Walls of the rooms") for x in got.draft.not_measured)


def test_the_walls_to_finish_say_that_boards_are_not_to_be_counted_there_again(tmp_path):
    """W1.538: on each line and total of them, on no other line, and once on the first sheet; nothing of it where there is no such line."""
    openpyxl = pytest.importorskip("openpyxl")
    from bim.draft import workbook
    from bim.draft.sections import BOARDS
    for n, said in enumerate(({"Ground": {"ceiling_m": 2.4}, "First": {"ceiling_m": 2.4}}, {})):
        (at := tmp_path / str(n)).mkdir()
        got = job(at).height(**said).end()
        walls = [x for x in got.draft.lines if x.line.item == li.ROOM_WALLS]
        assert len(walls) == (8 if said else 0) and all(x.how.startswith(f"{BOARDS} ") and x.how.count(BOARDS) == 1 for x in walls)
        assert not any(BOARDS in x.how for x in got.draft.lines if x not in walls) and not any(BOARDS in x.line.how for x in walls)
        book = openpyxl.load_workbook(workbook.write(got.draft, "Drawn", at / "x.xlsx", got.notes))
        first = [str(r[0].value) for r in book["Read me first"].iter_rows() if BOARDS in str(r[0].value)]
        assert first == ([f"Walls of the room, area to finish: {BOARDS}"] if said else [])


def test_windows_are_spoken_of_only_at_a_room_with_an_outside_wall_and_where_nobody_looked(tmp_path):
    from bim.joblist import answers as an
    from bim.run import listing
    j = job(tmp_path).height(Ground={"ceiling_m": 2.4})
    j.end()
    r = j.steps.reading(next(x for x in j.steps.asked if x.name == G), tmp_path)
    w = an.work([[r], [r]])

    def marked(of=w):
        got = [x for x in listing._windows_left_in(of, [replace(x, doubts=()) for x in w.lines]) if x.doubts and x.what != li.TOTAL]
        assert {x.item for x in got} <= {li.ROOM_WALLS}
        return {x.what.split(" (")[0] for x in got}
    assert marked() == {"Kitchen + Dining Room", "Utility", "Garage"}
    h = w.both[0]
    room = next(x for x in w.lines if x.item == li.ROOM_WALLS and x.what.startswith("Utility"))
    walls = {i: SimpleNamespace(external=x.external and i not in room.elements) for i, x in h.model.walls.items()}              # as if none of its own were an outside wall
    inner = SimpleNamespace(both=(SimpleNamespace(model=SimpleNamespace(walls=walls, storeys=h.model.storeys), looked=set()),))
    assert "Utility" not in marked(inner)
    h.looked.add(G)
    assert marked() == set()


def with_doors(tmp_path, *heights):
    """Doors of 0.9 m in the wall between the kitchen and the garage, each with this height, or none read; 2.4 m high, and the walls stop there."""
    doors = [d.door(n, "P", (5.05, y), hole_h=[x, "schedule" if x else "missing"], leaf_h=[x and x - 0.06, "schedule" if x else "missing"]) for n, (x, y) in enumerate(zip(heights, (1.0, 4.5), strict=False), 1)]
    (at := tmp_path / "x").mkdir()
    return Job(at, Rooms({G: (d.ground(), d.doors(*doors)), F: (d.upper(), d.doors())})).height(Ground={"ceiling_m": 2.4, "walls_stop": "yes"}).end()


DOORS_IN = "doors or open ways of no known size are still in it: too large"


@pytest.mark.parametrize(("heights", "off", "net", "room", "how"), [
    ((None, None), 0.0, "with their 2 doors still in it", "with its 2 doors still in it", "the height of 2 doors is not known, so they are still in it: too large"),
    ((2.1, None), 1.89, "less 1 of their 2 doors", "less 1 of its 2 doors", "the height of 1 door is not known, so it is still in it: too large"),
    ((2.1, 2.0), 3.69, "less their openings", "less its doors", "")])
def test_no_wall_area_that_still_holds_a_door_stands_without_a_word(tmp_path, heights, off, net, room, how):
    """None read, some read, all read: 0.9 x 2.1 = 1.89 and 0.9 x 2.0 = 1.80 m2."""
    lines = [x for x in with_doors(tmp_path, *heights).draft.lines if x.line.storey == G]
    gross, less = (next(x for x in lines if x.line.item == i) for i in AREAS)
    kitchen, utility, total = (next(x for x in lines if x.line.item == li.ROOM_WALLS and x.line.what.startswith(w)) for w in ("Kitchen", "Utility", li.TOTAL))
    assert less.line.quantity == pytest.approx(gross.line.quantity - off) and kitchen.line.quantity == pytest.approx(22.0 * 2.4 - off)
    assert net in less.description and room in kitchen.description and room in total.description and "less its doors" in utility.description
    for x in (less, kitchen, total):
        assert (x.state == "In doubt") or not how
        assert any(DOORS_IN in w for w in x.words) == bool(how) or x is total
    assert (how in less.how and how in kitchen.how) if how else ("still in it" not in less.how + kitchen.how and less.state == "By your answer")
    assert gross.state == "By your answer" and not any(DOORS_IN in w for x in (gross, utility) for w in x.words)


def test_a_door_as_drawn_is_in_no_doubt_and_each_wall_area_it_is_still_in_is(tmp_path):
    """W1.532 with W1.518: its width is the plan's and no height is read, so it comes off no wall. Clearing the door clears no area."""
    door = d.door(1, "P", (5.05, 3.0), hole_w=[0.9, "scaled"], hole_h=[None, "missing"], leaf_w=None, leaf_h=None, mark=None, doubts=["no size is printed for it"])
    got = Job(tmp_path, Rooms({G: (d.ground(), d.doors(door)), F: (d.upper(), d.doors())})).height(Ground={"ceiling_m": 2.4, "walls_stop": "yes"}).end()
    of = {(x.line.item, x.line.what): x for x in got.draft.lines if x.line.storey == G}
    clear = [x.state for (item, _), x in of.items() if item in (li.INSIDE_DOOR, li.DOORWAY)]
    assert len(clear) == 2 and set(clear) == {"No doubt found"}
    held = [x for x in got.draft.lines if x.line.still_in]
    assert {x.line.item for x in held} >= {li.WALL_NET, li.ROOM_WALLS} and {x.state for x in held} == {"In doubt"}
    assert all(any("doors or open ways of no known size are still in it: too large" in w for w in x.words) for x in held if x.line.what != li.TOTAL)
    assert areas(got)[li.WALL_NET][0] == areas(got)[li.WALL_GROSS][0]             # nothing came off


def test_doors_of_two_floors_are_two_though_the_floor_between_was_not_read_and_a_pair_is_two():
    """Each part of the list numbers its doors anew, so both have an O1."""
    from bim.draft import takeoff
    from bim.run import listing
    from bim.run.listing import Storey
    door = d.doors(d.door(1, "P", (5.05, 3.0), hole_h=[None, "missing"], leaf_h=[None, "missing"]))
    high = seen(HeightSaid(2.4, True, "2026-03-02T09:02"), "P-1", 1)
    r = Reading(G, d.ground(), door, 50, "P-1", seen=high)
    of = [Storey(G, r), Storey(F, None, "not read"), Storey("Second floor", replace(r, storey="Second floor"))]
    got = listing.draft(of, listing.works(of, {}))
    names = {x.line.storey: x.description for x in got.lines if x.line.item == li.ROOM_WALLS and x.line.what == li.TOTAL}
    assert "with its 1 door still in it" in names[G] and "with its 2 doors still in it" in names[li.HOUSE]
    one = next(x.line for x in got.lines if x.line.item == li.WALL_NET)
    pair = takeoff._description(replace(one, doors=(replace(one.doors[0], count=2), replace(one.doors[0], id="O2", is_off=True))))
    assert "less 1 of their 3 doors" in pair


def test_wall_finishes_that_are_not_theirs_are_not_in_the_draft(tmp_path):
    got = job(tmp_path, not_yours=("Wall finishes",)).height(Ground={"ceiling_m": 2.4, "walls_stop": "yes"}).end()
    assert finishes(got) == {} and len(areas(got)) == 2


def test_it_is_not_asked_where_neither_kind_that_needs_it_is_theirs(tmp_path):
    for folder in job(tmp_path, not_yours=("Inside walls", "Wall finishes")).go().folders:
        q = json.loads((folder / "question.json").read_text())
        assert ASKS not in q["text"] and "height" not in q


def test_the_real_steps_hand_the_height_on_to_the_list():
    pytest.importorskip("pymupdf")
    from proto.w1272 import house
    r = Reading(G, {}, {}, 50, "P-1")
    x = HeightSaid(2.4, True, "2026-01-02T03:04+00:00", (((6.5, 3.0), None),))
    assert house.as_said(r, {"height_said": json.loads(json.dumps(vars(x)))}).seen == seen(x, "P-1", 1) and house.as_said(r, {}) == r


def test_what_a_slope_leaves_out_is_named_under_not_measured(tmp_path):
    """The ceiling itself is in the draft, as at least the plan under it: what is missing is its walls and the slope (W1.522)."""
    up = d.upper()
    up["rooms"]["R1"]["ceiling"] = "sloping or stepped"
    got = job(tmp_path, upper=up).height(First={"ceiling_m": 2.4, "walls_stop": "yes"}).end()
    assert any(x.storey == F and x.name.startswith("Walls up to a ceiling that slopes") for x in got.draft.not_measured)
    assert any(x.line.item == li.CEILING and x.line.what == "Landing" and li.ALL_MORE in x.line.how for x in got.draft.lines)
