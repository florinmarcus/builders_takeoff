"""Technical golden set, W1.120 (ADR 0066; causes.md K52): three checks quiet where they should fire.

Golden bugs (W1.117 F-012 and F-007 houses r1 and r2, main 6c8e665; numbers only):
  K52a  P210: an inventory may hold a services legend as schedule rows (kind me_legend; F-012) and not as `legend`
        items (F-007): every symbols check (W1.55, W1.60, W1.92, W1.113) read `legend` only, so all were blind on
        F-012 (29 entries). Read with the rows, five false findings came first: a kind repeated in each sheet's
        legend, an m2 count against symbols, 'by the boiler' read as a boiler counted, '1G2W' not naming
        '1G 2W switch', a legend kind none of the sheets draws, and downlights moved to another entry by id
  K52b  I13 (tray -> screen) held a screen entry on gf only as held for the trays on ff: the inventory added none
        on ff, the house could not count one there (its level check refuses a storey the entry lacks), and the
        implied check skipped a storey no companion entry covers: 1 screen vs 5, silent
  D3    (control) door entries of one class split over three entries sum per storey (F-012 FD30 e96, e383, e384):
        D3 was right on the W1.117 houses; the answer's 15 FD30 and 3 pairs are a doubt (the schedule prints 10
        internal FD30 rows and 1 internal pair)

Bench T-W1120 (invented, no firm data, no model).
"""
import copy

from extract import dictionary as DI
from extract import keyset as K
from extract import keyset_implies as KI
from extract.measurement import carry as CA
from extract.measurement import coverage as C
from extract.measurement import services as S

import pytest

pytestmark = [pytest.mark.techgolden]

DIC = DI.load()
NODES = K.dict_nodes(DIC)


def _e(i, node, storeys, **kw):
    n = NODES[node]
    return {"id": i, "node": node, "group": n["group"], "element": n["element"], "outcome": "listed",
            "unit": n["unit"], "buildings": ["B1"], "storeys": list(storeys),
            "type": {"status": "confirmed", "codes": [], "page": "P003"}, "rows": [], "flags": [],
            "locator": {"page": "P003", "label": "x"}} | kw


def _q(i, storey, v, refs, basis="", unit="nr", room=None):
    return {"entry": i, "building": "B1", "storey": storey, "value": v, "unit": unit, "refs": refs, "basis": basis,
            "room": room}


# ---------- K52a: legend rows read as legend items ----------
# Two services sheets (gf P003, ff P004), each printing the same legend as a table: rows sch1.* on P003, sch2.* on
# P004 (a kind printed again on the next sheet, once with a ' - MEDIA PLATE' tail and a blank tag).
LEG = [("2G", "TWIN SOCKET", "twin socket"), ("2G", "TWIN SOCKET HIGH LEVEL", "twin socket high"),
       ("DP", "DATA POINT", "data point"), ("NET", "NETWORK POINT", "network point"),
       ("switch", "1 GANG 2 WAY LIGHT SWITCH", "1G 2W switch"), ("2", "2 GANG 1 WAY LIGHT SWITCH", "2G 1W switch"),
       ("DL", "RECESSED DOWNLIGHT", "downlight"), ("CO", "CO DETECTOR", "CO detector"),
       ("B", "BOILER", "boiler"), ("UFH", "UNDERFLOOR HEATING", "underfloor heating")]
ROWS = ([{"id": f"sch1.r{n}", "tag": t, "cells": {"Symbol": t, "Description": d}} for n, (t, d, _) in enumerate(LEG, 1)]
        + [{"id": f"sch2.r{n}", "tag": "" if t == "DP" else t,
            "cells": {"Symbol": "" if t == "DP" else t, "Description": d + (" - MEDIA PLATE" if t == "DP" else "")}}
           for n, (t, d, _) in enumerate(LEG, 1)])
