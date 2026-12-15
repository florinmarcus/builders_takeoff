"""Technical golden set, W1.59: four inventory losses from the golden deep dive, each on an invented box house
(tech-golden.md, golden bug register; ADR 0066). Numbers and node ids only: no firm's text, no model.

C1  a legend kind sent to the wrong node (a PIR wall light on an aircon unit), or two kinds on one node unstated
C6  an inventory question for the type only is never measured; a catch-all holding key rows passes silently
C7  a foundation plan with no run entry (1.1.1, m); a lean-to roof with no abutment flashing (2.3.2, m)
C13 no floor finish named: one whole-storey floor line where wet rooms and the rest are priced apart
"""
import copy
import json

import pytest

from extract import fillcheck as F
from extract import house8 as H8
from extract import keyset as K
from extract import keyset_rules as R
from tests import test_house8 as T8

pytestmark = [pytest.mark.techgolden]

DIC = json.loads(K.DICTIONARY.read_text(encoding="utf-8"))
NODES = K.dict_nodes(DIC)

# ---------- the box: single storey 10 x 8 m inside; kitchen, living, hall ----------

WORKTOP = "Double switched socket outlet above worktop"
LOW = "Double switched socket outlet at low level"
EXT_LIGHT = "Wall mounted external light fitting with PIR sensor"
SYMBOLS = {WORKTOP: 6, LOW: 4, EXT_LIGHT: 2}          # drawn on the electrical layout: kitchen; living + hall; outside


def _page(ref, title, kind="plan", notes=""):
    return {"ref": ref, "kind": kind, "title": title, "file": "box.pdf", "tags": "", "notes": notes}


def _box(extra_pages=(), rooms=None):
    pages = [_page("P001", "Ground Floor Plan"), _page("P002", "Ground Floor Electrical Layout")] + list(extra_pages)
    rows = {"rows": [{"id": f"s1.r{i + 1}", "schedule": "s1", "page": "P002", "tag": None,
                      "cells": {"Symbol": chr(65 + i), "Description": t}} for i, t in enumerate(SYMBOLS)]}
    texts = {p["ref"]: {"text": "", "notes": p["notes"]} for p in pages}
    inp = {"pages": pages, "specs": [], "rows": rows, "texts": texts,
           "rooms": rooms or {"P001": ["KITCHEN", "LIVING", "HALL"]}}
    return pages, inp


def _entry(eid, node, page="P001", storeys=("gf",), **kw):
    n = NODES[node]
    return {"id": eid, "node": node, "group": n["group"], "element": n["element"], "outcome": "listed",
            "type": {"status": "confirmed", "page": page, "label": "x", "rung": "plan_label", "codes": []},
            "locator": {"page": page, "label": "x"}, "buildings": ["B1"], "storeys": list(storeys), "rooms": [],
            "rows": [], "unit": n["unit"]} | kw


FINISHES = [_entry("f1", "floor_finish.sand_cement_screed"), _entry("f2", "wall_finish.unspecified_finish"),
            _entry("f3", "ceiling.plasterboard_board")]


def _ks(entries):
    return {"version": 1, "buildings": [{"id": "B1"}], "schedules": [{"id": "s1", "kind": "me_legend"}],
            "entries": list(entries), "questions": []}


def _legend(texts):
    return [{"row": f"s1.r{list(SYMBOLS).index(t) + 1}", "item": 1, "symbol": "", "text": t} for t in texts]


# ---------- C1 ----------

def test_c1_a_pir_wall_light_goes_to_a_lighting_node_never_aircon():
    """Old: the head noun read was 'external' (light is generic), so aircon.external_unit_nr won at 16.8."""
    assert R.pick_legend(EXT_LIGHT, DIC)[0].startswith("lighting.")
    _, inp = _box()
    ks = _ks(FINISHES)
    R.legend_entries(ks, DIC, inp["rows"], inp["texts"])
    by = {x["text"]: e["node"] for e in ks["entries"] for x in e.get("legend") or []}
    assert by[EXT_LIGHT] == "lighting.ext_wall_light_nr"
    assert not any(e["node"].startswith("aircon.") for e in ks["entries"])


def _sockets_on_one_entry_for_one_kind():
    """The inventory holds the twin socket node for the worktop kind only (a legend entry), the light placed."""
    return _ks(FINISHES + [_entry("e1", "power.twin_socket_nr", page="P002", storeys=("all",),
                                  legend=_legend([WORKTOP])),
                           _entry("e2", "lighting.ext_wall_light_nr", page="P002", storeys=("all",),
                                  legend=_legend([EXT_LIGHT]))])


def test_c1_b_test1_fails_a_kind_on_a_node_another_kind_holds_unstated():
    """Old: the low-level item counted as 'entry (node already listed)' and test 1 passed, so the house counted 6."""
    pages, inp = _box()
    rep = F.fill_check(pages, inp, _sockets_on_one_entry_for_one_kind(), DIC)
    assert [m for m in rep["misses"] if m.startswith("legend")] == [f"legend item '{LOW}' on P002 (s1.r2): its node power.twin_socket_nr is held by e1 "
                             "for another kind, not stated shared"]
    assert not rep["passes"]


