"""W1.217 prototype (scratch): the openings go through the BIM model. A made-up building, every number invented:
a 10 x 8 m main block of 2 storeys (2.7 m and 2.5 m) with a 4 x 3 m single-storey wing, 3.1 m high, walls 0.3 m.
"""
import math

import pytest

from proto.w1206 import modelopen as MO
from proto.w1206 import storeys as ST

T = 0.3
GROUND = [(0, 0), (10, 0), (10, 2), (14, 2), (14, 5), (10, 5), (10, 8), (0, 8)]
GROUND_IN = [(T, T), (10 - T, T), (10 - T, 2 + T), (14 - T, 2 + T), (14 - T, 5 - T), (10 - T, 5 - T), (10 - T, 8 - T),
             (T, 8 - T)]
GROUND_PARTS = ["P1", "P1", "P2", "P2", "P2", "P1", "P1", "P1"]
FIRST = [(0, 0), (10, 0), (10, 8), (0, 8)]
FIRST_IN = [(T, T), (10 - T, T), (10 - T, 8 - T), (T, 8 - T)]


def h(storey, mm):
    return {"storey": storey, "height_mm": mm, "source": "printed dimension", "judgement": False}


MAIN = {"id": "P1", "name": "main block", "heights": [h("ground", 2700), h("first", 2500)]}
WING = {"id": "P2", "name": "wing", "heights": [h("ground", 3100)]}


def floor(outer, inner, parts):
    return dict(outer=outer, inner=inner, basis=["measured"] * len(outer), parts=parts)


def op(i, along, base, width, height, basis="printed", kind="window"):
    return dict(id=i, kind=kind, along=along, base=base, width=width, height=height, basis=basis, how="made up")


def build(openings):
    """`openings`: (opening, storey, wall index) triples, added before the floor closes."""
    floors = {0: floor(GROUND, GROUND_IN, GROUND_PARTS), 1: floor(FIRST, FIRST_IN, ["P1"] * 4)}

    def before_close(bm, faces):
        out = []
        for o, s, i in openings:
            outer = floors[s]["outer"]
            out.append(MO.add(bm, o, [faces[(s, i)]["id"]], outer[i], outer[(i + 1) % len(outer)]))
        return out
    return ST.to_storey_model([MAIN, WING], floors, None, before_close=before_close)


def test_an_opening_goes_into_the_bim_model_before_the_floor_closes_and_net_comes_back():
    r = build([(op("O1", 5.0, 0.9, 1.2, 1.5), 0, 0)])           # a window in the middle of the 10 m south wall
    assert r["closed"] and r["extra"][0]["accepted"]
    bm = r["model"]
    wid = r["extra"][0]["wall"]
    back = MO.read_back(bm)
    assert back["per_wall"][wid]["gross"] == pytest.approx(10 * 2.7)
    assert back["per_wall"][wid]["deducted"] == pytest.approx(1.2 * 1.5)
    assert back["per_wall"][wid]["net"] == pytest.approx(10 * 2.7 - 1.8)
    assert back["outer_gross"] == r["gross"]                     # the outer-face sum is the one the earlier steps scored
    assert back["outer_net"] == pytest.approx(r["gross"] - 1.8, abs=0.01)
    assert back["count"] == {"window": 1, "door": 0}
    assert back["perimeter"] == pytest.approx(2 * (1.2 + 1.5))
    assert back["basis"] == "assumed"                            # the place in the wall is worked out from the AI's box


def test_the_place_is_assumed_with_a_question_and_a_judged_size_is_too():
    r = build([(op("O1", 5.0, 0.9, 1.2, 1.5), 0, 0), (op("O2", 2.0, 0.9, 1.0, 1.0, basis="assumed"), 0, 0)])
    bm = r["model"]
    causes = {c.cause: c.elements for c in bm.questions.values()}
    assert set(causes[MO.Q_PLACE]) == {"O1", "O2"}
    assert causes[MO.Q_SIZE] == ("O2",)
    held = {o.width.number: o for o in bm.openings.values()}
    assert held[1.2].width.basis.value == "dimensioned" and not held[1.2].size_judged
    assert held[1.0].width.basis.value == "assumed" and held[1.0].size_judged
    assert held[1.2].offset.basis.value == "assumed" and held[1.2].sill.basis.value == "assumed"


def test_the_bim_model_refuses_and_nothing_comes_off():
    r = build([(op("O1", 9.8, 0.9, 1.2, 1.5), 0, 0),             # runs 0.4 m past the wall's end
               (op("O2", 5.0, 2.0, 1.2, 1.5), 0, 0),             # head at 3.5 m in a 2.7 m wall
               (op("O3", 5.0, -0.2, 1.0, 2.1, kind="door"), 0, 0),   # foot 0.2 m below the wall's foot
               (op("O4", 3.0, 0.9, 1.2, 1.2), 0, 0), (op("O5", 3.5, 0.9, 1.2, 1.2), 0, 0)])   # O5 overlaps O4
    rules = [x.get("rule") for x in r["extra"]]
    assert rules == ["opening-in-wall", "opening-in-height", "opening-in-height", None, "openings-overlap"]
    assert r["extra"][0]["miss"]["along_axis"] > 0.3 and r["extra"][2]["miss"]["below_foot"] == 0.2
    back = MO.read_back(r["model"])
    assert back["outer_deducted"] == pytest.approx(1.2 * 1.2) and sum(back["count"].values()) == 1


def test_an_opening_on_an_upper_wall_sits_on_that_storey():
    r = build([(op("O1", 4.0, 0.8, 1.0, 1.2), 1, 0)])            # first floor, sill 0.8 m above the first floor
    a = r["extra"][0]
    assert a["accepted"] and r["model"].walls[a["wall"]].storey == "P1 storey 2"
    assert MO.read_back(r["model"], [a["wall"]])["outer_net"] == pytest.approx(10 * 2.5 - 1.2)


def test_pick_takes_the_wall_the_middle_lies_on_and_keeps_a_miss():
    r = build([])
    bm, faces = r["model"], r["faces"]
    east_low, east_high = faces[(0, 1)]["id"], faces[(0, 5)]["id"]   # x = 10: y 0..2 and y 5..8, in line
    assert MO.pick(bm, [east_low, east_high], (10, 6.5))[0] == east_high
    assert MO.pick(bm, [east_low, east_high], (10, 1.0))[0] == east_low
    wid, t = MO.pick(bm, [east_low], (10, 2.6))                  # past the end of the only wall named
    assert wid == east_low and t > bm.walls[wid].length
    assert MO.pick(bm, [], (0, 0)) is None
    assert MO.middle((0, 0), (10, 0), 2.5) == (2.5, 0.0)


def test_a_wall_with_no_height_has_no_area_and_is_counted():
    floors = {0: floor(GROUND, GROUND_IN, GROUND_PARTS)}
    r = ST.to_storey_model([MAIN], floors, None, stand_in=False)     # the wing has no height read
    back = MO.read_back(r["model"])
    assert back["walls_without_area"] == 3 and back["outer_gross"] == r["gross"]


def test_an_opening_that_fits_the_outer_face_but_not_the_axis_is_refused_and_said():
    # the wing's 3 m end wall: its outer face is 3.0 m, its axis 2.7 m (it stops at the middle of the side walls)
    r = build([(op("O1", 1.5, 0.0, 2.9, 2.1, kind="door"), 0, 3)])
    a = r["extra"][0]
    w = r["model"].walls[a["wall"]]
    assert math.isclose(w.length, 2.7) and a["rule"] == "opening-in-wall"
    assert a["miss"]["along_axis"] > 0 and a["miss"]["along_outer_face"] == 0
