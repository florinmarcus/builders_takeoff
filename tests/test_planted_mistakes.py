"""W1.270: mistakes planted by code in a copy of a count, and a checker's alarms set beside them. Every floor here is made up."""
import copy
import math

import pytest

from proto.w1270 import match, plant

ROOM = {"number": None, "area": None}
DOOR = {"leaves": "single", "lift_door": False}


def floor() -> dict:
    """A row of 24 rooms, 6 m apart: 16 shut and named, joined by doors; 8 open to a neighbour."""
    rooms = [{**ROOM, "id": f"r{n}", "at": [6.0 * n, 0.0], "name": f"Room {n}", "kind": "room", "open_to": []} for n in range(24)]
    for n in range(16, 24, 2):
        rooms[n]["open_to"], rooms[n + 1]["open_to"] = [f"r{n + 1}"], [f"r{n}"]
    doors = [{**DOOR, "id": f"d{n}", "at": [6.0 * n + 3, 0.0], "tag": f"T{n}", "action": "swing", "between": [f"r{n}", f"r{n + 1}"]} for n in range(15)]
    doors += [{**DOOR, "id": f"d{n}", "at": [6.0 * n + 3, 9.0], "tag": f"T{n}", "action": "sliding", "between": [f"r{n}"]} for n in range(15, 24)]
    plain = [[6.0 * n, 3.0] for n in range(24)] + [[d["at"][0] + 1.8, d["at"][1]] for d in doors]
    return {"rooms": rooms, "doors": doors, "spots": {r["id"]: [[r["at"][0] + 1, 1.0]] for r in rooms}, "plain": plain,
            "sizes": [{"tag": d["tag"], "mm": 900, "is": "leaf"} for d in doors]}


def floors(n: int = 8) -> dict:
    return {f"P-{i}": floor() for i in range(n)}


def test_54_mistakes_are_planted_by_the_rules_and_the_count_is_not_touched():
    real = floors()
    before = copy.deepcopy(real)
    copies, rows = plant.plant(real)
    assert real == before and len(rows) == 54
    for kind in plant.KINDS:
        assert [sum(r["kind"] == kind and r["subtle"] == s for r in rows) for s in (False, True)] == [4, 2]
    for name in real:
        here = [r for r in rows if r["floor"] == name]
        assert len(here) <= 8 and copies[name] != real[name]
        assert all(math.dist(p, q) >= 2.5 for a in here for b in here if a["n"] < b["n"] for p in a["places"] for q in b["places"])
        touched = [i for r in here for i in r["touched"]]
        assert len(touched) == len(set(touched))


def test_the_same_seed_plants_the_same_and_one_not_fair_is_not_drawn_again():
    one, two = plant.plant(floors())[1], plant.plant(floors())[1]
    assert one == two
    out = next(r for r in one if r["kind"] == "door missing")
    again = plant.plant(floors(), [[out["floor"], out["kind"], out["id"]]])[1]
    assert (out["floor"], out["kind"], out["id"]) not in {(r["floor"], r["kind"], r["id"]) for r in again} and len(again) == 54


def test_no_place_left_is_said_not_skipped():
    with pytest.raises(plant.NoPlace):
        plant.plant(floors(6))                          # 6 floors of at most 8 hold 48, not 54


def mixed() -> dict:
    """The made-up floor with a room without a name (r0), a cupboard (r2) with its door d1, and a lift door (d14)."""
    f = floor()
    rooms, doors = plant.by_id(f["rooms"]), plant.by_id(f["doors"])
    rooms["r0"]["name"], rooms["r2"]["kind"], doors["d14"]["lift_door"] = None, "cupboard", True
    return f


OPEN = {f"r{n}" for n in range(16, 24)}
NOT_EASY = {"d1", "d2"} | {f"d{n}" for n in range(15, 24)}          # d1 and d2 stand at the cupboard, the rest slide
SHUT_BIG = {f"r{n}" for n in range(16)} - {"r2"}


@pytest.mark.parametrize("kind, subtle, want", [
    ("room missing", True, OPEN | {"r0"}), ("room missing", False, {f"r{n}" for n in range(1, 16)}),
    ("one room made two", True, OPEN), ("one room made two", False, SHUT_BIG),
    ("a room not there", True, OPEN), ("a room not there", False, SHUT_BIG),
    ("door missing", True, NOT_EASY), ("door missing", False, {f"d{n}" for n in range(14)} - {"d1", "d2"}),
])
def test_which_items_are_subtle_and_which_are_clear(kind, subtle, want):
    assert {c["id"] for c in plant.choices(mixed(), kind, subtle)} == want


