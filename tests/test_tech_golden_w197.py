"""Technical golden set, W1.97: implied companions (cause K32; tech-golden.md, golden bug register; ADR 0066, ADR 0079
IMPLIED). An invented bench house; node ids only: no firm's text, no model.

T-W197  a two-storey house: a front brick site wall, a buried water pipe, wet underfloor heating on the joisted first
        floor and on the ground floor screed, brick and block external walls with no foundation entry, a beam and
        block ground floor with nothing over it, plastic windows, basins and WCs, a gas pipework entry. On main no
        rule adds what these plainly need (F-012: 10 firm lines, F-007: 6, W1.96 cause A).
"""
import json

import pytest

from extract import keyset as K
from extract import keyset_implies as I

pytestmark = [pytest.mark.techgolden]

DIC = json.loads(K.DICTIONARY.read_text(encoding="utf-8"))
NODES = K.dict_nodes(DIC)
TEXTS = {"P001": "x ground floor plan", "P002": "x first floor plan", "P003": "x site plan", "S010": "x spec"}


def _entry(eid, node, storeys=("all",), page="P001", buildings=("B1",), outcome="listed"):
    n = NODES[node]
    return {"id": eid, "node": node, "group": n["group"], "element": n["element"], "outcome": outcome,
            "type": {"status": "confirmed", "page": page, "label": "x", "rung": "plan_label", "codes": [],
                     "axes": dict(n.get("type") or {})},
            "locator": {"page": page, "label": "x"}, "buildings": list(buildings), "storeys": list(storeys),
            "rooms": [], "rows": [], "unit": n["unit"], "flags": [], "page": None, "expect_count": None}


def _ks(entries):
    return {"schema": K.SCHEMA, "version": 1, "buildings": [{"id": "B1"}, {"id": "site"}], "schedules": [],
            "entries": list(entries), "questions": []}


def _bench():
    site = {"buildings": ("site",), "page": "P003"}
    return _ks([
        _entry("e1", "bnd_wall.brick_m", **site),
        _entry("e2", "water_main.pipe_m", page="S010", buildings=("site",)),
        _entry("e3", "heating.wet_ufh_m2", ("gf", "ff")),
        _entry("e4", "upper_floor.i_joist", ("ff",), page="P002"),
        _entry("e5", "ext_wall.brick", ("gf", "ff")),
        _entry("e6", "ext_wall.block", ("gf", "ff")),
        _entry("e7", "low_floor.beam_block", ("gf",)),
        _entry("e8", "ext_window.pvcu_m2", ("gf", "ff")),
        _entry("e9", "sanitary.basin_nr", ("gf",)),
        _entry("e10", "sanitary.wc_nr", ("ff",), page="P002"),
        _entry("e11", "gas.pipework_nr", ("gf",)),
    ])


def _run(ks):
    """The rebuild rule as `keyset.rebuild` runs it (the rule, then the double counts), then the key set check."""
    fn, _ = K.REBUILDS["implies"]
    added = fn(ks, DIC, {})
    dropped = [c["drop"] for c in K.resolve_conflicts(ks, DIC)]
    return added, dropped, K.check_keyset(ks, DIC, {"rows": [], "schedules": []},
                                          {p: {"text": t, "notes": ""} for p, t in TEXTS.items()})


def _made(ks):
    return {e["node"]: e for e in ks["entries"] if e.get("implied")}


def test_w197_every_companion_of_the_bench_house_is_listed_as_a_question():
    ks = _bench()
    added, dropped, probs = _run(ks)
    assert probs == [] and dropped == []
    made = _made(ks)
    assert sorted(made) == sorted([
        "bnd_wall.excavate_m", "bnd_wall.footing_concrete_m", "bnd_wall.dispose_m3", "water_main.trench_m",
        "upper_floor.ufh_board_extra_over", "fnd.strip_m", "low_floor.build_up_m2", "ext_window.board_m",
        "cold_water.point_nr", "gas.point_nr", "heating.controls_item"])                # W1.130: I19
    assert sorted(added, key=lambda x: int(x[1:])) == sorted((e["id"] for e in made.values()), key=lambda x: int(x[1:]))
    for e in made.values():                         # listed, type to confirm, a question naming the parent; no quantity
        assert e["outcome"] == "listed" and e["type"]["status"] == "to_confirm"
        assert "quantity" not in e and e["implied"]["reason"].startswith("implied by e")
        q = [q for q in ks["questions"] if q["entry"] == e["id"] and q["kind"] == "type"]
        assert len(q) == 1 and all(f"{p}" in q[0]["text"] for p in e["implied"]["by"])


