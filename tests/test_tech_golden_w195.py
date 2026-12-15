"""Technical golden set, W1.95: the type a page names for a room or a storey (cause K33; tech-golden.md, golden bug
register; ADR 0066). An invented two-storey house; numbers and node ids only: no firm's text, no model.

K33  the inventory keeps the unnamed node (floor, wall or ceiling finish, skirting, upper floor structure or deck)
     where a finishes schedule, a room tag, a note or a section names the type; the plain judge matches exact nodes,
     so the firm's typed line is never found. Drawings first, never a guess: a room no page types keeps the unnamed
     entry and its question.
"""
import json

import pytest

from extract import fillcheck as F
from extract import keyset as K
from extract import keyset_rules as R

pytestmark = [pytest.mark.techgolden]

DIC = json.loads(K.DICTIONARY.read_text(encoding="utf-8"))
NODES = K.dict_nodes(DIC)

GF = ["KITCHEN", "LIVING", "WC"]
FF = ["BEDROOM 1", "BEDROOM 2", "BATHROOM", "LANDING"]
FLOOR, WALL, CEIL = "floor_finish.unspecified_finish", "wall_finish.unspecified_finish", "ceiling.unspecified_finish"


def _page(ref, title, notes="", tags=""):
    return {"ref": ref, "kind": "plan", "title": title, "file": "house.pdf", "tags": tags, "notes": notes}


def _inp(notes=None, rows=None, tags=None):
    notes, tags = notes or {}, tags or {}
    pages = [_page("P001", "Ground Floor Plan", notes.get("P001", ""), tags.get("P001", "")),
             _page("P002", "First Floor Plan", notes.get("P002", ""), tags.get("P002", "")),
             _page("P003", "Sections", notes.get("P003", ""), tags.get("P003", ""))]
    texts = {"P001": " ".join(["x"] + GF).lower(), "P002": " ".join(["x"] + FF).lower(), "P003": "x"}
    for k in texts:
        texts[k] += " " + K._flat(tags.get(k, ""))
    sch = rows or {"rows": [], "schedules": []}
    for r in sch["rows"]:                          # as keyset_inputs: a page's text holds its tables' cells
        texts[r["page"]] += " " + K._flat(" ".join(map(str, r["cells"].values())))
    return pages, {"pages": pages, "specs": [], "rows": sch,
                   "texts": {k: {"text": v, "notes": K._flat(notes.get(k, ""))} for k, v in texts.items()},
                   "rooms": {"P001": list(GF), "P002": list(FF)}}


def _entry(eid, node, storeys=("all",), page="P001", status="confirmed", **kw):
    n = NODES[node]
    return {"id": eid, "node": node, "group": n["group"], "element": n["element"], "outcome": "listed",
            "type": {"status": status, "page": page, "label": "x", "rung": "plan_label", "codes": [],
                     "axes": dict(n.get("type") or {})},
            "locator": {"page": page, "label": "x"}, "buildings": ["B1"], "storeys": list(storeys), "rooms": [],
            "rows": [], "unit": n["unit"], "flags": [], "page": None, "expect_count": None} | kw


def _ks(entries):
    qs = [{"id": f"q{i + 1}", "entry": e["id"], "node": e["node"], "kind": "type", "page": None, "text": "which?"}
          for i, e in enumerate(entries) if e["type"]["status"] == "to_confirm"]
    return {"schema": K.SCHEMA, "version": 1, "buildings": [{"id": "B1"}, {"id": "site"}], "schedules": [],
            "entries": list(entries), "questions": qs}


def _listed(ks, prefix):
    """{node: {storey: rooms}} of the listed entries on nodes starting with prefix."""
    out = {}
    for e in ks["entries"]:
        if e["outcome"] == "listed" and e["node"].startswith(prefix):
            for s in e["storeys"]:
                out.setdefault(e["node"], {}).setdefault(s, []).extend(e.get("rooms") or [])
    return {n: {s: sorted(r) for s, r in v.items()} for n, v in out.items()}


def _schedule(rows):
    cols = ["Room", "Floor", "Walls", "Ceiling"]
    return {"schedules": [{"id": "sch1", "title": "Room Finishes Schedule", "pages": ["P002"], "columns": cols,
                           "roles": {"location": "Room"}}],
            "rows": [{"id": f"sch1.r{i + 1}", "schedule": "sch1", "page": "P002", "tag": None, "axes": {}, "count": 1,
                      "cells": dict(zip(cols, r))} for i, r in enumerate(rows)]}


def _run(inp, entries=()):
    ks = _ks([_entry("e1", "fnd.strip_m", storeys=("gf",))] + list(entries))
    ks["schedules"] = [{"id": s["id"], "kind": "finish"} for s in inp["rows"]["schedules"]]
    R.room_finishes(ks, DIC, inp)                  # W1.73, which now ends with W1.95's room types
    assert K.check_keyset(ks, DIC, inp["rows"], inp["texts"]) == []
    return ks


