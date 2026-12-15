"""Technical golden set, W1.67: two test 1 false-miss sources from the latest saved inventories, each on an invented
box house (tech-golden.md, golden bug register; ADR 0066). Numbers and node ids only: no firm's text, no model.

J1  F-008: new external walls (2.5) and alteration work (7.1) on a job whose sheets print no joint to an existing
    building: the junction rule (7.1.1 or 2.5.1 m) fired on the groups alone
D1  F-012: specification appendix and scope pages (text only, under A3, few lines) named "sheet not read" (47 misses)
"""
import json

import pytest

from extract import fillcheck as F
from extract import keyset as K
from tests.test_tech_golden_w159 import FINISHES, _entry, _ks, _page

pytestmark = [pytest.mark.techgolden]

DIC = json.loads(K.DICTIONARY.read_text(encoding="utf-8"))
JUNCTION = "new external walls meet an existing building: no junction entry (7.1.1 or 2.5.1 m)"

# ---------- J1: an extension with alterations inside, no existing building drawn against the new walls ----------

WALLS_AND_ALTER = FINISHES + [_entry("w1", "ext_wall.brick", page="P002"),
                              _entry("a1", "alter.form_wall_opening_nr"), _entry("a2", "alter.strip_out_item")]


def _job(plan_notes):
    pages = [_page("P001", "Proposed Ground Floor Plan", notes=plan_notes),
             _page("P002", "Proposed Section A-A", kind="section", notes="100 mm brick, 100 mm cavity, 100 mm block.")]
    inp = {"pages": pages, "specs": [], "rows": {"rows": []},
           "texts": {p["ref"]: {"text": "", "notes": p["notes"]} for p in pages}, "rooms": {}}
    return pages, inp


def test_w167_j1_new_walls_and_alterations_with_no_joint_printed_is_no_junction_miss():
    """Old code: a 2.5 entry and a 7.1 entry were enough; the miss fired on a job with no joint to an old wall."""
    pages, inp = _job("Form new opening in the existing internal wall.\nStrip out kitchen.")
    rep = F.fill_check(pages, inp, _ks(WALLS_AND_ALTER), DIC)
    assert JUNCTION not in rep["misses"]
    assert "existing_wall_junction" not in rep["implied"]


@pytest.mark.parametrize("words,hit", [("New walls toothed and bonded into the existing wall.", "toothed"),
                                       ("New cavity wall tied into the existing house with wall starters.",
                                        "tied into the existing"),
                                       ("Junction with existing: see detail 4.", "junction with existing")])
def test_w167_j1_a_printed_joint_still_fires(words, hit):
    pages, inp = _job(words)
    rep = F.fill_check(pages, inp, _ks(WALLS_AND_ALTER), DIC)
    assert JUNCTION in rep["misses"]
    assert rep["implied"]["existing_wall_junction"] == {"page": "P001", "word": hit, "held": False}


def test_w167_j1_a_joint_printed_only_on_an_existing_sheet_is_no_evidence():
    pages, inp = _job("")
    pages.append(_page("P003", "Existing Ground Floor Plan", notes="Existing wall toothed to the garage."))
    rep = F.fill_check(pages, inp, _ks(WALLS_AND_ALTER), DIC)
    assert JUNCTION not in rep["misses"]


# ---------- D1: a document page is not an unread drawing; an unread drawing still is ----------

def _scan(ref, file, drawing, chars, w=210, h=297, lines=4):
    return {"ref": ref, "file": file, "page": 1, "w_mm": w, "h_mm": h, "text_chars": chars, "vector_lines": lines,
            "drawing": drawing}


def _d1(all_pages):
    pages, inp = _job("")
    return F.fill_check(pages + all_pages, inp, _ks(FINISHES + [_entry("w1", "ext_wall.brick", page="P002")]), DIC)


def test_w167_d1_a_text_only_appendix_page_is_not_an_unread_sheet():
    """Old code: every page not read and not skipped by file name was a miss, an A4 appendix page too."""
    rep = _d1([_scan("P010", "appendix b.pdf", False, 3200)])
    assert not [m for m in rep["misses"] if m.startswith("sheet P010")]
    assert rep["sheets"]["skipped: document page, text only (not a drawing)"] == 1


@pytest.mark.parametrize("scan", [_scan("P011", "GA plans.pdf", True, 900, w=841, h=594, lines=5000),
                                  _scan("P012", "scanned plan.pdf", False, 0),
                                  {"ref": "P013", "file": "old scan list.pdf"}])
def test_w167_d1_a_real_drawing_not_read_still_misses(scan):
    """A drawing sheet, a scanned page with no text layer, a page the scan did not class: each still a miss."""
    rep = _d1([scan])
    assert f"sheet {scan['ref']} ({scan['file']}) not read" in rep["misses"]
