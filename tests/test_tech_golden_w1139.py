"""Technical golden set, W1.139 (ADR 0066; causes.md K62): a printed room joins its vector room by label word and
printed area, so the finishes checks know its perimeter.

Golden bug (W1.136 to W1.138, F-012 W1.135 houses; numbers only): every F-012 room prints its area, and the wall
runs' vector rooms carry the same label and area among their words ("BEDROOM Area: 17.1m²"), yet code matched rooms
by the whole word string, so BEDROOM 1 to 4, the four EN-SUITEs, LANDING, HALL ... had no code perimeter: 873/995 m2
of wall finish code could not hold to a room.

Bench (invented, no firm data, no model): ff plan P002 (wall runs WR-P002), printed rooms BEDROOM 1 17.1, BEDROOM 4
12.1, EN-SUITE 3.8, EN-SUITE 9.2, BEDROOM 2 29.8; vector rooms r1 (BEDROOM 17.1, traced 16.53), r2 (BEDROOM 12.1,
traced 11.51), r3 (EN-SUITE 3.8, traced 3.64), r4 (EN-SUITE 9.2, traced 8.46), r5 (BEDROOM 29.8 traced 70.3: two
rooms through a wide opening; not joined).
"""
import pytest

from extract.measurement import finishes as FN
from tests.test_tech_golden_w1107 import NODES

pytestmark = [pytest.mark.techgolden]

WR = {"WR-P002": {"basis": "vector", "storey": "ff", "lining_face_m": 80.0}}
GROUNDS = {
    "WR-P002/r1": {"area_m2": 16.53, "perimeter_m": 16.3, "words": ["BEDROOM", "Area:", "17.1m²"]},
    "WR-P002/r2": {"area_m2": 11.51, "perimeter_m": 15.3, "words": ["BEDROOM", "Area:", "12.1m²", "WARDROBE"]},
    "WR-P002/r3": {"area_m2": 3.64, "perimeter_m": 8.0, "words": ["EN-SUITE", "Area:", "3.8m²"]},
    "WR-P002/r4": {"area_m2": 8.46, "perimeter_m": 13.6, "words": ["EN-SUITE", "Area:", "9.2m²"]},
    "WR-P002/r5": {"area_m2": 70.31, "perimeter_m": 69.86, "words": ["D-05", "BEDROOM", "Area:", "29.8m²"]}}
ROOM_AREAS = {"ff": {"sheet": "P002", "area_m2": 72.0, "rooms": 5, "printed": [
    {"name": "BEDROOM 1", "area_m2": 17.1}, {"name": "BEDROOM 4", "area_m2": 12.1}, {"name": "EN-SUITE", "area_m2": 3.8},
    {"name": "EN-SUITE", "area_m2": 9.2}, {"name": "BEDROOM 2", "area_m2": 29.8}]}}
KS = {"job": "T-W1139", "buildings": [{"id": "B1"}], "questions": [], "entries": [
    {"id": "e1", "node": "wall_finish.plasterboard_finish", "outcome": "listed", "unit": "m2", "storeys": ["ff"]}]}


def q(room, basis, refs=()):
    return {"id": f"q.{room}", "entry": "e1", "storey": "ff", "room": room, "value": 30.0, "unit": "m2",
            "basis": basis, "refs": list(refs)}


def joined():
    return {r["id"]: r["joined"]["name"] for r in FN.code_rooms(GROUNDS, WR, ROOM_AREAS) if r.get("joined")}


def test_w1139_printed_rooms_join_their_vector_rooms_by_label_word_and_area():
    """Fails on main: code_rooms has no join (no printed name on any vector room)."""
    assert joined() == {"WR-P002/r1": "BEDROOM 1", "WR-P002/r2": "BEDROOM 4", "WR-P002/r3": "EN-SUITE",
                        "WR-P002/r4": "EN-SUITE"}


def test_w1139_control_a_traced_room_far_off_its_printed_area_is_not_joined():
    assert "WR-P002/r5" not in joined()                          # 70.3 traced vs 29.8 printed: two rooms joined
    assert FN.JOIN_TOL == 0.15


def test_w1139_an_assumed_perimeter_of_a_joined_room_is_sent_back_with_the_code_room():
    """Fails on main: BEDROOM 1 had no code room by name, so F stayed quiet."""
    t = FN.perimeter_findings(KS, NODES, [q("BEDROOM 1", "perimeter assumed 17 m x height")], GROUNDS, WR, ROOM_AREAS)
    assert len(t) == 1 and "WR-P002/r1 perimeter 16.30 m" in t[0]


def test_w1139_control_same_named_rooms_are_not_told_apart_by_guess():
    t = FN.perimeter_findings(KS, NODES, [q("EN-SUITE (BED 1)", "perimeter assumed 8 m x height")], GROUNDS, WR,
                              ROOM_AREAS)
    assert t == []                                               # two EN-SUITEs joined: which one is not guessed


def test_w1139_control_quiet_when_the_quantity_cites_the_code_room_or_no_printed_areas():
    assert FN.perimeter_findings(KS, NODES, [q("BEDROOM 1", "perimeter assumed", ["WR-P002/r1"])], GROUNDS, WR,
                                 ROOM_AREAS) == []
    assert FN.perimeter_findings(KS, NODES, [q("BEDROOM 1", "perimeter assumed 17 m")], GROUNDS, WR, None) == []
