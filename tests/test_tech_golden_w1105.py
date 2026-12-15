"""Technical golden set, W1.105: four inventory causes of the W1.104 gap list (tech-golden.md, golden bug register;
ADR 0066). Invented bench houses; node ids only: no firm's text, no model.

T-W1105-K40  twins from the dictionary: a lift listed per lift and as one sum, a distribution board beside the
             consumer unit, in one building. On main `keyset.TWIN_NODES` held the consumer unit pair only, so both
             stayed listed (ours 2, drawn 1).
T-W1105-K41  a wet room with boarded walls and ceilings: no moisture-resistant board entry on main (F-012: 4 lines).
T-W1105-K42  a shower tray with no screen, a bath frame with no bath: on main no rule adds either (F-012: 2 lines).
T-W1105-K43  a door schedule row whose notes say "french door": on main a single room door (F-012: 2 lines).
"""
import copy
import json

import pytest

from extract import keyset as K
from extract import keyset_implies as I
from extract.keyset_rules import door_node

pytestmark = [pytest.mark.techgolden]

DIC = json.loads(K.DICTIONARY.read_text(encoding="utf-8"))
NODES = K.dict_nodes(DIC)
TEXTS = {"P001": "x ground floor plan", "P002": "x first floor plan", "S010": "x spec"}


def _entry(eid, node, storeys=("all",), page="P001", buildings=("B1",), outcome="listed"):
    n = NODES[node]
    return {"id": eid, "node": node, "group": n["group"], "element": n["element"], "outcome": outcome,
            "type": {"status": "confirmed", "page": page, "label": "x", "rung": "plan_label", "codes": [],
                     "axes": dict(n.get("type") or {})},
            "locator": {"page": page, "label": "x"}, "buildings": list(buildings), "storeys": list(storeys),
            "rooms": [], "rows": [], "unit": n["unit"], "flags": [], "page": None, "expect_count": None}


def _ks(entries):
    return {"schema": K.SCHEMA, "version": 1, "buildings": [{"id": "B1"}, {"id": "B2"}, {"id": "site"}],
            "schedules": [], "entries": list(entries), "questions": []}


def _check(ks):
    return K.check_keyset(ks, DIC, {"rows": [], "schedules": []},
                          {p: {"text": t, "notes": ""} for p, t in TEXTS.items()})


def _implies(ks):
    """The rebuild rule as `keyset.rebuild` runs it (the rule, then the double counts), then the key set check."""
    fn, _ = K.REBUILDS["implies"]
    added = fn(ks, DIC, {})
    dropped = [c["drop"] for c in K.resolve_conflicts(ks, DIC)]
    return added, dropped, _check(ks)


def _made(ks):
    return {e["node"]: e for e in ks["entries"] if e.get("implied")}


# ------------------------------------------------------------------------------------------------ K40: twins
def _lift_and_boards():
    return _ks([_entry("e1", "lift.platform_nr"), _entry("e2", "lift.platform_item"),
                _entry("e3", "mains_dist.consumer_unit_nr", ("gf",)),
                _entry("e4", "mains_dist.distribution_board_nr", ("gf",))])


def test_w1105_k40_every_dictionary_twin_is_one_item_counted_twice():
    ks = _lift_and_boards()
    done = K.resolve_conflicts(ks, DIC)                         # main: none (TWIN_NODES had the consumer unit only)
    assert sorted((c["keep"], c["drop"]) for c in done) == [("e1", "e2"), ("e3", "e4")]
    by = {e["id"]: e for e in ks["entries"]}
    assert by["e2"]["outcome"] == "question" and by["e2"]["counted_in"] == "e1"
    assert by["e4"]["outcome"] == "question" and by["e4"]["counted_in"] == "e3"
    assert _check(ks) == [] and K.resolve_conflicts(ks, DIC) == []                 # once only


def test_w1105_k40_the_twins_are_read_from_the_dictionary_marks():
    pairs = K.twin_pairs(DIC)
    assert ("mains_dist.consumer_unit_nr", "power.consumer_unit_nr") in pairs
    assert ("lift.platform_nr", "lift.platform_item") in pairs
    assert pairs == [(n["twin_of"], i) for i, n in NODES.items() if n.get("twin_of")]
    dic = copy.deepcopy(DIC)                                    # a mark taken away: no longer a twin
    for g in dic["groups"]:
        for el in g["elements"]:
            for n in el["nodes"]:
                if n["id"] == "lift.platform_item":
                    n.pop("twin_of", None)
    ks = _lift_and_boards()
    assert [(c["keep"], c["drop"]) for c in K.twins(ks, dic)] == [("e3", "e4")]


def test_w1105_k40_another_building_or_storey_is_another_item():
    ks = _lift_and_boards()
    ks["entries"][1]["buildings"] = ["B2"]
    ks["entries"][3]["storeys"] = ["ff"]
    assert K.twins(ks, DIC) == []
    assert any("one consumer unit on two nodes" in p for p in _check(_lift_and_boards()))  # the check still refuses


