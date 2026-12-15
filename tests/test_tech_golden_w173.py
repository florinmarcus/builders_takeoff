"""Technical golden set, W1.73: finishes and skirting from the drawn rooms of every storey (causes K1a, K1b, K5b;
tech-golden.md, golden bug register; ADR 0066). An invented two-storey house; numbers and node ids only: no firm's
text, no model.

K1a  a storey drawn with rooms gets no floor, wall or ceiling finish entry
K1b  one unnamed floor finish over all storeys; a printed screed made `floorsplit` leave the whole building (r7 F-007)
K5b  no skirting entry in m, or a painted skirting with no decoration entry
"""
import copy
import json

import pytest

from extract import fillcheck as F
from extract import keyed as KD
from extract import keyset as K
from extract import keyset_rules as R

pytestmark = [pytest.mark.techgolden]

DIC = json.loads(K.DICTIONARY.read_text(encoding="utf-8"))
NODES = K.dict_nodes(DIC)

# the house: two storeys, no finish word on any sheet. Room: (area m2, perimeter m), as WALL RUNS would give them
GF = {"KITCHEN": (20.0, 18.0), "LIVING": (24.0, 20.0), "WC": (2.0, 6.0)}
FF = {"BEDROOM 1": (14.0, 15.0), "BEDROOM 2": (12.0, 14.0), "BATHROOM": (6.0, 10.0), "LANDING": (5.0, 9.0)}
HEIGHT = 2.4                                    # floor to ceiling, from a section
ROOMS = {"gf": GF, "ff": FF}


def _page(ref, title):
    return {"ref": ref, "kind": "plan", "title": title, "file": "house.pdf", "tags": "", "notes": ""}