def test_w197_companions_sit_where_their_parent_does():
    ks = _bench()
    _run(ks)
    made = _made(ks)
    assert made["bnd_wall.excavate_m"]["buildings"] == ["site"]
    assert made["water_main.trench_m"]["implied"]["by"] == ["e2"]
    # wet UFH on gf (a screed) and ff (joists): the grooved board only where the joists are
    assert made["upper_floor.ufh_board_extra_over"]["storeys"] == ["ff"]
    # the foundation under the ground floor external walls, citing both walls
    assert made["fnd.strip_m"]["storeys"] == ["gf"] and made["fnd.strip_m"]["implied"]["by"] == ["e5", "e6"]
    # one cold water point entry for all the water fittings, on their storeys
    cw = made["cold_water.point_nr"]
    assert cw["storeys"] == ["gf", "ff"] and cw["implied"]["by"] == ["e9", "e10"]


def test_w197_control_a_companion_already_held_adds_nothing():
    ks = _bench()
    ks["entries"] += [_entry("e20", "bnd_wall.excavate_m", buildings=("site",), page="P003"),
                      _entry("e21", "fnd.concrete_m", ("gf",)),                      # a foundation held: no strip
                      _entry("e22", "low_floor.insulation", ("gf",)),                # a floor build-up held
                      _entry("e23", "ext_window.board_m", ("gf", "ff")),
                      _entry("e24", "cold_water.point_nr", ("gf", "ff")),   # W1.120: held on the parents' storeys
                      _entry("e25", "gas.point_nr", ("gf",)),
                      _entry("e26", "water_main.trench_m", buildings=("site",), page="S010"),
                      _entry("e27", "upper_floor.ufh_board_extra_over", ("ff",), page="P002"),
                      _entry("e28", "bnd_wall.footing_concrete_m", buildings=("site",), page="P003"),
                      _entry("e29", "bnd_wall.dispose_m3", buildings=("site",), page="P003"),
                      _entry("e30", "heating.controls_item", ("gf", "ff"))]               # W1.130: I19 held
    before = len(ks["entries"])
    added, _, probs = _run(ks)
    assert added == [] and len(ks["entries"]) == before and probs == []


def test_w197_a_parent_kept_only_as_a_question_implies_nothing():
    ks = _ks([_entry("e1", "water_main.pipe_m", buildings=("site",), page="S010")])
    ks["entries"][0] |= {"outcome": "question", "counted_in": None}
    ks["entries"][0]["type"]["rung"] = "usual"
    assert K.REBUILDS["implies"][0](ks, DIC, {}) == []


def test_w197_ufh_on_a_screed_ground_floor_needs_no_grooved_board():
    ks = _ks([_entry("e1", "heating.wet_ufh_m2", ("gf",)), _entry("e2", "upper_floor.i_joist", ("ff",)),
              _entry("e3", "heating.controls_item", ("gf",))])                         # W1.130: I19 held
    assert K.REBUILDS["implies"][0](ks, DIC, {}) == []


def test_w197_a_gas_main_on_site_implies_a_point_in_the_house():
    ks = _ks([_entry("e1", "gas_main.pipe_m", buildings=("site",), page="P003")])
    added, _, probs = _run(ks)
    e = _made(ks)["gas.point_nr"]
    assert added == [e["id"]] and e["buildings"] == ["B1"] and probs == []


def test_w197_the_table_names_dictionary_nodes_and_every_row_is_in_the_rules_register():
    rows = I.load()
    assert I.check_table(rows, DIC) == []
    reg = (K.METHOD.parents[3] / "architecture" / "design" / "rules-register.md").read_text(encoding="utf-8")
    for r in rows:
        assert f"| {r['id']} " in reg, r["id"]
        assert NODES[r["companion"]]["element"].startswith(r["nrm"])


def test_w197_a_bad_table_is_refused():
    bad = [{"id": "I1", "parents": ["bnd_wall.brick_m"], "companion": "bnd_wall.no_such_node", "unless": [],
            "why": "x", "nrm": "8.4.2"}]
    with pytest.raises(ValueError):
        I.implied_companions(_bench(), DIC, {}, bad)
