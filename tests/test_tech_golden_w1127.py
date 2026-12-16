"""Technical golden set, W1.127 (ADR 0066; causes.md K57): check G for walls. Every printed wet room is named by the
moisture-resistant wall board, and the board in those rooms is at least 0.7 x their least wall area.

Golden bug (W1.124 F-012 houses r1 and r2; numbers only): the moisture-resistant wall line R68 (answer 225 m2) came
out 60 and 22 on the 3.1 wet area board node; no check held the MR wall board to the printed wet rooms (W1.123 G is
ceilings only). Replay found the WC, en-suites and shower room on a second entry (the 2.7.1 special board extra over,
basis "moisture board"), so the check counts both and is quiet there; it fires when a wet room is on neither.

Bench: the W1.107 house (gf height 2.5, ff 2.4; printed rooms gf LOUNGE, KITCHEN, HALL, WC 4 m2; ff BEDROOM 1,
BEDROOM 2, BATH 6 m2, LANDING). Least wall area: WC 4 x 2 x 2.5 = 20 m2, BATH 4 x sqrt 6 x 2.4 = 23.5 m2.
The answers are written by hand, no model.
"""
import copy

import pytest

from extract import house8 as H8
from extract.measurement import finishes as FN
from tests.test_tech_golden_w1107 import FACTS, FRAME, NODES, ROOMS, WR, ent

pytestmark = [pytest.mark.techgolden]

KS = {"job": "T-W1127", "buildings": [{"id": "B1"}], "questions": [], "entries": [
    ent("e1", "wall_finish.plasterboard_finish"), ent("e5", "wall_finish.plasterboard_extra_over")]}
ROOM_AREAS = FN.printed_room_areas(FACTS, WR)


def q(entry, storey, value, room="", refs=(), basis=""):
    return {"id": f"{entry}.{storey}.{room}", "entry": entry, "building": "B1", "storey": storey, "value": value,
            "unit": "m2", "room": room, "refs": list(refs), "basis": basis}


WC_OK = q("e5", "gf", 17.0, "WC", ["P001:room/WC"], "perimeter x height less the door")
BATH_OK = q("e5", "ff", 19.0, "BATH", ["P002:room/BATH"], "perimeter x height less the door")
RIGHT = [WC_OK, BATH_OK]
LEFT_OUT = [WC_OK]                                                        # the bath walls left out
SHORT = [q("e5", "gf", 10.0, "WC", ["P001:room/WC"], "one wall behind the WC pan"), BATH_OK]   # 10 of 20


def walls(ks, qs, ra=ROOM_AREAS):
    return FN.wet_wall_findings(ks, NODES, qs, ra, FRAME, ROOMS)


def test_w1127_a_printed_wet_room_left_out_of_the_mr_wall_board_is_sent_back():
    """Fails on main: no check named the printed wet rooms in the MR wall board."""
    t = [x for x in FN.finish_findings(KS, NODES, LEFT_OUT, FRAME, WR | ROOMS, ROOM_AREAS)
         if x.startswith("moisture-resistant wall board")]
    assert len(t) == 1 and t[0].startswith("moisture-resistant wall board on ff (e5) leaves out printed wet rooms on "
                                           "P002: BATH 6 m2") and "P002:room/BATH" in t[0]


def test_w1127_mr_wall_board_short_of_the_wet_rooms_least_walls_is_sent_back():
    """Fails on main: 10 m2 in a 4 m2 WC (least walls 20 m2) passed."""
    t = [x for x in FN.finish_findings(KS, NODES, SHORT, FRAME, WR | ROOMS, ROOM_AREAS)
         if x.startswith("moisture-resistant wall board")]
    assert len(t) == 1 and t[0].startswith("moisture-resistant wall board on gf (e5) in the printed wet rooms (WC) "
                                           "comes to 10.0 m2; their walls are at least 20.0 m2")
    assert "under 70%" in t[0]


def test_w1127_controls_quiet():
    assert walls(KS, RIGHT) == []                                                     # full cover
    no_mr = {**KS, "entries": [e for e in KS["entries"] if e["id"] != "e5"]}
    assert walls(no_mr, LEFT_OUT) == []                                               # no MR wall item listed
    assert walls(KS, LEFT_OUT, {}) == []                                              # no printed rooms


def test_w1127_the_area_bound_is_seventy_per_cent_of_a_square_room():
    assert walls(KS, [WC_OK, q("e5", "ff", 16.5, "BATH", ["P002:room/BATH"])]) == []          # 0.70 x 23.5 = 16.46
    t = walls(KS, [WC_OK, q("e5", "ff", 16.4, "BATH", ["P002:room/BATH"])])
    assert len(t) == 1 and " on ff " in t[0] and "23.5 m2" in t[0]


def test_w1127_the_f012_split_special_board_carries_the_wet_rooms_and_stays_quiet():
    """W1.124 F-012: the WC and bath walls on the 2.7.1 special board extra over (its rooms all wet, its basis says
    moisture board), the 3.1 wet area board elsewhere: one MR wall board, quiet."""
    ks = {**KS, "entries": KS["entries"] + [dict(ent("e6", "int_wall.stud_partition_extra_over"),
                                                 rooms=["WC", "BATH"])]}
    qs = [q("e6", "gf", 17.0, "WC", ["WR-P001"], "moisture board to the inside face"),
          q("e6", "ff", 19.0, "BATH", ["WR-P002"], "less the door"),
          q("e5", "gf", 12.0, "KITCHEN", [], "wet area board behind the sink")]
    assert sorted(FN.wet_wall_entries(ks, NODES, qs)) == ["e5", "e6"]
    assert walls(ks, qs) == []
    assert walls(KS, [qs[2]])                                   # the 3.1 board alone leaves the WC and bath out


def test_w1127_a_fire_board_extra_over_is_not_mr_wall_board():
    ks = {"entries": [dict(ent("e7", "int_wall.stud_partition_extra_over"), rooms=["LOUNGE", "HALL"])]}
    qs = [q("e7", "gf", 30.0, "HALL", [], "fire board to the escape route")]
    assert FN.wet_wall_entries(ks, NODES, qs) == {}
    assert walls(ks, qs) == []


def test_w1127_two_rooms_of_one_name_need_two_quantities():
    ra = copy.deepcopy(ROOM_AREAS)
    ra["ff"]["wet"] = [{"name": "EN-SUITE", "area_m2": 3.0}, {"name": "EN-SUITE", "area_m2": 2.5}]
    one = [WC_OK, q("e5", "ff", 16.0, "EN-SUITE (BED 1)", ["P002:room/EN-SUITE"])]
    t = walls(KS, one, ra)
    assert len(t) == 1 and "EN-SUITE 2.5 m2" in t[0]
    assert walls(KS, one + [q("e5", "ff", 15.0, "EN-SUITE (BED 2)", ["P002:room/EN-SUITE"])], ra) == []


def test_w1127_left_after_the_send_back_is_a_code_question_never_a_number():
    h = {"frame": FRAME, "wall_runs": WR, "room_areas": ROOM_AREAS, "room_grounds": ROOMS, "results": [],
         "quantities": copy.deepcopy(LEFT_OUT), "checks": [], "tags": [], "changelog": [], "questions": []}
    H8.settle(KS, NODES, h)
    qs = [x for x in h["questions"] if x.get("by") == "code"]
    assert any(x["kind"] == "finishes" and x["text"].startswith("moisture-resistant wall board on ff (e5)")
               and "BATH 6 m2" in x["text"] for x in qs)
    assert [x["value"] for x in h["quantities"]] == [x["value"] for x in LEFT_OUT]                    # rule 4
