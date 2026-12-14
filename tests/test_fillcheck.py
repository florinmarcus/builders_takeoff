"""Sheet-kind map and test 1, complete against the drawings (W1.34, E54). Made-up job, no firm data."""
import json

from evals import drawing_tags as DT
from extract import fillcheck as F
from extract import keyset as K
from extract import sheetmap as M

DIC = json.loads(K.DICTIONARY.read_text(encoding="utf-8"))
NODES = K.dict_nodes(DIC)


def test_sheet_kind_from_kind_and_title():
    assert M.sheet_kind({"kind": "plan", "title": "Ground Floor Electrical Layout"}) == "services_plan"
    assert M.sheet_kind({"kind": "plan", "title": "Foundation Plan"}) == "foundation_plan"
    assert M.sheet_kind({"kind": "plan", "title": "Proposed First Floor Plan"}) == "floor_plan"
    assert M.sheet_kind({"kind": "elevation", "title": "North Elevation"}) == "elevation"
    assert M.skip_reason("Geotechnical Ground Investigation Report.pdf").startswith("ground report")
    assert M.skip_reason("Appendix 3 - CAWS work sections.pdf") is None          # a spec: must be read
    assert M.skip_reason("GA plans.pdf") is None


def _entry(eid, node, storeys=("gf",), page="P1", rows=(), **kw):
    n = NODES[node]
    return {"id": eid, "node": node, "group": n["group"], "element": n["element"], "outcome": "listed",
            "type": {"status": "confirmed", "page": page, "label": "x", "rung": "plan_label"},
            "locator": {"page": page, "label": "x"}, "buildings": ["B1"], "storeys": list(storeys),
            "rows": list(rows)} | kw


def _job(entries, pages_text=None):
    pages = [{"ref": "P1", "kind": "plan", "title": "Ground Floor Plan", "file": "plans.pdf"},
             {"ref": "P2", "kind": "elevation", "title": "Front Elevation", "file": "elev.pdf"}]
    texts = {"P1": {"text": "kitchen", "notes": ""},
             "P2": {"text": pages_text or "facing brick and render", "notes": ""}}
    rows = {"rows": [{"id": "s1.r1", "schedule": "s1", "page": "P1", "tag": "D1", "cells": {}},
                     {"id": "s2.r1", "schedule": "s2", "page": "P1", "tag": None,
                      "cells": {"Symbol": "x", "Description": "Shaver socket"}}]}
    inp = {"pages": pages, "specs": [], "rows": rows, "texts": texts}
    all_pages = pages + [{"ref": "P3", "file": "Geotechnical report.pdf"}, {"ref": "P4", "file": "Spec.pdf"}]
    ks = {"buildings": [{"id": "B1"}], "schedules": [{"id": "s1", "kind": "door"}, {"id": "s2", "kind": "me_legend"}],
          "entries": entries}
    return all_pages, inp, ks


def test_fill_check_names_each_miss():
    entries = [_entry("e1", "2.8.other", rows=["s1.r1"]), _entry("e2", "wall_finish.unspecified_finish"),
               _entry("e3", "ext_wall.facing_brick_brick", page="P2") if "ext_wall.facing_brick_brick" in NODES
               else _entry("e3", next(n for n in NODES if n.startswith("ext_wall.") and "brick" in n), page="P2")]
    all_pages, inp, ks = _job(entries)
    rep = F.fill_check(all_pages, inp, ks, DIC)
    m = rep["misses"]
    assert "sheet P4 (Spec.pdf) not read" in m                         # a spec must be read
    assert not any("P3" in x for x in m)                                # a ground report is skipped, with a reason
    assert any("held only by catch-all e1" in x for x in m)            # a door row in 2.8.other
    assert "legend item 'Shaver socket' on P1 (s2.r1) not used (power.shaver_socket_nr)" in m
    assert "storey gf: no floor finish" in m and "storey gf: no ceiling finish" in m
    assert any(x.startswith("elevation P2 names render") for x in m)   # brick has an entry, render has none
    assert not any(x.startswith("elevation P2 names brick") for x in m)
    assert not rep["passes"]


def test_entry_with_no_source_sheet():
    e = _entry("e9", "wall_finish.unspecified_finish", page=None)
    e["locator"] = None
    all_pages, inp, ks = _job([e])
    assert "entry e9 has no source sheet" in F.fill_check(all_pages, inp, ks, DIC)["misses"]