TOTALS = {"P003": {"twin socket": 6, "twin socket high": 2, "data point": 3, "network point": 0, "1G 2W switch": 2,
                   "2G 1W switch": 1, "downlight": 10, "CO detector": 1, "boiler": 1},
          "P004": {"twin socket": 4, "twin socket high": 0, "data point": 2, "network point": 0, "1G 2W switch": 1,
                   "2G 1W switch": 0, "downlight": 8, "CO detector": 0, "boiler": 0}}
GROUNDS = {f"SYM-{p}": {"legend": [{"symbol": k, "meaning": d} for _, d, k in LEG], "rooms": [],
                        "totals": TOTALS[p]} for p in ("P003", "P004")}


def _rows(*ns):
    return [f"sch{s}.r{n}" for n in ns for s in (1, 2)]


LKS = {"job": "T-W1120", "buildings": [{"id": "B1"}], "questions": [],
       "schedules": [{"id": "sch1", "kind": "me_legend"}, {"id": "sch2", "kind": "me_legend"}],
       "entries": [_e("e1", "power.twin_socket_nr", ["gf", "ff"], rows=_rows(1, 2)),
                   _e("e2", "comms.data_outlet_nr", ["gf", "ff"], rows=_rows(3, 4)),
                   _e("e3", "lighting.switch_nr", ["gf", "ff"], rows=_rows(5, 6)),
                   _e("e4", "lighting.downlight_nr", ["gf", "ff"], rows=_rows(7)),
                   _e("e5", "lighting.sealed_ceiling_nr", ["gf"]),
                   _e("e6", "comms.co_detector_nr", ["gf"], rows=_rows(8)),
                   _e("e7", "heating.wet_ufh_m2", ["gf"], rows=_rows(10))]}


def _right():
    """Every kind counted as drawn, written as a house writes it: '1G2W', 'by the boiler', downlights in wet rooms
    moved to e5 by id, underfloor heating in m2 citing the services sheet."""
    return {"results": [], "questions": [], "quantities": [
        _q("e1", "gf", 8, ["SYM-P003"], "twin socket 6 + twin socket high 2"),
        _q("e1", "ff", 4, ["SYM-P004"], "twin socket 4"),
        _q("e2", "gf", 3, ["SYM-P003"], "DP 3"), _q("e2", "ff", 2, ["SYM-P004"], "DP 2"),
        _q("e3", "gf", 3, ["SYM-P003"], "1G2W 2, 2G1W 1"), _q("e3", "ff", 1, ["SYM-P004"], "1G2W 1"),
        _q("e4", "gf", 7, ["SYM-P003"], "downlights 10, less the 3 in the shower room (in e5)"),
        _q("e4", "ff", 8, ["SYM-P004"], "downlights 8"),
        _q("e5", "gf", 3, ["SYM-P003"], "IP65 downlights in the shower room"),
        _q("e6", "gf", 1, ["SYM-P003"], "CO symbol in the utility, by the boiler"),
        _q("e7", "gf", 64.5, ["SYM-P003", "S010"], "gf inside area", unit="m2")]}


def _ks():
    return S.legend_from_rows(copy.deepcopy(LKS), ROWS)


def _findings(ks, house):
    return ([(f.entry, f.text) for f in S.services_findings(ks, house, NODES, GROUNDS)]
            + [(f.entry, f.text) for f in S.legend_items_uncounted(ks, house, GROUNDS)])


def test_w1120_legend_rows_become_one_item_per_kind():
    ks = _ks()
    e2 = next(e for e in ks["entries"] if e["id"] == "e2")
    assert [x["text"] for x in e2["legend"]] == ["DATA POINT - MEDIA PLATE", "NETWORK POINT"]
    assert [x["symbol"] for x in e2["legend"]] == ["DP", "NET"]
    e3 = next(e for e in ks["entries"] if e["id"] == "e3")
    assert [x["symbol"] for x in e3["legend"]] == ["", ""]           # 'switch' and '2' name no kind
    assert LKS["entries"][0].get("legend") is None                    # the frozen key set is not changed


