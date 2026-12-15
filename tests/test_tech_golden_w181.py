"""Technical golden set, W1.81: test 1 blind spots found on the real F-007 inventories (causes K25, K26;
tech-golden.md, golden bug register; ADR 0066, ADR 0084). An invented job; node ids and made-up words only: no
firm's text, no model.

K25  a services key typed `not_takeoff`: test 1 checked legend items only on schedules typed as services legends,
     so the key's items had no node and no miss was raised
K26  plans drawn with rooms and no skirting entry in m: a skirting decoration entry (m2) alone held the storey, and
     a plan titled with no storey ("Proposed Plan") was never checked
"""
import json

import pytest

from extract import fillcheck as F
from extract import keyset as K

pytestmark = [pytest.mark.techgolden]

DIC = json.loads(K.DICTIONARY.read_text(encoding="utf-8"))
NODES = K.dict_nodes(DIC)

KEY = ["Twin switched socket outlet", "Shaver socket", "Wall light", "External wall light"]


def _entry(eid, node, storeys=("all",), page="P001", outcome="listed"):
    n = NODES[node]
    return {"id": eid, "node": node, "group": n["group"], "element": n["element"], "outcome": outcome,
            "type": {"status": "confirmed", "page": page, "label": "x", "rung": "plan_label"},
            "locator": {"page": page, "label": "x"}, "buildings": ["B1"], "storeys": list(storeys), "rows": []}


FINISHES = [_entry("f1", "floor_finish.sand_cement_screed"), _entry("f2", "wall_finish.unspecified_finish"),
            _entry("f3", "ceiling.plasterboard_board")]
SKIRTING = [_entry("k1", "floor_finish.timber_skirting_m"), _entry("k2", "floor_finish.skirting_paint_m2")]


def _job(title="Proposed Plan", schedules=(), rows=(), entries=FINISHES):
    pages = [{"ref": "P001", "kind": "plan", "title": title, "file": "plans.pdf", "tags": "", "notes": ""}]
    inp = {"pages": pages, "specs": [], "rows": {"rows": list(rows)},
           "texts": {"P001": {"text": "kitchen living wc", "notes": ""}},
           "rooms": {"P001": ["KITCHEN", "LIVING", "WC"]}}
    ks = {"buildings": [{"id": "B1"}], "schedules": list(schedules), "entries": list(entries)}
    return F.fill_check(pages, inp, ks, DIC)


def _mine(rep):
    """The misses this item is about (a made-up one-sheet job misses other groups too: not checked here)."""
    return [m for m in rep["misses"] if m.startswith(("skirting", "key ", "legend", "storey"))]


def _key_rows(sid, items, col="Description"):
    return [{"id": f"{sid}.r{i + 1}", "schedule": sid, "page": "P001", "tag": None,
             "cells": {"Symbol": "o", col: t}} for i, t in enumerate(items)]


# K25 -------------------------------------------------------------------------------------------------------------

def test_k25_a_key_typed_not_takeoff_with_four_items_is_a_miss():
    rep = _job(schedules=[{"id": "s9", "kind": "not_takeoff", "reason": "a key, not a schedule"}],
               rows=_key_rows("s9", KEY), entries=FINISHES + SKIRTING)
    assert "key s9 on P001 typed not_takeoff but holds 4 take-off items" in rep["misses"]
    assert rep["hidden_keys"] == {"s9": 4} and not rep["passes"]
    assert F.by_check(rep["misses"])["key typed not_takeoff"] == 1


def test_k25_a_real_not_takeoff_schedule_stays_quiet():
    notes = [{"id": "s8.r1", "schedule": "s8", "page": "P001", "tag": None,
              "cells": {"Note": "All drainage to be inspected before backfill"}}]
    lines = _key_rows("s7", ["Foul water drain run", "Surface water pipe"])      # lines and routes: no item
    rep = _job(schedules=[{"id": "s8", "kind": "not_takeoff", "reason": "drainage notes"},
                          {"id": "s7", "kind": "not_takeoff", "reason": "drainage line key"}],
               rows=notes + lines, entries=FINISHES + SKIRTING)
    assert rep["hidden_keys"] == {} and _mine(rep) == []


