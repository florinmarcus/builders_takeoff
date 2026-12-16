"""Technical golden set, W1.123 (ADR 0066; causes.md K55): wall linings checked coat layer by coat layer, and every
printed wet room in the moisture-resistant ceiling.

Golden bugs (W1.117 F-012 houses r1 and r2, W1.119 cause CEIL; numbers only):
  A  plasterboard finish 659/711 and wall paint 659/711 against the answer's 758 and 850: the ground floor finish
     and paint came to 0.61-0.67 x the code lining faces x height, the other storeys 0.96-1.09. W1.107 A summed
     board and finish into one family (1.27-1.34) against 0.6 and stayed quiet (R67, R71, R72, R100).
  G  the moisture-resistant ceiling took the second floor shower room in r1, not in r2 (73 / 31 against 50);
     no check named the printed wet rooms (R75, R80, R81).

Bench: the W1.107 house (gf lining face 60 m x 2.5, ff 40 m x 2.4; printed rooms gf LOUNGE, KITCHEN, HALL, WC;
ff BEDROOM 1, BEDROOM 2, BATH, LANDING), here with a board, a finish and a paint entry, and a moisture-resistant
ceiling entry. Wet rooms: gf WC 4 m2, ff BATH 6 m2. The answers are written by hand, no model.
"""
import copy

import pytest

from extract import house8 as H8
from extract.measurement import finishes as FN
from tests.test_tech_golden_w1107 import FACTS, FRAME, NODES, ROOMS, WR, ent

pytestmark = [pytest.mark.techgolden]

KS = {"job": "T-W1123", "buildings": [{"id": "B1"}], "questions": [], "entries": [
    ent("e1", "wall_finish.plasterboard_board"), ent("e2", "wall_finish.plasterboard_finish"),
    ent("e3", "wall_finish.paint_paint"), ent("e4", "ceiling.moisture_plasterboard_board")]}
ROOM_AREAS = FN.printed_room_areas(FACTS, WR)


def q(entry, storey, value, room="", refs=(), basis=""):
    return {"id": f"{entry}.{storey}.{room}", "entry": entry, "building": "B1", "storey": storey, "value": value,
            "unit": "m2", "room": room, "refs": list(refs), "basis": basis}


def walls(gf, ff):
    return [q(e, "gf", gf, "rooms") for e in ("e1", "e2", "e3")] + [q(e, "ff", ff, "rooms") for e in ("e1", "e2", "e3")]


WET_RIGHT = [q("e4", "gf", 4.0, "WC", ["P001:room/WC"], "printed area"),
             q("e4", "ff", 6.0, "", ["P002:room/BATH"], "printed area")]
WET_WRONG = [q("e4", "gf", 4.0, "WC", ["P001:room/WC"], "printed area")]      # the bath left out
SHORT = walls(100.0, 90.0)     # gf 100 each of board, finish, paint: 0.67 x 150; summed board + finish 1.33
RIGHT = walls(130.0, 90.0)     # gf 0.87, ff 0.94


def lining(qs):
    return FN.lining_findings(KS, NODES, qs, FRAME, WR)


# ---------------------------------------------------------------- A: each coat layer on its own
def test_w1123_a_board_and_finish_each_short_are_sent_back_layer_by_layer():
    """Fails on main: board 100 + finish 100 summed as one family (200 >= 0.6 x 150) and paint at 0.67 passed."""
    t = lining(SHORT)
    assert any(x.startswith("wall finishes on gf (base board: e1) come to 100.0 m2") for x in t), t
    assert any(x.startswith("wall finishes on gf (base finish: e2) come to 100.0 m2") for x in t)
    assert any(x.startswith("wall finishes on gf (paint: e3) come to 100.0 m2") for x in t)
    assert "under 80%" in t[0] and not [x for x in t if " on ff " in x]


def test_w1123_a_one_base_layer_keeps_the_family_name():
    ks = {**KS, "entries": [e for e in KS["entries"] if e["id"] != "e1"]}
    t = FN.lining_findings(ks, NODES, [x for x in SHORT if x["entry"] != "e1"], FRAME, WR)
    assert any(x.startswith("wall finishes on gf (base: e2)") for x in t)