def test_w1120_a_kind_short_on_legend_rows_is_sent_back():
    """Fails on main: an entry holding its legend as rows has no `legend`, every symbols check skipped it."""
    house = _right()
    house["quantities"][0] = _q("e1", "gf", 6, ["SYM-P003"], "twin socket 6")     # the high level 2 left out
    got = _findings(_ks(), house)
    assert any(i == "e1" and "symbols 12, house 10" in t for i, t in got), got
    assert any(i == "e1" and "TWIN SOCKET HIGH LEVEL" in t for i, t in got), got
    assert {i for i, _ in got} == {"e1"}


def test_w1120_a_storey_moved_on_legend_rows_is_sent_back():
    house = _right()
    house["quantities"][2:4] = [_q("e2", "gf", 4, ["SYM-P003"], "DP 4"), _q("e2", "ff", 1, ["SYM-P004"], "DP 1")]
    got = _findings(_ks(), house)
    assert [i for i, t in got if "not sheet by sheet" in t] == ["e2"], got


def test_w1120_the_right_house_is_quiet():
    """The five false findings the rows first gave on F-012 (kind per sheet, m2, 'by the boiler', '1G2W', a kind
    none drawn, a count moved by id) are all quiet."""
    assert _findings(_ks(), _right()) == []


def test_w1120_an_entry_with_legend_items_keeps_them():
    ks = copy.deepcopy(LKS)
    ks["entries"][1] = ks["entries"][1] | {"legend": [{"row": "x.r1", "item": 1, "symbol": "DP", "text": "Data"}]}
    got = S.legend_from_rows(ks, ROWS)
    assert got["entries"][1]["legend"] == [{"row": "x.r1", "item": 1, "symbol": "DP", "text": "Data"}]


# ---------- K52b: I13 on the parent's storeys ----------

def _san_ks():
    return {"job": "T-W1120", "buildings": [{"id": "B1"}], "questions": [], "schedules": [], "entries": [
        _e("e10", "sanitary.shower_tray_nr", ["ff"]), _e("e11", "sanitary.level_shower_nr", ["gf"]),
        _e("e12", "sanitary.shower_valve_nr", ["gf", "ff"]), _e("e13", "san_anc.shower_screen_nr", ["gf"])]}


def test_w1120_a_screen_held_on_another_storey_only_is_added_on_the_trays_storey():
    """Fails on main: the gf screen entry counted as held for the ff trays; no ff screen. W1.125 (K56): the gf
    entry is widened to ff (a second entry on the node is refused by the inventory check)."""
    ks = _san_ks()
    rows = [r for r in KI.load() if r["id"] == "I13"]
    added = KI.implied_companions(ks, DIC, rows=rows)
    made = [e for e in ks["entries"] if e["id"] in added]
    assert [(e["id"], e["storeys"], [w["rule"] for w in e["widened"]]) for e in made] == [("e13", ["gf", "ff"],
                                                                                          ["I13"])]


def test_w1120_a_screen_held_on_the_trays_storey_adds_nothing():
    ks = _san_ks()
    ks["entries"][3]["storeys"] = ["gf", "ff"]
    assert KI.implied_companions(ks, DIC, rows=[r for r in KI.load() if r["id"] == "I13"]) == []


def test_w1120_trays_on_a_storey_no_screen_entry_covers_are_sent_back():
    """Fails on main: no companion entry covered ff, the check skipped the storey (F-007: 4 trays, 1 screen)."""
    house = {"results": [], "questions": [], "quantities": [
        _q("e10", "ff", 1, ["P002"], "tray", room=r) for r in ("Ensuite 1", "Ensuite 2", "Bathroom")]
        + [_q("e11", "gf", 1, ["P002"], "wet room", room="WC"), _q("e13", "gf", 1, ["P002"], "screen", room="WC")]}
    got = CA.implied_findings(_san_ks(), NODES, house)
    assert [i for i, _ in got] == ["e13"], got
    assert "B1 ff: 3 shower_tray_nr counted on ff" in got[0][1] and "['gf'] only" in got[0][1]
    assert "Ensuite 1, Ensuite 2, Bathroom" in got[0][1]


