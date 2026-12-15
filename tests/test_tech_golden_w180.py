"""Technical golden set, W1.80: storeys read from the views on a sheet (cause K24; tech-golden.md, golden bug
register; ADR 0066, ADR 0084). An invented two-storey house drawn on one sheet; room names and node ids only: no
firm's text, no model.

K24  the storey was read from the page title only: a sheet that draws the ground and first floor plans, its title
     naming no storey, gave no storey, so `roomfinish` and the storey finish checks of test 1 did nothing (r7 F-007)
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
FF = ["BEDROOM 1", "BEDROOM 2", "BATHROOM"]
VIEWS = {"v1": "Proposed Ground Floor Plan", "v2": "Proposed First Floor Plan", "v3": "Section A-A"}


def _page(ref, title):
    return {"ref": ref, "kind": "plan", "title": title, "file": "house.pdf", "tags": "", "notes": ""}


def _one_sheet(extra=()):
    """P001 'Proposed Plans': both storeys in two views; the rooms carry their view (transcript `rooms[].view`)."""
    pages = [_page("P001", "Proposed Plans")]
    pairs = [(r, VIEWS["v1"]) for r in GF] + [(r, VIEWS["v2"]) for r in FF] + list(extra)
    return pages, {"pages": pages, "specs": [], "rows": {"rows": [], "schedules": []},
                   "texts": {"P001": {"text": " ".join(["x"] + GF + FF).lower(), "notes": ""}},
                   "rooms": {"P001": [n for n, _ in pairs]}, "room_views": {"P001": pairs}}


def _sheet_per_storey():
    pages = [_page("P001", "Ground Floor Plan"), _page("P002", "First Floor Plan")]
    return pages, {"pages": pages, "specs": [], "rows": {"rows": [], "schedules": []},
                   "texts": {"P001": {"text": " ".join(["x"] + GF).lower(), "notes": ""},
                             "P002": {"text": " ".join(["x"] + FF).lower(), "notes": ""}},
                   "rooms": {"P001": list(GF), "P002": list(FF)}}


def _ks():
    n = NODES["fnd.strip_m"]
    e = {"id": "e1", "node": "fnd.strip_m", "group": n["group"], "element": n["element"], "outcome": "listed",
         "type": {"status": "confirmed", "page": "P001", "label": "x", "rung": "plan_label", "codes": [],
                  "axes": dict(n.get("type") or {})},
         "locator": {"page": "P001", "label": "x"}, "buildings": ["B1"], "storeys": ["gf"], "rooms": [], "rows": [],
         "unit": n["unit"], "flags": [], "page": None, "expect_count": None}
    return {"schema": K.SCHEMA, "version": 1, "buildings": [{"id": "B1"}, {"id": "site"}], "schedules": [],
            "entries": [e], "questions": []}


def _made(ks):
    return {(e["node"], e["type"]["mark"]): e["rooms"] for e in ks["entries"]
            if e["outcome"] == "listed" and (e["type"].get("mark") or "").endswith("rooms")}


def test_w180_two_storeys_on_one_sheet_give_both_storeys_with_their_rooms():
    """Old: the title 'Proposed Plans' names no storey, so drawn_storeys gave {} and roomfinish changed 0 entries."""
    pages, inp = _one_sheet()
    by, qs = F.storey_rooms(inp)
    assert by == {"gf": {"P001": GF}, "ff": {"P001": FF}} and qs == []
    assert F.drawn_storeys(inp) == {"gf": ["P001"], "ff": ["P001"]}
    assert F.rooms_on(inp, "ff") == FF


def test_w180_roomfinish_adds_entries_for_both_storeys_each_with_its_own_rooms():
    pages, inp = _one_sheet()
    ks = _ks()
    before = F.fill_check(pages, inp, ks, DIC)["misses"]
    assert "storey ff: no floor finish" in before and "storey gf: no floor finish" in before
    assert R.room_finishes(ks, DIC, inp)
    got = _made(ks)
    for node in R.ROOM_NODE.values():
        assert got[(node, "gf wet rooms")] == ["WC"] and got[(node, "gf dry rooms")] == ["KITCHEN", "LIVING"]
        assert got[(node, "ff wet rooms")] == ["BATHROOM"] and got[(node, "ff dry rooms")] == ["BEDROOM 1", "BEDROOM 2"]
    assert {e["storeys"][0]: e["rooms"] for e in ks["entries"] if e["node"] == R.SKIRTING_PAINT} == {
        "gf": sorted(GF), "ff": sorted(FF)}
    assert K.check_keyset(ks, DIC, inp["rows"], inp["texts"]) == []
    after = F.fill_check(pages, inp, ks, DIC)["misses"]
    assert not [m for m in after if m.startswith(("storey", "skirting"))]


def test_w180_a_room_in_no_storey_view_is_a_question_naming_the_sheet_never_a_guess():
    pages, inp = _one_sheet(extra=[("STORE", VIEWS["v3"]), ("SHED", None), ("OLD LOUNGE", "Existing Ground Floor Plan")])
    by, qs = F.storey_rooms(inp)
    assert by == {"gf": {"P001": GF}, "ff": {"P001": FF}}           # the store and shed go to no storey
    assert [q["page"] for q in qs] == ["P001"] and qs[0]["rooms"] == ["STORE", "SHED"]
    ks = _ks()
    assert any(m.startswith("storeys: which storey: sheet P001") for m in F.fill_check(pages, inp, ks, DIC)["misses"])
    R.room_finishes(ks, DIC, inp)
    q = [q for q in ks["questions"] if q["kind"] == "other"]
    assert len(q) == 1 and q[0]["page"] == "P001" and "STORE, SHED" in q[0]["text"]
    assert not any(r in ("STORE", "SHED", "OLD LOUNGE") for e in ks["entries"] for r in e.get("rooms") or [])
    assert not [m for m in F.fill_check(pages, inp, ks, DIC)["misses"] if m.startswith("storey")]
    R.room_finishes(ks, DIC, inp)                                   # run twice: asked once
    assert len([q for q in ks["questions"] if q["kind"] == "other"]) == 1


def test_w180_a_sheet_whose_title_and_views_name_no_storey_shows_none_as_before():
    """A one-storey outbuilding's plan (no storey word anywhere) is left as W1.46 left it: no storey, no question."""
    pages, inp = _one_sheet()
    inp["room_views"] = {"P001": [(n, "Proposed Plan") for n in GF + FF]}
    assert F.storey_rooms(inp) == ({}, [])