@pytest.mark.parametrize("kind", ["two rooms made one", "point in the wrong room"])
def test_subtle_pairs_are_open_to_each_other_and_clear_ones_have_a_door_between_two_named_rooms(kind):
    f = mixed()
    subtle, clear = ({(c["id"], c["other"]) for c in plant.choices(f, kind, s)} for s in (True, False))
    assert subtle == {p for n in range(16, 24, 2) for p in ((f"r{n}", f"r{n + 1}"), (f"r{n + 1}", f"r{n}"))}
    assert clear == {p for n in range(3, 15) for p in ((f"r{n}", f"r{n + 1}"), (f"r{n + 1}", f"r{n}"))}


def test_a_subtle_extra_door_stands_between_two_open_rooms_and_a_clear_one_in_plain_wall():
    f = mixed()
    assert sorted(c["to"] for c in plant.choices(f, "door too many", True)) == [[6.0 * n + 3, 0.0] for n in range(16, 24, 2)]
    assert all(c["to"] in f["plain"] for c in plant.choices(f, "door too many", False))


def test_a_door_moved_a_little_is_subtle_and_one_moved_far_is_clear():
    f = mixed()
    f["plain"] += [[4.0, 0.0]]                                        # 1.0 m from d0: nearer than either rule takes
    moved = {s: [math.dist(*c["places"]) for c in plant.choices(f, "door in the wrong wall", s)] for s in (True, False)}
    assert moved[True] and all(1.2 <= m <= 2.5 for m in moved[True])
    assert moved[False] and all(m > 2.5 for m in moved[False])


def test_a_subtle_width_is_50_mm_out_and_a_clear_one_200():
    real = floors()
    copies, rows = plant.plant(real)
    for r in (r for r in rows if r["kind"] == "wrong width"):
        off = [abs(a["mm"] - b["mm"]) for a, b in zip(copies[r["floor"]]["sizes"], real[r["floor"]]["sizes"], strict=True) if a["tag"] == "T" + r["id"][1:]]
        assert off == [50 if r["subtle"] else 200]


# 10 pixels a paper millimetre, 0.1 m a paper millimetre: 100 pixels a metre. The second close-up starts 1000 pixels along.
SHEET = {"tiles": {"r1c1": [0, 0], "r1c2": [1000, 0]}, "box": [20.0, 10.0], "px": 10, "m": 0.1, "id": {"R1": "r9", "D1": "d4"}}


def alarm(kind, x, y, marks=(), tile="plain_r1c1.png"):
    return {"kind": kind, "x": x, "y": y, "marks": list(marks), "tile": tile}


def test_a_pixel_becomes_a_place_in_metres():
    assert match.at(alarm("other", 100, 200), SHEET) == pytest.approx([3.0, 3.0])
    assert match.at(alarm("other", 100, 200, tile="marked_r1c2.png"), SHEET) == pytest.approx([13.0, 3.0])
    assert match.at(alarm("other", 100, 200, tile="r7c7"), SHEET) is None and match.at(alarm("other", None, 1), SHEET) is None


def test_caught_by_name_or_within_a_metre_and_the_rest_is_a_false_alarm():
    planted = [{"n": 1, "kind": "door missing", "places": [[3.0, 3.0]], "names": []},
               {"n": 2, "kind": "wrong width", "places": [[50.0, 50.0]], "names": ["d4"]}]
    near, far = alarm("door missing", 190, 200), alarm("door missing", 210, 200)          # 0.9 m and 1.1 m off
    got = match.judge([near, alarm("wrong tag", 900, 900, ["D1"])], planted, SHEET)
    assert got["caught"] == [1, 2] and got["right_kind"] == [1] and not got["false"]
    got = match.judge([far], planted, SHEET)
    assert got["caught"] == [] and got["false"] == [far]


def test_an_alarm_confirmed_on_the_count_itself_is_not_a_false_alarm():
    a, real = alarm("door missing", 500, 500), alarm("door missing", 540, 500)
    got = match.judge([a], [], SHEET, [real], SHEET)
    assert got["also_real"] == [a] and not got["false"]
    assert match.judge([a], [], SHEET, [alarm("not a door", 540, 500)], SHEET)["false"] == [a]


def test_the_checker_is_not_told_that_anything_was_planted():
    text = (plant.Path(plant.__file__).parent / "prompts" / "check_count.v2.md").read_text().lower()
    assert not any(w in text for w in ("plant", "on purpose", "seed", "how many mistakes", "reader")) and "%files%" in text