def test_shown_groups_come_from_the_sheets_not_the_key_set():
    shown = DT.groups_shown([{"kind": "plan", "title": "Electrical Layout"}], {"schedules": [{"kind": "door"}]})
    assert "5." in shown and "2.8" in shown and "3.1" not in shown
    assert DT.is_shown("5.6", shown) and DT.is_shown("2.8", shown) and not DT.is_shown("2.5", shown)


# W1.46: storey finishes from the plans with rooms; services from the words the drawings print. Made-up job.
def _plans(rooms_ff=("BED 1",), notes_ff="", title_ff="First Floor Plan"):
    pages = [{"ref": "P1", "kind": "plan", "title": "Ground Floor Plan", "file": "plans.pdf", "tags": "", "notes": ""},
             {"ref": "P5", "kind": "plan", "title": title_ff, "file": "plans.pdf", "tags": "", "notes": notes_ff}]
    inp = {"pages": pages, "specs": [], "rows": {"rows": []}, "texts": {p["ref"]: {"text": "", "notes": ""}
                                                                       for p in pages},
           "rooms": {"P1": ["KITCHEN"], "P5": list(rooms_ff)}}
    return pages, inp


def _ks(entries):
    return {"buildings": [{"id": "B1"}], "schedules": [], "entries": entries}


GF_FINISHES = [_entry("f1", "floor_finish.sand_cement_screed"), _entry("f2", "wall_finish.unspecified_finish"),
               _entry("f3", "ceiling.plasterboard_board")]


def test_a_storey_drawn_with_rooms_needs_each_finish():
    pages, inp = _plans()
    m = F.fill_check(pages, inp, _ks(GF_FINISHES), DIC)["misses"]
    assert [x for x in m if x.startswith("storey")] == ["storey ff: no floor finish", "storey ff: no wall finish",
                                                         "storey ff: no ceiling finish"]


def test_finishes_on_all_storeys_or_asked_are_no_miss():
    pages, inp = _plans()
    every = [e | {"storeys": ["all"]} for e in GF_FINISHES]
    assert not [x for x in F.fill_check(pages, inp, _ks(every), DIC)["misses"] if x.startswith("storey")]
    asked = GF_FINISHES + [e | {"id": e["id"] + "q", "storeys": ["ff"], "outcome": "question"} for e in GF_FINISHES]
    assert not [x for x in F.fill_check(pages, inp, _ks(asked), DIC)["misses"] if x.startswith("storey")]


def test_a_plan_with_no_rooms_or_of_what_exists_shows_no_storey():
    for kw in ({"rooms_ff": ()}, {"title_ff": "Existing First Floor Plan"}):
        pages, inp = _plans(**kw)
        assert not [x for x in F.fill_check(pages, inp, _ks(GF_FINISHES), DIC)["misses"] if x.startswith("storey")]


def test_services_printed_on_a_drawing_need_their_group():
    pages, inp = _plans(notes_ff="3. Radiators with TRVs to all bedrooms.\nMains wired smoke alarms to landing.")
    m = [x for x in F.fill_check(pages, inp, _ks(GF_FINISHES), DIC)["misses"] if x.startswith("services")]
    assert m == ["services 5.6: 'radiators' on P5, no entry or question in group 5.6",
                 "services 5.12: 'smoke alarms' on P5, no entry or question in group 5.12"]
    held = GF_FINISHES + [_entry("s1", "heating.radiator_nr", page="P5"),
                          _entry("s2", "comms.smoke_detector_nr", page="P5") | {"outcome": "question"}]
    rep = F.fill_check(pages, inp, _ks(held), DIC)
    assert not [x for x in rep["misses"] if x.startswith("services")]
    assert rep["services"]["5.6"] == {"page": "P5", "word": "radiators", "held": True}


def test_no_services_on_the_drawings_no_miss():
    for notes in ("", "No heating works in this phase.", "Existing radiators: not shown"):
        pages, inp = _plans(notes_ff=notes)
        rep = F.fill_check(pages, inp, _ks(GF_FINISHES), DIC)
        assert rep["services"] == {} and not [x for x in rep["misses"] if x.startswith("services")]


def test_a_services_sheet_title_shows_its_group():
    pages, inp = _plans()
    pages.append({"ref": "P6", "kind": "plan", "title": "Ground Floor Electrical Layout", "file": "me.pdf",
                  "tags": "", "notes": ""})
    assert F.services_shown(inp) == {"5.8": ("P6", "electric")}
    pages[1]["notes"] = "Boxing to soil stack, access panel to stopcock."
    assert F.services_shown(inp) == {"5.4": ("P5", "stopcock"), "5.8": ("P6", "electric"), "5.14": ("P5", "boxing")}