def test_w180_control_one_storey_per_sheet_still_reads_the_title():
    pages, inp = _sheet_per_storey()
    assert F.drawn_storeys(inp) == {"gf": ["P001"], "ff": ["P002"]}
    ks = _ks()
    R.room_finishes(ks, DIC, inp)
    got = _made(ks)
    assert got[("floor_finish.unspecified_finish", "ff dry rooms")] == ["BEDROOM 1", "BEDROOM 2"]
    assert got[("floor_finish.unspecified_finish", "gf wet rooms")] == ["WC"]
    assert not [m for m in F.fill_check(pages, inp, ks, DIC)["misses"] if m.startswith(("storey", "skirting"))]


def test_w180_the_title_storey_stands_when_the_views_name_the_same_one():
    pages, inp = _sheet_per_storey()
    inp["room_views"] = {"P001": [(r, "Ground Floor Plan") for r in GF], "P002": [(r, None) for r in FF]}
    assert F.storey_rooms(inp) == ({"gf": {"P001": GF}, "ff": {"P002": FF}}, [])


def test_w180_the_transcript_gives_each_room_its_view_title(tmp_path):
    """The scan's transcript (transcribe.v4: `views[].what`, `rooms[].view`) read into `room_views`."""
    (tmp_path / "transcripts").mkdir()
    body = {"views": [{"id": "v1", "what": VIEWS["v1"]}, {"id": "v2", "what": VIEWS["v2"]}],
            "rooms": [{"name": "KITCHEN", "view": "v1"}, {"name": "BATHROOM", "view": "v2"},
                      {"name": "SHED", "view": "v9"}, {"name": "HALL"}]}
    (tmp_path / "transcripts" / "P001.md").write_text("---\nref: \"P001\"\n---\n```json\n" + json.dumps(body)
                                                       + "\n```\n", encoding="utf-8")
    assert F.transcript_room_views(tmp_path) == {"P001": [("KITCHEN", VIEWS["v1"]), ("BATHROOM", VIEWS["v2"]),
                                                          ("SHED", None), ("HALL", None)]}