def test_w195_a_finishes_schedule_types_every_room_and_leaves_no_unnamed_floor():
    """Old: `roomfinish` made the unnamed floor per storey and room kind; the schedule's carpet, tiles and timber
    were never entries (the schedule was not registered as a floor finish legend), so three firm lines were lost."""
    _, inp = _inp(rows=_schedule([("Kitchen", "Porcelain tiles", "", ""), ("Living", "Engineered oak", "", ""),
                                  ("WC", "Porcelain tiles", "", ""), ("Bedroom 1", "Carpet", "", ""),
                                  ("Bedroom 2", "Carpet", "", ""), ("Bathroom", "Porcelain tiles", "", ""),
                                  ("Landing", "Carpet", "", "")]))
    ks = _run(inp)
    floors = _listed(ks, "floor_finish.")
    assert FLOOR not in floors
    assert floors["floor_finish.carpet_finish"] == {"ff": ["BEDROOM 1", "BEDROOM 2", "LANDING"]}
    assert floors["floor_finish.tiles_tile"] == {"gf": ["KITCHEN", "WC"], "ff": ["BATHROOM"]}
    assert floors["floor_finish.timber_finish"] == {"gf": ["LIVING"]}
    three = {"floor_finish.carpet_finish", "floor_finish.tiles_tile", "floor_finish.timber_finish"}
    typed = [e for e in ks["entries"] if e["outcome"] == "listed" and e["node"] in three]
    assert len(typed) == 5                       # one per type and storey room kind: tiles x3, timber, carpet
    assert all(e["type"]["status"] == "confirmed" and e["type"]["page"] == "P002" for e in typed)
    old = [e for e in ks["entries"] if e["node"] == FLOOR]
    assert old and all(e["outcome"] == "question" and e.get("counted_in") for e in old)


def test_w195_a_room_no_page_types_keeps_the_unnamed_entry_and_its_question():
    """Rule 4: the landing's floor is drawn, its type printed nowhere: it stays on the unnamed node, a question."""
    _, inp = _inp(rows=_schedule([("Bedroom 1", "Carpet", "", ""), ("Bedroom 2", "Carpet", "", ""),
                                  ("Bathroom", "Ceramic floor tiles", "", "")]))
    ks = _run(inp)
    floors = _listed(ks, "floor_finish.")
    assert floors[FLOOR]["ff"] == ["LANDING"]
    assert floors["floor_finish.carpet_finish"] == {"ff": ["BEDROOM 1", "BEDROOM 2"]}
    left = next(e for e in ks["entries"] if e["node"] == FLOOR and e["outcome"] == "listed" and "ff" in e["storeys"]
                and e["rooms"] == ["LANDING"])
    qs = [q for q in ks["questions"] if q["entry"] == left["id"] and q["kind"] == "type"]
    assert len(qs) == 1 and "LANDING" in qs[0]["text"] and "No page names it" in qs[0]["text"]
    assert floors[FLOOR]["gf"] == ["KITCHEN", "LIVING", "WC"]       # nothing printed downstairs: unchanged


def test_w195_bathroom_wall_tiling_named_in_a_note_is_a_wall_tiling_entry():
    """A notes line naming the room and its wall tiling: the typed node, to confirm with a question quoting it (N4:
    a note is no rung); the other rooms keep the unnamed wall finish."""
    _, inp = _inp(notes={"P002": "Bathroom walls: ceramic wall tiling full height."})
    ks = _run(inp)
    walls = _listed(ks, "wall_finish.")
    assert walls["wall_finish.tiles_tile"] == {"ff": ["BATHROOM"]}
    assert walls[WALL]["ff"] == ["BEDROOM 1", "BEDROOM 2", "LANDING"] and walls[WALL]["gf"] == GF
    t = next(e for e in ks["entries"] if e["node"] == "wall_finish.tiles_tile")
    assert t["type"]["status"] == "to_confirm" and t["type"]["seen"]["page"] == "P002"
    assert any(q["entry"] == t["id"] and "wall tiling" in q["text"] for q in ks["questions"])


def test_w195_a_storey_wide_ceiling_note_types_every_room_ceiling():
    """'Ceilings: 12.5mm plasterboard and skim' names no room: it types every room's ceiling on every storey."""
    _, inp = _inp(notes={"P003": "Ceilings: 12.5mm plasterboard and skim."})
    ks = _run(inp)
    ceil = _listed(ks, "ceiling.")
    assert CEIL not in ceil
    assert ceil["ceiling.plasterboard_board"] == {"gf": ["KITCHEN", "LIVING"] + ["WC"],
                                                  "ff": ["BATHROOM", "BEDROOM 1", "BEDROOM 2", "LANDING"]}