# ------------------------------------------------------------------------------------- K41: wet room board
def _wet_house():
    return _ks([_entry("e1", "sanitary.shower_tray_nr", ("ff",), page="P002"),
                _entry("e2", "sanitary.wc_nr", ("gf", "ff")),
                _entry("e3", "ceiling.plasterboard_board", ("gf", "ff")),
                _entry("e4", "wall_finish.plasterboard_board", ("gf", "ff"))])


def test_w1105_k41_a_boarded_wet_room_takes_moisture_board_on_ceiling_and_walls():
    ks = _wet_house()
    added, dropped, probs = _implies(ks)
    assert probs == [] and dropped == []
    made = _made(ks)
    for node in ("ceiling.moisture_plasterboard_board", "wall_finish.plasterboard_extra_over"):
        e = made[node]                                          # main: neither
        assert e["outcome"] == "listed" and e["type"]["status"] == "to_confirm" and "quantity" not in e
        assert e["buildings"] == ["B1"] and e["storeys"] == ["ff"] and e["implied"]["by"] == ["e1"]
        assert any(q["entry"] == e["id"] and q["kind"] == "type" for q in ks["questions"])


def test_w1105_k41_no_board_no_wet_fitting_or_already_held_adds_nothing():
    ks = _wet_house()                                           # a WC and a basin alone make no wet room
    ks["entries"][0] = _entry("e1", "sanitary.basin_nr", ("ff",))
    _implies(ks)
    assert not {"ceiling.moisture_plasterboard_board", "wall_finish.plasterboard_extra_over"} & set(_made(ks))
    ks = _wet_house()                                           # nothing boarded: nothing to upgrade
    ks["entries"] = ks["entries"][:2]
    _implies(ks)
    assert not {"ceiling.moisture_plasterboard_board", "wall_finish.plasterboard_extra_over"} & set(_made(ks))
    ks = _wet_house()                                           # the inventory already holds both
    ks["entries"] += [_entry("e5", "ceiling.moisture_plasterboard_extra_over", ("ff",)),
                      _entry("e6", "wall_finish.tile_backer_board", ("ff",))]
    _implies(ks)
    assert not {"ceiling.moisture_plasterboard_board", "wall_finish.plasterboard_extra_over"} & set(_made(ks))


# --------------------------------------------------------------------------------- K42: screen, bath count
def test_w1105_k42_a_shower_tray_takes_a_screen_and_a_bath_frame_a_bath():
    ks = _ks([_entry("e1", "sanitary.shower_tray_nr", ("ff",)), _entry("e2", "sanitary.bath_frame_item", page="S010")])
    _, _, probs = _implies(ks)
    assert probs == []
    made = _made(ks)                                            # main: neither
    assert made["san_anc.shower_screen_nr"]["implied"]["by"] == ["e1"]
    assert made["sanitary.bath_nr"]["implied"]["by"] == ["e2"]
    assert made["sanitary.bath_nr"]["storeys"] == ["all"]


def test_w1105_k42_a_bath_already_counted_is_not_added_again():
    ks = _ks([_entry("e1", "sanitary.bath_nr", ("ff",)), _entry("e2", "sanitary.bath_panel_nr", ("ff",))])
    _implies(ks)
    assert "sanitary.bath_nr" not in _made(ks)
    assert [e["node"] for e in ks["entries"]].count("sanitary.bath_nr") == 1


def test_w1105_k42_k41_rows_are_in_the_table_and_name_dictionary_nodes():
    rows = {r["id"]: r for r in I.load()}
    assert {"I13", "I14", "I15", "I16"} <= set(rows)
    assert I.check_table(list(rows.values()), DIC) == []


# --------------------------------------------------------------------------------------- K43: french door
def _row(notes, fire="FD30", location="LIVING AREA"):
    return {"cells": {"Door No.": "D 05", "Location": location, "Size": "1750 x 2040", "Fire rated": fire,
                      "Notes": notes}, "axes": {"location": location, "fire": fire}}


@pytest.mark.parametrize("notes, node", [
    ("timber french door with smoke seals", "int_door.room_pair_fd30"),      # main: int_door.room_fd30
    ("French doors to garden room", "int_door.room_pair_fd30"),
    ("double doors", "int_door.room_pair_fd30"),
    ("pair of glazed doors", "int_door.room_pair_fd30"),
    ("single leaf, vision panel", "int_door.room_fd30"),
])
def test_w1105_k43_a_french_door_is_a_pair(notes, node):
    assert door_node(_row(notes)) == node


def test_w1105_k43_no_fire_rating_and_store_doors_keep_their_kind():
    assert door_node(_row("french door", fire="-")) == "int_door.room_pair_none"
    assert door_node(_row("double doors", location="STORE")) == "int_door.cupboard_or_store_fd30"
