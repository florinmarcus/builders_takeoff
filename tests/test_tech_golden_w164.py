"""Technical golden set, W1.64: the F-002 deep dive's inventory and draft losses, each on an invented box house
(tech-golden.md, golden bug register; ADR 0066). Numbers and node ids only: no firm's text, no model.

R6, R20  an extension to an existing house: 7.1 entries in nr, item, m2 and 2.5.1 entries in m2, nr only; the
         walls' joint to the old house and the dpc and trays a section prints (by length) were never listed
R32      a glazed roof against the house wall with no abutment flashing (2.3.2 m); no "lean-to" word printed
R41, R42 a screed printed on the section; the floor held only on the unnamed finish node (3.2.1 m2)
R46      no skirting on any storey; a painted skirting with no decoration (3.2.1 m, m2)
R50      the house measured the wall finish room by room, the draft summed wet rooms and the rest in one line (3.1.1)
"""
import json

import pytest

from extract import fillcheck as F
from extract import keyed as KD
from extract import keyset as K
from tests.test_tech_golden_w159 import FINISHES, _entry, _ks, _page

pytestmark = [pytest.mark.techgolden]

DIC = json.loads(K.DICTIONARY.read_text(encoding="utf-8"))
NODES = K.dict_nodes(DIC)

# ---------- the box: a 4 x 3 m single storey extension on the back of an existing two storey house ----------

SECTION_NOTES = "100 mm facing brick, 100 mm cavity, 100 mm block.\nDPC 150 mm above ground level.\n" \
                "Cavity tray over the new opening.\n65 mm sand and cement screed on insulation."
PLAN_NOTES = "New walls toothed and bonded into the existing wall.\nForm new opening in the existing rear wall."


def _job(section_notes=SECTION_NOTES, plan_notes=PLAN_NOTES, roof_notes="Glazed roof to the extension."):
    pages = [_page("P001", "Proposed Ground Floor Plan", notes=plan_notes),
             _page("P002", "Proposed Section A-A", kind="section", notes=section_notes),
             _page("P003", "Proposed Roof Plan", kind="roof_plan", notes=roof_notes)]
    inp = {"pages": pages, "specs": [], "rows": {"rows": []},
           "texts": {p["ref"]: {"text": "", "notes": p["notes"]} for p in pages},
           "rooms": {"P001": ["KITCHEN", "DINING", "WC"]}}
    return pages, inp


# what the F-002 inventory held, by unit: 2.5.1 in m2, nr, nr; 7.1 in nr, item, m2; a glazed roof; one floor finish
HELD = FINISHES[1:] + [
    _entry("f1", "floor_finish.unspecified_finish", storeys=("all",)),
    _entry("w1", "ext_wall.brick", page="P002"), _entry("w2", "ext_wall.lintel_nr", page="P002"),
    _entry("w3", "ext_wall.weep_vent_nr", page="P002"),
    _entry("a1", "alter.form_wall_opening_nr"), _entry("a2", "alter.strip_out_item"),
    _entry("a3", "alter.make_good_wall_m2"),
    _entry("r1", "rooflight.glazed_roof", page="P003", storeys=("roof",))]

GAPS = ["skirting: storey gf drawn with rooms, no skirting entry or question (3.2.1 m)",
        "glazed roof meets a wall: no abutment flashing entry (2.3.2 m)",
        "new external walls meet an existing building: no junction entry (7.1.1 or 2.5.1 m)",
        "printed 2.5.1 m: 'dpc' on P002, no entry or question on a 2.5.1 node in m",
        "printed 7.1.1 m: 'toothed' on P001, no entry or question on a 7.1.1 node in m",
        "printed 3.2.1 m2: 'screed' on P002, no entry or question on a 3.2.1 node in m2"]


def _gaps(misses):
    return [m for m in misses if m in GAPS or m.startswith(("skirting:", "printed ", "glazed roof", "new external"))]


def test_w164_old_inventory_by_unit_is_named_six_times():
    """Old code: none of these is a test 1 miss, so the house ran and the six firm lines were lost silently."""
    pages, inp = _job()
    rep = F.fill_check(pages, inp, _ks(HELD), DIC)
    assert _gaps(rep["misses"]) == GAPS
    assert rep["implied"]["glazed_roof_abutment"] == {"pages": ["P003"], "held": False}
    assert rep["implied"]["existing_wall_junction"] == {"page": "P001", "word": "toothed", "held": False}
    assert {k: v["held"] for k, v in rep["printed"].items()} == {"2.5.1 m": False, "7.1.1 m": False,
                                                                 "3.2.1 m2": False}
    assert rep["skirting"] == {"gf": []}
    assert not rep["passes"]


