"""The short circuit before measuring (ADR 0057, stage 6). Made-up lines: no firm's text."""
import json

from evals import short_circuit as SC

DIC = {"groups": [{"nrm": "2.8", "other": "2.8.other", "elements": [{"nrm": "2.8.1", "nodes": [
    {"id": "door.room"}, {"id": "door.entrance"}, {"id": "door.riser"}]}]},
    {"nrm": "3.2", "other": "3.2.other", "elements": [{"nrm": "3.2.1", "nodes": [{"id": "floor.finish"}]}]}],
    "sources_map": {"schedule_kinds": {"door": ["2.8.1"], "not_takeoff": []}}}
KS = {"job": "F-900", "schedules": [{"id": "sch1", "kind": "door"}, {"id": "sch2", "kind": "not_takeoff"}],
      "entries": [{"node": "door.room", "outcome": "listed"}, {"node": "door.entrance", "outcome": "not_on_job"},
                  {"node": "floor.finish", "outcome": "question", "type": {"rung": "usual"}}]}


def _ln(node, kind="item", code="2.8.1", text="a line"):
    return {"node": node, "kind": kind, "code": code, "text": text}


def test_short_circuit_reports_two_shares():
    lines = [_ln("door.room"), _ln("door.room"), _ln("door.riser"), _ln("floor.finish", code="3.2.1")]
    r = SC.short_circuit(lines, KS, DIC, {"rows": [{"schedule": "sch1"}]})
    assert r["all"]["lines"] == 4 and r["all"]["on_list"] == 2 and r["all"]["share"] == 0.5
    assert r["doc_source"]["lines"] == 3 and r["doc_source"]["share"] == round(2 / 3, 3)
    assert r["marked_elements"] == ["2.8.1"]


def test_on_list_needs_a_listed_entry():
    assert SC.bucket("door.room", KS) == "on_list"
    assert SC.bucket("door.entrance", KS) == "off"                  # not_on_job is off the list
    assert SC.bucket("door.riser", KS) == "off"                     # not in the key set


def test_usual_and_other_never_on_list():
    lines = [_ln("floor.finish"), _ln("2.8.other"), _ln("other")]
    r = SC.short_circuit(lines, KS, DIC)
    assert (r["all"]["usual"], r["all"]["other"], r["all"]["on_list"]) == (1, 2, 0)


def test_counted_leaves_allowances_prelims_and_options_apart():
    lines = [_ln("door.room"), _ln("door.room", kind="allowance"), _ln("9.other", code="9.1"),
             _ln("door.room", text="Provisional sum for doors")]
    r = SC.short_circuit(lines, KS, DIC)
    assert r["counted"]["lines"] == 1 and r["counted"]["share"] == 1.0 and r["passes"]


def test_source_marks_use_only_the_scan_schedules_with_rows():
    assert SC.source_marks(DIC, KS, {"rows": []}) == set()
    assert SC.source_marks(DIC, KS, {"rows": [{"schedule": "sch2"}]}) == set()


def test_a_to_confirm_entry_puts_its_element_on_the_list():
    ks = {"entries": [{"node": "door.room", "element": "2.8.1", "outcome": "listed",
                       "type": {"status": "to_confirm"}}]}
    el = SC.element_of(DIC)
    assert SC.bucket("door.riser", ks, el) == "on_list_tc"
    assert SC.bucket("floor.finish", ks, el) == "off"
    r = SC.short_circuit([_ln("door.riser"), _ln("door.room")], ks, DIC)
    assert (r["all"]["on_list"], r["all"]["on_list_tc"], r["all"]["share"], r["all"]["share_exact"]) == (1, 1, 1.0, 0.5)


SMAP = {"spec_kinds_counted": ["work"], "caws_codes": {"L20": ["2.8.1"], "M10": ["3.2.1"], "M50": ["3.2.1", "3.3.1"]},
        "item_words": [["door", ["2.8.1"]], ["screed", ["3.2.1"]]],
        "sheet_kinds": {"plan": ["2.8.1"]}, "sheet_titles": [["roof plan", ["2.3.2"]]]}


def test_spec_items_mark_by_caws_code_letter_or_words():
    assert SC.spec_elements({"section": "L20", "item": "x"}, SMAP) == {"2.8.1"}
    assert SC.spec_elements({"section": "M1", "item": "x"}, SMAP) == {"3.2.1", "3.3.1"}      # letter only
    assert SC.spec_elements({"section": "1.07", "item": "Sand cement screed"}, SMAP) == {"3.2.1"}
    assert SC.spec_elements({"section": None, "item": "Fire door"}, SMAP) == {"2.8.1"}


def test_scan_marks_read_specs_and_take_off_sheets(tmp_path):
    (tmp_path / "specs.json").write_text(json.dumps({"items": [
        {"section": "M10", "item": "screed", "kind": "work"}, {"section": "L20", "item": "doors", "kind": "by_others"}]}))
    (tmp_path / "scrapbook.json").write_text(json.dumps({"entries": [
        {"drawing": True, "kind": "plan", "takeoff": "yes", "title": "Roof Plan"},
        {"drawing": True, "kind": "plan", "takeoff": "no", "title": "Existing plan"}]}))
    m = SC.scan_marks(tmp_path, SMAP)
    assert m == {"3.2.1": {"spec"}, "2.8.1": {"sheet"}, "2.3.2": {"sheet"}}