def test_w1123_a_control_every_room_lined_is_quiet():
    assert lining(RIGHT) == []


# ---------------------------------------------------------------- G: printed wet rooms in the moisture ceiling
def test_w1123_the_printed_room_areas_carry_the_wet_rooms():
    assert ROOM_AREAS["gf"]["wet"] == [{"name": "WC", "area_m2": 4.0}]
    assert ROOM_AREAS["ff"]["wet"] == [{"name": "BATH", "area_m2": 6.0}]


def test_w1123_g_a_printed_wet_room_left_out_of_the_moisture_ceiling_is_sent_back():
    """Fails on main: no check named the printed wet rooms (F-012 r2 left the second floor shower room out)."""
    t = FN.wet_ceiling_findings(KS, NODES, WET_WRONG, ROOM_AREAS, ROOMS)
    assert len(t) == 1 and t[0].startswith("moisture-resistant ceilings on ff (e4) leave out printed wet rooms on "
                                           "P002: BATH 6 m2") and "P002:room/BATH" in t[0]


def test_w1123_g_two_rooms_of_one_name_need_two_quantities():
    ra = copy.deepcopy(ROOM_AREAS)
    ra["ff"]["wet"] = [{"name": "EN-SUITE", "area_m2": 3.0}, {"name": "EN-SUITE", "area_m2": 2.5}]
    one = [q("e4", "ff", 3.0, "EN-SUITE", ["P002:room/EN-SUITE"])]
    ff = lambda qs: [x for x in FN.wet_ceiling_findings(KS, NODES, qs, ra, ROOMS) if " on ff " in x]
    t = ff(one)
    assert len(t) == 1 and "EN-SUITE 2.5 m2" in t[0] and "EN-SUITE 3 m2" not in t[0]
    assert ff(one + [q("e4", "ff", 2.5, "", [], "en-suite 2 printed area")]) == []


def test_w1123_g_controls_quiet():
    assert FN.wet_ceiling_findings(KS, NODES, WET_RIGHT, ROOM_AREAS, ROOMS) == []
    no_mr = {**KS, "entries": [e for e in KS["entries"] if e["id"] != "e4"]}
    assert FN.wet_ceiling_findings(no_mr, NODES, WET_WRONG, ROOM_AREAS, ROOMS) == []        # no moisture entry
    assert FN.wet_ceiling_findings(KS, NODES, WET_WRONG, {}, ROOMS) == []                   # no printed rooms


# ---------------------------------------------------------------- send back in the call, then a code question
def test_w1123_both_ride_the_finishes_send_back():
    t = FN.finish_findings(KS, NODES, SHORT + WET_WRONG, FRAME, WR | ROOMS, ROOM_AREAS)
    assert any("(base board: e1)" in x for x in t) and any("leave out printed wet rooms" in x for x in t)
    quiet = FN.finish_findings(KS, NODES, RIGHT + WET_RIGHT, FRAME, WR | ROOMS, ROOM_AREAS)
    assert [x for x in quiet if x.startswith(("wall finishes", "moisture-resistant"))] == []   # B: no plain board here


def test_w1123_left_after_the_send_back_is_a_code_question_never_a_number():
    h = {"frame": FRAME, "wall_runs": WR, "room_areas": ROOM_AREAS, "room_grounds": ROOMS, "results": [],
         "quantities": copy.deepcopy(SHORT + WET_WRONG), "checks": [], "tags": [], "changelog": [], "questions": []}
    H8.settle(KS, NODES, h)
    qs = [x for x in h["questions"] if x.get("by") == "code"]
    assert any(x["kind"] == "wall_runs" and "(base finish: e2)" in x["text"] for x in qs)
    assert any(x["kind"] == "finishes" and "BATH 6 m2" in x["text"] for x in qs)
    assert [x["value"] for x in h["quantities"]] == [x["value"] for x in SHORT + WET_WRONG]       # rule 4