def test_k25_the_same_key_typed_as_a_services_legend_is_checked_item_by_item_as_before():
    rep = _job(schedules=[{"id": "s9", "kind": "me_legend"}], rows=_key_rows("s9", KEY), entries=FINISHES + SKIRTING)
    assert rep["hidden_keys"] == {}
    assert sum(m.startswith("legend item") for m in rep["misses"]) == 4


# K26 -------------------------------------------------------------------------------------------------------------

def test_k26_a_plan_with_rooms_and_no_storey_in_its_title_needs_skirting():
    rep = _job()
    assert _mine(rep) == ["skirting: plan P001 drawn with rooms, no skirting entry or question (3.2.1 m)"]


def test_k26_a_skirting_decoration_alone_is_no_skirting_in_m():
    paint = FINISHES + [_entry("k2", "floor_finish.skirting_paint_m2")]
    rep = _job(title="Ground Floor Plan", entries=paint)
    assert _mine(rep) == ["skirting: storey gf drawn with rooms, no skirting entry or question (3.2.1 m)"]
    assert _mine(_job(entries=paint)) == ["skirting: plan P001 drawn with rooms, no skirting entry or question (3.2.1 m)"]


def test_k26_a_house_with_skirting_passes():
    for title, entries in (("Proposed Plan", FINISHES + SKIRTING),
                           ("Ground Floor Plan", [e | {"storeys": ["gf"]} for e in FINISHES + SKIRTING])):
        rep = _job(title=title, entries=entries)
        assert _mine(rep) == [], rep["misses"]
    asked = FINISHES + [_entry("k9", "floor_finish.unspecified_skirting_m", outcome="question"),
                        _entry("k10", "floor_finish.skirting_paint_m2", outcome="question")]
    assert _mine(_job(entries=asked)) == []


# K28 (W1.83) -----------------------------------------------------------------------------------------------------

def test_k28_a_key_whose_items_other_entries_hold_stays_quiet():
    """An elevation key typed not_takeoff whose 4 items other entries hold already: the twin socket by an entry on
    its node, the shaver socket by a question on its node counted in another entry (W1.84: was another node of its
    NRM item), the wall light by an entry holding its row, the external light by a question holding its legend
    line. Nothing is lost: no miss (W1.81: 'holds 4')."""
    held = [_entry("h1", "power.twin_socket_nr"),
            _entry("h2", "power.shaver_socket_nr", outcome="question") | {"counted_in": "h1"},
            _entry("h3", "control.window_point_nr") | {"rows": ["s9.r3"]},
            _entry("h4", "power.fused_spur_nr", outcome="question")
            | {"legend": [{"row": "s9.r4", "item": 1, "text": KEY[3]}]}]
    rep = _job(schedules=[{"id": "s9", "kind": "not_takeoff", "reason": "elevation key"}], rows=_key_rows("s9", KEY),
               entries=FINISHES + SKIRTING + held)
    assert rep["hidden_keys"] == {} and _mine(rep) == []


def test_k28_only_the_items_no_entry_holds_count():
    """The twin socket held on its node is not counted; the shaver socket (only another node of its NRM item, 5.8.2:
    no hold since W1.84), the wall light on a catch-all only and the external light held nowhere still are."""
    entries = FINISHES + SKIRTING + [_entry("h1", "power.twin_socket_nr"),
                                     _entry("c1", "5.8.other") | {"rows": ["s9.r3"]}]
    rep = _job(schedules=[{"id": "s9", "kind": "not_takeoff", "reason": "a key"}], rows=_key_rows("s9", KEY),
               entries=entries)
    assert rep["hidden_keys"] == {"s9": 3}
    assert "key s9 on P001 typed not_takeoff but holds 3 take-off items" in rep["misses"]
