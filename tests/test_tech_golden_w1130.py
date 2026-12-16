"""Technical golden set, W1.130 (ADR 0066; causes.md K59): implied rows v2: wall tiles in wet rooms where the job
tiles (else a question; I17), heating controls with a heating system (I18). A duct panel per wall-hung WC is v1's
I12: F-007's WCs are drawn as plain WCs, so the panels are a type gap, not a missing row (control below).

Golden bug (W1.129, runs-w1124; numbers only): F-007 R20 R21 wall tiles (87.3 + 18.8 m2), R23-R25 duct panels
(5 nr) and F-012 R140 heating controls (1 item) were not found: no entry in the inventory, no rule implied them.

Bench (invented, no firm data, no model): B1 gf and ff; a shower tray on ff, a wall-hung WC on gf and ff, wet UFH
on gf. Entries carry no quantity: the house measures or asks (rule 4).
"""
import json

import pytest

from extract import keyset as K
from extract import keyset_implies as I

pytestmark = [pytest.mark.techgolden]

DIC = json.loads(K.DICTIONARY.read_text(encoding="utf-8"))
NODES = K.dict_nodes(DIC)
TEXTS = {"P001": "x ground floor plan", "P002": "x first floor plan", "S010": "x spec"}


def _entry(eid, node, storeys=("gf",), page="P001"):
    n = NODES[node]
    return {"id": eid, "node": node, "group": n["group"], "element": n["element"], "outcome": "listed",
            "type": {"status": "confirmed", "page": page, "label": "x", "rung": "plan_label", "codes": [],
                     "axes": dict(n.get("type") or {})},
            "locator": {"page": page, "label": "x"}, "buildings": ["B1"], "storeys": list(storeys), "rooms": [],
            "rows": [], "unit": n["unit"], "flags": [], "page": None, "expect_count": None}


def _ks(entries):
    return {"schema": K.SCHEMA, "version": 1, "buildings": [{"id": "B1"}, {"id": "site"}], "schedules": [],
            "entries": list(entries), "questions": []}


def bench(*more):
    return _ks([_entry("e1", "sanitary.shower_tray_nr", ("ff",), "P002"),
                _entry("e2", "sanitary.wc_wall_hung_nr", ("gf", "ff")),
                _entry("e3", "heating.wet_ufh_m2", ("gf",))] + list(more))


def run(ks):
    added = K.REBUILDS["implies"][0](ks, DIC, {})
    probs = K.check_keyset(ks, DIC, {"rows": [], "schedules": []},
                           {p: {"text": t, "notes": ""} for p, t in TEXTS.items()})
    return added, {e["node"]: e for e in ks["entries"] if e.get("implied")}, probs


def test_w1130_the_table_is_a_new_version_and_v1_is_kept():
    assert I.TABLE.name == "implies.v2.json" and (I.TABLE.parent / "implies.v1.json").exists()
    v1 = I.load(I.TABLE.parent / "implies.v1.json")
    v2 = I.load()
    assert v2[:len(v1)] == v1 and [r["id"] for r in v2[len(v1):]] == ["I17", "I18"]
    assert I.check_table(v2, DIC) == []


# ---------------------------------------------------------------- I17: wall tiles only where the job tiles
def test_w1130_a_shower_in_a_job_that_tiles_implies_wall_tiles_on_its_storey():
    """Fails on main: v1 has no wall tile row."""
    _, made, probs = run(bench(_entry("e4", "floor_finish.tiles_tile", ("gf", "ff"))))
    t = made["wall_finish.tiles_tile"]
    assert t["storeys"] == ["ff"] and t["implied"]["by"] == ["e1"] and t["implied"]["pages"] == ["P002"]
    assert t["type"]["status"] == "to_confirm" and "quantity" not in t and probs == []


def test_w1130_no_tile_finish_drawn_asks_and_adds_no_entry():
    """Fails on main: nothing asked (F-007: wet rooms, no page names tiling)."""
    ks = bench()
    _, made, _ = run(ks)
    assert "wall_finish.tiles_tile" not in made
    q = [x for x in ks["questions"] if x["node"] == "wall_finish.tiles_tile"]
    assert len(q) == 1 and q[0]["kind"] == "other" and q[0]["entry"] is None and "no page draws or specifies" in q[0]["text"]
    run(ks)                                                          # rerun: still one question
    assert len([x for x in ks["questions"] if x["node"] == "wall_finish.tiles_tile"]) == 1


def test_w1130_control_wall_tiles_already_listed_adds_nothing():
    ks = bench(_entry("e4", "wall_finish.tiles_tile", ("ff",), "P002"))
    _, made, _ = run(ks)
    assert "wall_finish.tiles_tile" not in made and not [x for x in ks["questions"] if x["node"] == "wall_finish.tiles_tile"]


# ---------------------------------------------------------------- I12 (v1): a duct panel per wall-hung WC
def test_w1130_control_a_wall_hung_wc_implies_a_duct_panel_on_its_storeys_no_count():
    """v1's I12, kept in v2: passes on main and here."""
    _, made, _ = run(bench())
    d = made["sanitary.duct_panel_nr"]
    assert d["storeys"] == ["gf", "ff"] and d["implied"]["by"] == ["e2"] and "quantity" not in d


def test_w1130_control_a_plain_wc_implies_no_panel():
    ks = _ks([_entry("e1", "sanitary.wc_nr", ("gf",))])
    _, made, _ = run(ks)
    assert "sanitary.duct_panel_nr" not in made


# ---------------------------------------------------------------- I18: heating controls
def test_w1130_a_heating_system_implies_its_controls():
    """Fails on main."""
    _, made, probs = run(bench())
    c = made["heating.controls_item"]
    assert c["implied"]["by"] == ["e3"] and c["storeys"] == ["gf"] and probs == []


def test_w1130_control_controls_held_or_a_general_heating_sum_adds_nothing():
    for node in ("heating.controls_item", "heating.general_item", "heating.programmer_nr",
                 "heating.room_thermostat_nr", "heating.zone_controller_nr"):
        _, made, _ = run(bench(_entry("e9", node, ("gf",))))
        assert "heating.controls_item" not in made, node


def test_w1130_f007_shape_a_programmer_and_thermostats_listed_add_no_controls_item():
    """Manager review: F-007 lists a programmer (all) and room thermostats (gf, ff) beside radiators and UFH; a
    controls package on top would count the controls twice."""
    ks = _ks([_entry("e1", "heating.radiator_nr", ("ff",)), _entry("e2", "heating.wet_ufh_m2", ("gf",)),
              _entry("e3", "heating.programmer_nr", ("all",)), _entry("e4", "heating.room_thermostat_nr", ("gf", "ff"))])
    added, made, _ = run(ks)
    assert "heating.controls_item" not in made and added == []