def test_c1_b_the_inventory_states_the_share_and_the_house_sums_both_kinds():
    pages, inp = _box()
    ks = _sockets_on_one_entry_for_one_kind()
    R.legend_entries(ks, DIC, inp["rows"], inp["texts"])
    e1 = next(e for e in ks["entries"] if e["id"] == "e1")
    assert [x["text"] for x in e1["legend"]] == [WORKTOP, LOW]
    assert sum(SYMBOLS[x["text"]] for x in e1["legend"]) == 10
    assert any(q["entry"] == "e1" and q["kind"] == "locator" and LOW in q["text"] for q in ks["questions"])
    assert not [m for m in F.fill_check(pages, inp, ks, DIC)["misses"] if m.startswith("legend")]


# ---------- C7 ----------

def _c7_pages():
    return _box([_page("P003", "Foundation Plan", notes="Strip foundation under all external walls."),
                 _page("P004", "Roof Plan", notes="Glazed lean-to roof 4 m wide against the 10 m wall.")])


C7_HELD = FINISHES + [_entry("e1", "power.twin_socket_nr", page="P002", storeys=("all",),
                             legend=_legend([WORKTOP, LOW])),
                      _entry("e2", "lighting.ext_wall_light_nr", page="P002", storeys=("all",),
                             legend=_legend([EXT_LIGHT])),
                      _entry("e3", "fnd.concrete_pad_m3", page="P003", storeys=("gf",)),
                      _entry("e4", "rooflight.glazed_roof", page="P004", storeys=("roof",)),
                      _entry("e5", "roof_cover.clay_tile", page="P004", storeys=("roof",))]


IMPLIED = {"foundation plan present: no 1.1.1 run entry (m)",
           "lean-to roof part abuts a wall: no abutment flashing entry (2.3.2 m)"}


def test_c7_sheets_that_imply_an_element_are_misses_when_it_is_left_out():
    pages, inp = _c7_pages()
    rep = F.fill_check(pages, inp, _ks(C7_HELD), DIC)
    assert [m for m in rep["misses"] if m in IMPLIED] == ["foundation plan present: no 1.1.1 run entry (m)",
                             "lean-to roof part abuts a wall: no abutment flashing entry (2.3.2 m)"]
    assert rep["implied"] == {"foundation_run": {"pages": ["P003"], "held": False},
                              "abutment_flashing": {"pages": ["P004"], "held": False}}
    assert not rep["passes"]
    ok = C7_HELD + [_entry("e6", "fnd.strip_m", page="P003"), _entry("e7", "roof_cover.flashing_m", page="P004",
                                                                    storeys=("roof",))]
    assert not [m for m in F.fill_check(pages, inp, _ks(ok), DIC)["misses"] if m in IMPLIED]


def test_c7_no_foundation_plan_and_no_lean_to_ask_for_nothing():
    pages, inp = _box()
    assert F.fill_check(pages, inp, _sockets_on_one_entry_for_one_kind() | {"entries": C7_HELD[:5]},
                        DIC)["implied"] == {}


# ---------- C13 ----------

FF_ROOMS = {"BEDROOM 1": 12.0, "BEDROOM 2": 14.0, "ENSUITE": 4.0, "LANDING": 6.0}     # printed areas, m2


def test_c13_no_finish_named_splits_each_storey_into_wet_rooms_and_the_rest():
    """Old: one floor_finish.unspecified_finish over all storeys, summed by storey (36 m2 on ff); the firm prices
    the en-suite floor apart."""
    pages = [_page("P001", "Ground Floor Plan"), _page("P005", "First Floor Plan")]
    inp = {"pages": pages, "specs": [], "rows": {"rows": []}, "texts": {p["ref"]: {"text": "", "notes": ""}
                                                                       for p in pages},
           "rooms": {"P001": ["KITCHEN", "LIVING"], "P005": list(FF_ROOMS)}}
    ks = _ks([_entry("f1", "floor_finish.unspecified_finish", storeys=("all",),
                     type={"status": "to_confirm", "page": None, "label": None, "rung": "usual", "codes": []}),
              FINISHES[1] | {"storeys": ["all"]}, FINISHES[2] | {"storeys": ["all"]}])
    R.floor_split(ks, DIC, inp)
    new = [e for e in ks["entries"] if e["node"] == "floor_finish.unspecified_finish" and e["id"] != "f1"]
    got = {(e["storeys"][0], e["type"]["mark"]): sum(FF_ROOMS.get(r, 0) for r in e["rooms"]) for e in new}
    assert got == {("ff", "ff wet rooms"): 4.0, ("ff", "ff dry rooms"): 32.0}
    assert all(e["type"]["status"] == "to_confirm" and e["outcome"] == "listed" for e in new)
    assert {q["entry"] for q in ks["questions"] if q["kind"] == "type"} == {e["id"] for e in new}
    f1 = ks["entries"][0]
    assert (f1["outcome"], f1["storeys"], f1["type"]["mark"]) == ("listed", ["gf"], "storeys not split")
    assert F.fill_check(pages, inp, ks, DIC)["storeys"]["ff"]["have"] == ["3.1", "3.2", "3.3"]