def test_w1120_trays_with_their_screens_are_quiet():
    ks = _san_ks()
    ks["entries"][3]["storeys"] = ["gf", "ff"]
    house = {"results": [], "questions": [], "quantities": [
        _q("e10", "ff", 2, ["P002"], "trays"), _q("e13", "ff", 2, ["P002"], "screens")]}
    assert CA.implied_findings(ks, NODES, house) == []


# ---------- D3 (control): one class split over entries ----------

def test_w1120_control_d3_sums_a_class_split_over_three_entries():
    cols = ["Door No.", "Location", "Level", "Size", "Wall thickness", "Fire rated"]
    rows = [["D01", "Study", "Ground Floor", "826 x 2040", "100mm", "FD30"],
            ["1D01", "Bed 1", "First Floor", "826 x 2040", "100mm", "FD30"],
            ["1D02", "Bed 2", "First Floor", "826 x 2040", "100mm", "FD30"],
            ["1D03", "Bed 3", "First Floor", "826 x 2040", "100mm", "FD30"]]
    sheets = {"P001": {"tables": [{"id": "s1", "title": "DOOR SCHEDULE", "columns": cols, "rows": rows}]}}
    ks = {"entries": [_e(i, "int_door.room_fd30", ["gf", "ff"]) for i in ("e20", "e21", "e22")]}
    right = {"quantities": [_q("e20", "gf", 1, ["P001:s1/r1"]), _q("e20", "ff", 1, ["P001:s1/r2"]),
                            _q("e21", "ff", 1, ["P001:s1/r3"]), _q("e22", "ff", 1, ["P001:s1/r4"])]}
    assert C.door_rows_differ(ks, right, NODES, sheets) == []
    short = {"quantities": right["quantities"][:3]}
    got = C.door_rows_differ(ks, short, NODES, sheets)
    assert any("fire rated FD30 on ff" in f.text and "lists 3 internal rows, the house counts 2" in f.text
               for f in got), [f.text for f in got]


# ---------- the wiring: the house loads the legend rows beside the key set ----------

def _frozen(tmp_path, rows: bool):
    import json
    folder = tmp_path / "keyset" / "keyset.v1-dictionary.v2"
    ks = copy.deepcopy(LKS) | {"version": 1, "hashes": {}}
    ks["entries"] = ks["entries"] + [_e("e30", "5.8.other", ["gf"], rows=_rows(9))]
    K.freeze(folder, ks, [])
    if rows:
        (folder / "rows.json").write_text(json.dumps({"rows": ROWS}), encoding="utf-8")
    return folder / "keyset.json"


def test_w1120_the_house_loads_legend_items_from_the_rows_beside_the_key_set(tmp_path):
    """Fails on main: `load_keyset` read the key set alone, so F-012's legend entries had no items."""
    from extract import house8 as H8
    path = _frozen(tmp_path, rows=True)
    ks = H8.load_keyset(path)
    e2 = next(e for e in ks["entries"] if e["id"] == "e2")
    assert [x["text"] for x in e2["legend"]] == ["DATA POINT - MEDIA PLATE", "NETWORK POINT"]
    assert K.verify(path)                                             # the frozen file is not changed


def test_w1120_control_no_rows_file_loads_the_key_set_as_it_is(tmp_path):
    from extract import house8 as H8
    ks = H8.load_keyset(_frozen(tmp_path, rows=False))
    assert not any(e.get("legend") for e in ks["entries"])


def test_w1120_a_catch_all_counts_its_rows_once_with_legend_items_from_them(tmp_path):
    """A catch-all holding 2 legend rows (one kind on two sheets) is 2 key rows, not 2 rows + 1 item from them."""
    from extract import house8 as H8
    ks = H8.load_keyset(_frozen(tmp_path, rows=True))
    qs = [q for q in H8.catch_all_questions(ks, NODES) if q["entry"] == "e30"]
    assert len(qs) == 1 and "holds 2 key rows" in qs[0]["text"], qs