def test_w164_the_entries_in_the_unit_each_rule_needs_hold_every_gap():
    pages, inp = _job()
    ok = HELD + [_entry("x1", "roof_cover.flashing_m", page="P003", storeys=("roof",)),
                 _entry("x2", "alter.tooth_bond_m"), _entry("x3", "ext_wall.dpc_m", page="P002"),
                 _entry("x4", "floor_finish.sand_cement_screed", page="P002"),
                 _entry("x5", "floor_finish.unspecified_skirting_m", storeys=("all",)) | {"outcome": "question"},
                 _entry("x6", "floor_finish.skirting_paint_m2", storeys=("all",)) | {"outcome": "question"}]
    rep = F.fill_check(pages, inp, _ks(ok), DIC)
    assert _gaps(rep["misses"]) == []
    assert rep["skirting"] == {"gf": ["floor_finish.skirting_paint_m2", "floor_finish.unspecified_skirting_m"]}


def test_w164_a_painted_skirting_needs_its_decoration():
    pages, inp = _job()
    ks = _ks(HELD + [_entry("x5", "floor_finish.timber_skirting_m")])
    assert "skirting: a painted kind listed, no skirting decoration entry or question (3.2.1 m2)" in \
        F.fill_check(pages, inp, ks, DIC)["misses"]
    tile = _ks(HELD + [_entry("x5", "floor_finish.tile_skirting_m")])
    assert not [m for m in F.fill_check(pages, inp, tile, DIC)["misses"] if m.startswith("skirting")]


def test_w164_nothing_printed_and_no_old_house_asks_for_nothing():
    """Drawings only: no words, no glazed roof, no alteration, no rooms -> none of the new misses."""
    pages, inp = _job(section_notes="", plan_notes="", roof_notes="")
    inp["rooms"] = {}
    new = FINISHES + [_entry("w1", "ext_wall.brick", page="P002"), _entry("r1", "roof_cover.clay_tile", page="P003")]
    rep = F.fill_check(pages, inp, _ks(new), DIC)
    assert _gaps(rep["misses"]) == [] and rep["printed"] == {} and rep["implied"] == {}


def test_w164_a_line_saying_no_new_work_is_no_printed_item():
    pages, inp = _job(section_notes="Existing DPC retained.\nNo screed.", plan_notes="", roof_notes="")
    inp["rooms"] = {}
    assert F.fill_check(pages, inp, _ks(FINISHES), DIC)["printed"] == {}


def test_w164_a_lean_to_and_a_glazed_roof_are_one_flashing_miss():
    pages, inp = _job(roof_notes="Glazed lean-to roof against the house wall.")
    m = F.fill_check(pages, inp, _ks(HELD), DIC)["misses"]
    assert [x for x in m if "flashing" in x] == ["lean-to roof part abuts a wall: no abutment flashing entry "
                                                 "(2.3.2 m)"]


# ---------- R50: the draft keeps wet rooms and the rest apart ----------

ROOMS = {"gf.kitchen": 30.0, "gf.wc": 8.0, "ff.bedroom_1": 28.0, "ff.ensuite": 10.0, "ff.landing": 12.0}


def _house(node="wall_finish.unspecified_finish", mark=None):
    n = NODES[node]
    e = _entry("e1", node, storeys=("all",))
    if mark:
        e["type"] = e["type"] | {"mark": mark}
    qs = [{"id": f"q{i}", "entry": "e1", "building": "B1", "storey": r.split(".")[0], "room": r, "layer": "whole",
           "unit": n["unit"], "value": v, "refs": ["P001:d1"], "basis": "room girth x height less openings"}
          for i, (r, v) in enumerate(ROOMS.items())]
    return _ks([e]), {"results": [{"entry": "e1", "outcome": "measured"}], "quantities": qs, "questions": []}


def test_w164_r50_the_draft_keeps_the_wet_rooms_wall_finish_apart():
    """Old: one line of 88 m2 (wall finish is measured at building); the firm prices the wet rooms apart."""
    ks, h = _house()
    lines, _ = KD.v13_lines(ks, h, NODES)
    got = {ln["line_id"]: ln.get("quantity") or ln.get("total_value") for ln in lines}
    assert got == {"t:e1": 88.0, "k:e1/B1/whole/dry": 70.0, "k:e1/B1/whole/wet": 18.0}
    wet = next(ln for ln in lines if ln["line_id"] == "k:e1/B1/whole/wet")
    assert wet["key"] == {"building": "B1", "layer": "whole", "rooms": "wet"} and wet["place"] == " (wet rooms)"
    assert set(wet["cells"]) == {"h:q1", "h:q3"}
    chk = KD.check_v13(lines, ks, h, NODES)
    assert chk["ok"], chk


@pytest.mark.parametrize("node,mark", [("wall_finish.plaster_skim", None),
                                       ("wall_finish.unspecified_finish", "ff wet rooms")])
def test_w164_r50_a_named_finish_or_a_split_entry_is_one_line_as_before(node, mark):
    ks, h = _house(node, mark)
    lines, _ = KD.v13_lines(ks, h, NODES)
    assert [(ln["line_id"], ln["quantity"]) for ln in lines] == [("k:e1/B1/whole", 88.0)]