def _inp():
    pages = [_page("P001", "Ground Floor Plan"), _page("P002", "First Floor Plan")]
    texts = {"P001": " ".join(["x"] + list(GF)).lower(), "P002": " ".join(["x"] + list(FF)).lower(), "P010": "x"}
    return pages, {"pages": pages, "specs": [], "rows": {"rows": [], "schedules": []},
                   "texts": {k: {"text": v, "notes": ""} for k, v in texts.items()},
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


def _made(ks, node):
    return {(e["storeys"][0], e["type"]["mark"]): e for e in ks["entries"]
            if e["node"] == node and e["outcome"] == "listed" and (e["type"].get("mark") or "").endswith("rooms")}


def _house(ks):
    """What the house measures for each room entry, room by room (its prompt: room areas; perimeter times the floor
    to ceiling height; perimeter for skirting; decoration 0.1 m2 per m). Openings are the house's: none here."""
    per = {"floor_finish.unspecified_finish": lambda a, p: a, "ceiling.unspecified_finish": lambda a, p: a,
           "wall_finish.unspecified_finish": lambda a, p: p * HEIGHT,
           "floor_finish.unspecified_skirting_m": lambda a, p: p, "floor_finish.skirting_paint_m2": lambda a, p: p * 0.1}
    quants, results = [], []
    for e in ks["entries"]:
        if e["node"] not in per or e["outcome"] != "listed" or not e.get("rooms"):
            continue
        s = e["storeys"][0]
        results.append({"entry": e["id"], "outcome": "measured"})
        for i, r in enumerate(e["rooms"]):
            a, p = ROOMS[s][r]
            quants.append({"id": f"{e['id']}.q{i + 1}", "entry": e["id"], "node": e["node"], "building": "B1",
                           "storey": s, "room": r, "layer": NODES[e["node"]].get("layer"), "unit": e["unit"],
                           "value": round(per[e["node"]](a, p), 2), "refs": [f"WR-P00{1 if s == 'gf' else 2}"],
                           "basis": "room size"})
    return {"results": results, "quantities": quants, "questions": [], "assumptions": []}


# ---------- K1a, K5b: a two-storey house with rooms and no finish words ----------

def test_w173_every_storey_with_rooms_gets_its_finishes_and_skirting_wet_and_dry():
    """Old: no rule made them; test 1 flagged each storey (no floor, wall, ceiling finish; no skirting) and the
    house had nothing to measure."""
    pages, inp = _inp()
    ks = _ks([_entry("e1", "fnd.strip_m", storeys=("gf",))])
    before = F.fill_check(pages, inp, ks, DIC)["misses"]
    assert "storey ff: no floor finish" in before and any(m.startswith("skirting: storey gf") for m in before)
    changed = R.room_finishes(ks, DIC, inp)
    assert changed
    want = {("gf", "gf wet rooms"): ["WC"], ("gf", "gf dry rooms"): ["KITCHEN", "LIVING"],
            ("ff", "ff wet rooms"): ["BATHROOM"], ("ff", "ff dry rooms"): ["BEDROOM 1", "BEDROOM 2", "LANDING"]}
    for node in R.ROOM_NODE.values():
        got = _made(ks, node)
        assert {k: e["rooms"] for k, e in got.items()} == want, node
        assert all(e["type"]["status"] == "to_confirm" and e["unit"] == NODES[node]["unit"] for e in got.values())
    deco = {e["storeys"][0]: e["rooms"] for e in ks["entries"] if e["node"] == R.SKIRTING_PAINT}
    assert deco == {"gf": ["KITCHEN", "LIVING", "WC"], "ff": ["BATHROOM", "BEDROOM 1", "BEDROOM 2", "LANDING"]}
    typed = {q["entry"] for q in ks["questions"] if q["kind"] == "type"}
    assert typed == {e["id"] for e in ks["entries"] if e["type"].get("mark")}
    assert K.check_keyset(ks, DIC, inp["rows"], inp["texts"]) == []
    after = F.fill_check(pages, inp, ks, DIC)
    assert not [m for m in after["misses"] if m.startswith(("storey ", "skirting"))]

    # measured from the rooms: the draft keeps each storey's wet rooms and the rest apart, type to confirm
    lines, _ = KD.v13_lines(ks, _house(ks), NODES)
    tot = {}
    for ln in lines:
        e = next(x for x in ks["entries"] if x["id"] == ln["entry"])
        if ln.get("total") or ln.get("quantity") is None or not e["type"].get("mark"):
            continue
        tot[(e["node"], e["type"]["mark"])] = round(tot.get((e["node"], e["type"]["mark"]), 0) + ln["quantity"], 2)
        assert ln["type_status"] == "to_confirm" and ln["questions"]
    assert tot[("floor_finish.unspecified_finish", "gf dry rooms")] == 44.0
    assert tot[("floor_finish.unspecified_finish", "gf wet rooms")] == 2.0
    assert tot[("ceiling.unspecified_finish", "ff dry rooms")] == 31.0
    assert tot[("wall_finish.unspecified_finish", "ff wet rooms")] == 24.0
    assert tot[("floor_finish.unspecified_skirting_m", "ff dry rooms")] == 38.0
    assert tot[("floor_finish.unspecified_skirting_m", "gf wet rooms")] == 6.0
    assert tot[("floor_finish.skirting_paint_m2", "gf rooms")] == 4.4


def test_w173_a_storey_with_dry_rooms_only_gets_one_entry_per_surface():
    pages, inp = _inp()
    inp["rooms"]["P001"] = ["KITCHEN", "LIVING"]
    ks = _ks([])
    R.room_finishes(ks, DIC, inp)
    assert set(_made(ks, "floor_finish.unspecified_finish")) == {("gf", "gf dry rooms"), ("ff", "ff wet rooms"),
                                                                ("ff", "ff dry rooms")}


def test_w173_a_typed_finish_on_a_storey_is_left_as_it_is():
    """A ceiling board and a timber skirting on both storeys, a carpet on ff: those surfaces are named there."""
    _, inp = _inp()
    ks = _ks([_entry("c1", "ceiling.plasterboard_board"), _entry("s1", "floor_finish.timber_skirting_m"),
              _entry("s2", R.SKIRTING_PAINT), _entry("f1", "floor_finish.carpet_finish", storeys=("ff",))])
    R.room_finishes(ks, DIC, inp)
    assert _made(ks, "ceiling.unspecified_finish") == {}
    assert _made(ks, "floor_finish.unspecified_skirting_m") == {}
    assert set(_made(ks, "floor_finish.unspecified_finish")) == {("gf", "gf wet rooms"), ("gf", "gf dry rooms")}
    assert [e["id"] for e in ks["entries"] if e["node"] == R.SKIRTING_PAINT] == ["s2"]


def test_w173_rerun_changes_nothing():
    _, inp = _inp()
    ks = _ks([])
    R.room_finishes(ks, DIC, inp)
    n = len(ks["entries"])
    assert R.room_finishes(ks, DIC, inp) == [] and len(ks["entries"]) == n


# ---------- K1b: the r7-shaped inventory floorsplit left as it was ----------

def _r7():
    """As the r7 F-007 inventories: one unnamed floor finish over all storeys (e62, type to confirm), the screed of
    the floor build-up a section prints (test 1's printed-screed rule asks for it), wall and ceiling board and a
    timber skirting typed over all storeys, no skirting decoration."""
    return _ks([_entry("e40", "floor_finish.sand_cement_screed", storeys=("gf", "ff"), page="P010"),
                _entry("e50", "wall_finish.plasterboard_board"), _entry("e54", "ceiling.plasterboard_board"),
                _entry("e60", "floor_finish.timber_skirting_m"),
                _entry("e62", "floor_finish.unspecified_finish", status="to_confirm")])


def test_w173_a_printed_screed_no_longer_stops_the_floor_split():
    """Old: the screed (a layer under the finish) counted as a floor finish named in the building, so floorsplit
    changed 0 entries (r7 F-007 v3-a)."""
    _, inp = _inp()
    ks = _r7()
    changed = R.floor_split(ks, DIC, inp)
    assert "e62" in changed
    got = {k: e["rooms"] for k, e in _made(ks, "floor_finish.unspecified_finish").items()}
    assert got == {("gf", "gf wet rooms"): ["WC"], ("gf", "gf dry rooms"): ["KITCHEN", "LIVING"],
                   ("ff", "ff wet rooms"): ["BATHROOM"], ("ff", "ff dry rooms"): ["BEDROOM 1", "BEDROOM 2", "LANDING"]}
    e62 = next(e for e in ks["entries"] if e["id"] == "e62")
    assert (e62["outcome"], e62["counted_in"]) == ("question", changed[1])
    assert K.check_keyset(ks, DIC, inp["rows"], inp["texts"]) == []


def test_w173_roomfinish_on_the_r7_shape_splits_the_floor_and_adds_the_skirting_decoration():
    pages, inp = _inp()
    ks = _r7()
    assert "skirting: a painted kind listed, no skirting decoration entry or question (3.2.1 m2)" in \
        F.fill_check(pages, inp, ks, DIC)["misses"]
    R.room_finishes(ks, DIC, inp)
    assert len(_made(ks, "floor_finish.unspecified_finish")) == 4
    assert _made(ks, "wall_finish.unspecified_finish") == {} and _made(ks, "ceiling.unspecified_finish") == {}
    assert sorted(e["storeys"][0] for e in ks["entries"] if e["node"] == R.SKIRTING_PAINT) == ["ff", "gf"]
    assert next(e for e in ks["entries"] if e["id"] == "e62")["outcome"] == "question"
    assert K.check_keyset(ks, DIC, inp["rows"], inp["texts"]) == []
    assert not [m for m in F.fill_check(pages, inp, ks, DIC)["misses"] if m.startswith(("storey ", "skirting"))]


def test_w173_after_floorsplit_roomfinish_keeps_the_floor_entries():
    _, inp = _inp()
    ks = _r7()
    R.floor_split(ks, DIC, inp)
    n = len(_made(ks, "floor_finish.unspecified_finish"))
    R.room_finishes(ks, DIC, inp)
    assert len(_made(ks, "floor_finish.unspecified_finish")) == n == 4


def test_w173_the_rule_is_a_named_rebuild():
    assert "roomfinish" in K.REBUILDS and copy.deepcopy(R.ROOM_NODE)["skirting"] == "floor_finish.unspecified_skirting_m"


# ---------- no CAD layers: the rooms come from the transcript, the sizes from the printed chains ----------

def test_w173_no_cad_sheet_a_room_with_no_size_is_a_question_naming_it_never_a_guess():
    """Manager, 15 Dec: on F-007 the plan sheet has no CAD layers and the scan read 5 of 60 room outlines. The
    inventory's rooms come from the transcript (the names the plan prints), not from code outlines, so the entries
    are still listed; the house measures each room from the printed dimension chains (P002:dN). A room it could not
    size is a code question naming the room and the sheet: no number for it, the other rooms stand."""
    from extract import house8 as H8
    _, inp = _inp()
    ks = _ks([])
    R.room_finishes(ks, DIC, inp)
    e = _made(ks, "floor_finish.unspecified_finish")[("ff", "ff dry rooms")]
    assert e["rooms"] == ["BEDROOM 1", "BEDROOM 2", "LANDING"] and e["outcome"] == "listed"
    chains = {"BEDROOM 1": "3500*4000/1000000", "BEDROOM 2": "3000*4000/1000000"}     # LANDING: no chain read
    house = {"frame": [], "results": [{"entry": e["id"], "outcome": "measured"}], "questions": [],
             "quantities": [{"id": f"{e['id']}.q{i + 1}", "entry": e["id"], "node": e["node"], "building": "B1",
                             "storey": "ff", "room": f"ff.{r.lower()}", "layer": "finish", "unit": "m2",
                             "expr": x, "value": round(eval(x), 2), "refs": [f"P002:d{i + 1}"], "basis": "chain"}
                            for i, (r, x) in enumerate(chains.items())]}
    added = H8.settle(ks, NODES, house)
    room_q = [q for q in added if q["kind"] == "room_size"]
    assert [(q["entry"], "LANDING" in q["text"], "P002" in q["text"]) for q in room_q] == [(e["id"], True, True)]
    assert not any("BEDROOM" in q["text"] for q in room_q)
    assert sum(q["value"] for q in house["quantities"]) == 26.0                     # nothing added for the landing