def test_w195_a_section_note_types_the_upper_floor_joists_and_deck():
    """The unnamed upper floor structure and deck take the joist and board a section line names; a garage ceiling
    joist line is not the upper floor."""
    notes = {"P003": "22mm chipboard flooring on 200x50mm C24 softwood joists at 400mm c/c.\n"
                     "100x50mm treated s.w. timber ceiling joists to garage."}
    _, inp = _inp(notes=notes)
    ks = _run(inp, [_entry("e2", "upper_floor.not_stated", ("ff",), "P003", "to_confirm"),
                    _entry("e3", "upper_floor.not_stated_board", ("ff",), "P003", "to_confirm")])
    up = _listed(ks, "upper_floor.")
    assert set(up) == {"upper_floor.softwood_joist", "upper_floor.chipboard_board"}
    e2 = next(e for e in ks["entries"] if e["id"] == "e2")
    assert e2["node"] == "upper_floor.softwood_joist" and e2["type"]["status"] == "to_confirm"
    assert not any(q["entry"] == "e2" and q["text"] == "which?" for q in ks["questions"])


def test_w195_no_type_printed_or_two_types_on_one_line_types_nothing():
    """Never a guess: 'allow for tiling' names no surface; a line naming carpet and timber for one floor is
    ambiguous; an upper floor with no joist word stays not stated. The W1.73 entries stand as they were."""
    notes = {"P002": "Bathroom: allow for tiling.\nBedroom floors: carpet or timber to client choice.",
             "P003": "Joist span as shown."}
    pages, inp = _inp(notes=notes)
    ks = _run(inp, [_entry("e2", "upper_floor.not_stated", ("ff",), "P003", "to_confirm")])
    assert set(_listed(ks, "floor_finish.")) == {FLOOR, "floor_finish.unspecified_skirting_m",
                                                 "floor_finish.skirting_paint_m2"}
    assert set(_listed(ks, "wall_finish.")) == {WALL}
    assert next(e for e in ks["entries"] if e["id"] == "e2")["node"] == "upper_floor.not_stated"
    assert not [m for m in F.fill_check(pages, inp, ks, DIC)["misses"] if m.startswith(("storey ", "skirting"))]


def test_w195_typed_rooms_still_pass_test_1_and_the_rebuild_rule_is_registered():
    """Typed room entries cover their storey's surface for test 1; `roomtype` runs alone on a built inventory."""
    pages, inp = _inp(rows=_schedule([("Bedroom 1", "Carpet", "Plasterboard and skim", "Plasterboard")]))
    ks = _run(inp)
    assert not [m for m in F.fill_check(pages, inp, ks, DIC)["misses"] if m.startswith(("storey ", "skirting"))]
    assert "roomtype" in K.REBUILDS
    assert R.room_types(ks, DIC, inp) == []          # run again: nothing left to move


def test_w195_a_line_naming_a_room_the_plans_do_not_draw_is_not_storey_wide():
    """The F-007 shape: a note on the walls 'to bathrooms' where the plan spells its room otherwise. Read as naming
    no room, it typed every room's walls; it names a room, just none drawn, so it types nothing (never a guess)."""
    _, inp = _inp(notes={"P002": "Internal walls to shower rooms to have an extra layer of 18mm ply behind the "
                                 "plasterboard."})
    ks = _run(inp)
    assert set(_listed(ks, "wall_finish.")) == {WALL}


def test_w195_a_skirting_line_types_the_rooms_it_names_and_the_rest_keep_the_unnamed_skirting():
    """'Skirting to bedrooms: 100mm timber ogee' names the bedrooms: their skirting goes to the timber node (to
    confirm, a note); the landing and bathroom upstairs, and every room downstairs, keep the unnamed skirting and its
    question. Old: no rule read the line; every room stayed unnamed."""
    pages, inp = _inp(notes={"P002": "Skirting to bedrooms: 100mm timber ogee."})
    ks = _run(inp)
    sk = _listed(ks, "floor_finish.")
    assert sk["floor_finish.timber_skirting_m"] == {"ff": ["BEDROOM 1", "BEDROOM 2"]}
    assert sk["floor_finish.unspecified_skirting_m"] == {"gf": ["KITCHEN", "LIVING", "WC"],
                                                          "ff": ["BATHROOM", "LANDING"]}
    t = next(e for e in ks["entries"] if e["node"] == "floor_finish.timber_skirting_m")
    assert t["type"]["status"] == "to_confirm" and any(q["entry"] == t["id"] and "ogee" in q["text"]
                                                       for q in ks["questions"])
    left = next(e for e in ks["entries"] if e["node"] == "floor_finish.unspecified_skirting_m"
                and e["outcome"] == "listed" and e["rooms"] == ["LANDING"])
    assert any(q["entry"] == left["id"] and q["kind"] == "type" and "LANDING" in q["text"] for q in ks["questions"])
    assert not [m for m in F.fill_check(pages, inp, ks, DIC)["misses"] if m.startswith(("storey ", "skirting"))]
