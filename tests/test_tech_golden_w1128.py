"""Technical golden set, W1.128 (ADR 0066; causes.md K58): room-size questions only where a size is measured, a
room code sized is sent back naming its size, and a lift is no finish room.

Golden bug (W1.124 houses, W1.126 diagnosis; numbers only): the W1.73 rule asked "no size measured for X" for every
room an entry lists that no quantity names, whatever the unit. Count entries carry rooms as where their items are
(doors, sockets, detectors, radiators: one total, no room tag), so F-007 got 36/38 and F-012 17/16 questions, 43
of 53 (r1) false; three one-room m2 entries measured with no room tag too. F-012: the CHANGING ROOM code sized
(RS-P334, 6.48 m2) was asked as if unsized; the GARTEC LIFT sat in a skirting paint entry's rooms.

Bench (invented, no firm data, no model): gf rooms KITCHEN, HALL, CHANGING ROOM (code sized RS-P001-R03), STORE,
LIFT. Entries: radiators (nr, rooms KITCHEN, HALL), a one-room garage ceiling insulation (m2), skirting paint (m2,
rooms KITCHEN, HALL, CHANGING ROOM, STORE, LIFT).
"""
import pytest

from extract import house8 as H8
from extract import keyset_rules as R
from extract.measurement import finishes as FN
from tests.test_tech_golden_w173 import DIC, _inp, _ks
from tests.test_tech_golden_w1107 import NODES

pytestmark = [pytest.mark.techgolden]


def ent(i, node, rooms):
    return {"id": i, "node": node, "group": NODES[node]["element"], "outcome": "listed", "unit": NODES[node]["unit"],
            "buildings": ["B1"], "storeys": ["gf"], "rooms": list(rooms), "locator": {"page": "P001"},
            "type": {"status": "confirmed"}}


KS = {"job": "T-W1128", "buildings": [{"id": "B1"}], "questions": [], "entries": [
    ent("e1", "heating.radiator_nr", ["KITCHEN", "HALL"]),
    ent("e2", "upper_floor.mineral_wool_insulation", ["GARAGE"]),
    ent("e3", "floor_finish.skirting_paint_m2", ["KITCHEN", "HALL", "CHANGING ROOM", "STORE", "LIFT"])]}
GROUNDS = {"RS-P001-R03": {"id": "RS-P001-R03", "name": "CHANGING ROOM", "area_m2": 6.48, "perimeter_m": 10.44}}
ROOM_AREAS = {"gf": {"sheet": "P001", "area_m2": 40.0, "rooms": 3,
                     "printed": [{"name": "CHANGING ROOM", "area_m2": 5.8}]}}


def q(entry, value, room=None):
    return {"id": f"{entry}.{room}", "entry": entry, "building": "B1", "storey": "gf", "value": value,
            "unit": NODES[[e for e in KS["entries"] if e["id"] == entry][0]["node"]]["unit"], "room": room,
            "refs": [], "basis": ""}


WRONG = [q("e1", 6.0), q("e2", 13.4), q("e3", 2.0, "KITCHEN"), q("e3", 1.5, "HALL")]   # changing room, store left out
RIGHT = WRONG + [q("e3", 0.9, "CHANGING ROOM"), q("e3", 0.4, "STORE")]


def settle(qs):
    h = {"frame": [], "wall_runs": {}, "room_areas": ROOM_AREAS, "room_grounds": GROUNDS, "quantities": list(qs),
         "results": [{"entry": e["id"], "outcome": "measured"} for e in KS["entries"]], "questions": []}
    H8.settle(KS, NODES, h)
    return {x["entry"]: x["text"] for x in h["questions"] if x.get("kind") == "room_size"}


# ---------------------------------------------------------------- 1: only where a size is measured
def test_w1128_a_count_entry_is_never_asked_a_room_size():
    """Fails on main: radiators (one total, no room tag) asked for KITCHEN and HALL."""
    assert "e1" not in settle(WRONG)


def test_w1128_a_one_room_entry_with_an_untagged_quantity_covers_its_room():
    """Fails on main: the garage ceiling insulation measured (13.4 m2) but asked for GARAGE."""
    assert "e2" not in settle(WRONG)


# ---------------------------------------------------------------- 2: a room code sized is named with its size
def test_w1128_a_room_code_sized_left_out_names_its_size_in_the_send_back():
    """Fails on main: no send-back; the code question asked for a size code already held."""
    t = [x for x in FN.finish_findings(KS, NODES, WRONG, [], GROUNDS, ROOM_AREAS) if "CHANGING ROOM" in x]
    assert len(t) == 1 and "RS-P001-R03 perimeter 10.44 m, area 6.48 m2" in t[0] and "printed 5.8 m2 on P001" in t[0]
    assert "STORE" not in t[0]                                     # no ground: no send-back for it
    assert "code holds its size" in settle(WRONG)["e3"]


def test_w1128_control_a_room_with_no_size_anywhere_stays_the_bare_question():
    gr = settle(WRONG)
    no_ground = settle([x for x in WRONG] + [q("e3", 0.9, "CHANGING ROOM")])
    assert "no size measured for STORE on P001" in no_ground["e3"]
    assert "e3" in gr


def test_w1128_control_every_room_named_is_quiet():
    assert settle(RIGHT) == {}
    assert [x for x in FN.finish_findings(KS, NODES, RIGHT, [], GROUNDS, ROOM_AREAS) if "code holds" in x] == []


# ---------------------------------------------------------------- 4: a lift is no finish room
def test_w1128_a_lift_in_an_entry_s_rooms_is_never_asked():
    """Fails on main: LIFT asked with the other rooms."""
    assert "LIFT" not in settle(WRONG)["e3"] and "LIFT" not in settle(RIGHT).get("e3", "")


def test_w1128_the_inventory_never_puts_a_lift_shaft_or_void_in_a_finish_room_list():
    """Fails on main: room_finishes put every room of the plan, a lift too, in the skirting paint entry."""
    assert [R.room_kind(x) for x in ("GARTEC LIFT", "LIFT APERTURE", "riser", "SHAFT", "void over hall")] == ["none"] * 5
    assert R.room_kind("WC") == "wet" and R.room_kind("LANDING") == "dry"
    _, inp = _inp()
    inp["rooms"]["P001"] = inp["rooms"]["P001"] + ["GARTEC LIFT"]
    ks = _ks([])
    R.room_finishes(ks, DIC, inp)
    listed = [r for e in ks["entries"] for r in e.get("rooms") or []]
    assert listed and "GARTEC LIFT" not in listed


# ---------------------------------------------------------------- the keyed draft: a lift goes with the dry rooms
def test_w1128_the_draft_split_puts_a_lift_with_the_dry_rooms():
    from extract import keyed as KD
    e = {"node": "floor_finish.unspecified_finish", "type": {}}
    qs = [{"id": "a", "room": "WC"}, {"id": "b", "room": "KITCHEN"}, {"id": "c", "room": "GARTEC LIFT"}]
    assert KD.room_kinds(e, qs) == {"a": "wet", "b": "dry", "c": "dry"}
    only = [{"id": "a", "room": "WC"}, {"id": "c", "room": "GARTEC LIFT"}]      # the lift the only non-wet room
    assert KD.room_kinds(e, only) == {"a": "wet", "c": "dry"}
    assert KD.room_kinds(e, [{"id": "c", "room": "LIFT"}]) == {}                 # one kind: no split