def test_c13_a_named_finish_in_the_building_leaves_the_floor_as_it_is():
    pages = [_page("P005", "First Floor Plan")]
    inp = {"pages": pages, "rows": {"rows": []}, "texts": {}, "rooms": {"P005": list(FF_ROOMS)}}
    ks = _ks([_entry("f1", "floor_finish.unspecified_finish", storeys=("all",)),
              _entry("f9", "floor_finish.carpet_finish", storeys=("ff",))])
    assert R.floor_split(ks, DIC, inp) == [] and len(ks["entries"]) == 2


# ---------- C6, through the house (a fake model answers) ----------

def _c6_dic():
    d = copy.deepcopy(T8.DIC)
    d["groups"].insert(-1, {"nrm": "5.6", "name": "space heating", "other": "5.6.other", "elements": [
        {"nrm": "5.6.1", "name": "heating", "axes": [], "nodes": [
            T8._node("heating.general_m2", "m2", "floor", "whole", "storey", "central heating, type not given, area")]}]})
    d["groups"].insert(-1, {"nrm": "5.8", "name": "electrical", "other": "5.8.other", "elements": []})
    return d


@pytest.fixture
def c6_job(tmp_path):
    out = tmp_path / "job"
    T8._sheet(out, "P001", [10000, 8000, 300, 10600, 8600])
    T8._sheet(out, "P002", [10000, 8000, 300, 2400])
    T8._sheet(out, "P003", [10000, 8000], kind="elevation")
    T8._sheet(out, "P004", [2700, 35], kind="section")
    T8._sheet(out, "P005", [1200], kind="schedule")
    ks = T8._keyset()
    ufh = T8._entry("e12", "heating.general_m2", "5.6", "5.6.1", "m2", ["gf"])
    ufh["outcome"] = "question"
    other = T8._entry("e13", "5.8.other", "5.8", None, "item", ["all"])
    other["legend"] = [{"row": f"s9.r{i}", "item": 1, "symbol": "", "text": f"key row {i}"} for i in range(1, 11)]
    ks["entries"] += [ufh, other]
    ks["questions"].append({"id": "q2", "entry": "e12", "node": "heating.general_m2", "page": "P001", "kind": "type",
                            "text": "underfloor heating, wet or electric not stated"})
    folder = out / "keyset" / "keyset.v1-dictionary.v2"
    K.freeze(folder, ks, [])
    (folder / "rows.json").write_text(json.dumps({"rows": [{"id": "sch1.r1", "tag": "D01", "storey": "gf",
                                                            "count": 2}]}), encoding="utf-8")
    return out, folder / "keyset.json"


def test_c6_a_type_question_is_measured_to_confirm_and_a_catch_all_is_never_silent(c6_job):
    """Old: to_measure took listed entries only, so e12 (the floor is drawn, 10 x 8 m inside) had no result, and
    the catch-all e13 with 10 key rows gave no result, no question and no problem."""
    out, ksp = c6_job
    dic = _c6_dic()
    answers = dict(T8.GOOD) | {"e12": {"outcome": "measured", "quantities": [
        T8._q("B1", "gf", "10000*8000/1000000", ["P001:d1", "P001:d2"])]}}
    h = H8.build(out, ksp, dic, T8.fake(answers), prompt=T8.V14)
    assert h["_meta"]["problems"] == []
    r = next(x for x in h["results"] if x["entry"] == "e12")
    assert r["outcome"] == "measured"
    assert [q["value"] for q in h["quantities"] if q["entry"] == "e12"] == [80.0]
    ks = json.loads(ksp.read_text(encoding="utf-8"))
    nodes = K.dict_nodes(dic)
    assert next(e for e in H8.to_measure(ks, nodes) if e["id"] == "e12")["type"]["status"] == "to_confirm"
    assert any(q["entry"] == "e12" and q["kind"] == "type" for q in ks["questions"])      # the type question kept
    assert [q["entry"] for q in h["questions"] if q.get("kind") == "catch_all" and q["by"] == "code"] == ["e13"]
    s = H8.summary(ks, nodes, h)
    assert (s["no_result"], s["catch_alls"]) == (1, 1)


def test_c6_a_missing_figure_stays_a_question():
    """Rule 4: an entry asked for a figure (no scale, no size) is never sent to be measured."""
    from extract.measurement.validate import to_measure
    nodes = K.dict_nodes(_c6_dic())
    e = T8._entry("e12", "heating.general_m2", "5.6", "5.6.1", "m2", ["gf"]) | {"outcome": "question"}
    for kind, text in (("other", "extent of underfloor heating not shown"), ("locator", "where is it?")):
        ks = {"entries": [e], "questions": [{"entry": "e12", "kind": kind, "text": text}]}
        assert to_measure(ks, nodes) == []
    usual = e | {"type": e["type"] | {"rung": "usual"}}
    assert to_measure({"entries": [usual], "questions": [{"entry": "e12", "kind": "type", "text": "x"}]}, nodes) == []
