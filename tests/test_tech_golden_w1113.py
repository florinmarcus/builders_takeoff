"""Technical golden set, W1.113 (ADR 0066; causes.md K48): a count equals the schedule rows or the legend symbols
of its kind the drawings print, per storey, within 0; a legend row is a kind, never a count.

Golden bugs (W1.109 F-012 and F-007 houses r1 and r2, main 9bf5956; numbers only):
  K48a  no check held the house's door counts to the door schedule per storey and kind (all, FD30, pairs): the
        W1.112 gap list could not tell a house error (none found) from an answer-sheet doubt (FD30 R90-92)
  K48b  a legend entry's expect_count summed its legend rows (5 kinds x 3 sheets = 'the schedule 15' for 8 data
        outlets drawn): 22 false count questions per F-012 house, and the model shown the wrong number
  K48c  the symbols checks compare totals only: a count moved between two storeys' sheets is silent

Bench house T-W1113 (invented, no firm data, no model). Sheets:
  P001 door schedule s1: D01 300 mm external; D02 FD30 gf; D03 gf none; D04 FD30 gf pair (1500 leaf);
       1D01 FD30S ff (level column); 1D02 ff none; D05 no wall, cited by the external door count (external)
  P002 window schedule s1 headed 'Door No.': never a door row
  SYM-P003 (gf) 3 data points, SYM-P004 (ff) 2 data points
"""
import copy

from extract import dictionary as DI
from extract import house8 as H8
from extract import keyset as K
from extract.measurement import coverage as C
from extract.measurement import services as S
from extract.measurement.validate import count_is_the_schedule, schedule_count

import pytest

pytestmark = [pytest.mark.techgolden]

DIC = DI.load()
NODES = K.dict_nodes(DIC)
COLS = ["Door No.", "Location", "Level", "Size", "Wall thickness", "Fire rated", "Notes"]
SHEETS = {
    "P001": {"tables": [{"id": "s1", "title": "DOOR SCHEDULE", "columns": COLS, "rows": [
        ["D01", "Entrance", "Ground Floor", "926 x 2070", "300mm", "-", "composite"],
        ["D02", "Study", "Ground Floor", "826 x 2040", "100mm", "FD30", ""],
        ["D03", "WC", "Ground Floor", "726 x 2040", "100mm", "-", ""],
        ["D04", "Lounge", "Ground Floor", "1500 x 2040", "100mm", "FD30", "glazed"],
        ["1D01", "Bedroom 1", "First Floor", "826 x 2040", "100mm", "FD30S", "smoke seals"],
        ["1D02", "Bathroom", "First Floor", "726 x 2040", "100mm", "-", ""],
        ["D05", "Garden", "Ground Floor", "826 x 2040", "-", "-", "back door"]]}]},
    "P002": {"tables": [{"id": "s1", "title": "WINDOW SCHEDULE", "columns": ["Door No.", "Location", "Level"],
                         "rows": [["W01", "Lounge", "Ground Floor"]]}]}}
GROUNDS = {f"SYM-{p}": {"legend": [{"symbol": "DP", "meaning": "Data point"}], "rooms": [], "totals": {"DP": n}}
           for p, n in (("P003", 3), ("P004", 2))}


def _e(i, node, storeys, **kw):
    n = NODES[node]
    return {"id": i, "node": node, "group": n["group"], "element": n["element"], "outcome": "listed", "unit": "nr",
            "buildings": ["B1"], "storeys": storeys, "type": {"status": "confirmed", "codes": []}, "rows": []} | kw


KS = {"job": "T-W1113", "buildings": [{"id": "B1"}], "questions": [], "entries": [
    _e("e1", "int_door.room_fd30", ["gf", "ff"]), _e("e2", "int_door.room_none", ["gf", "ff"]),
    _e("e3", "int_door.room_pair_fd30", ["gf"]), _e("e4", "ext_door.external_nr", ["gf"]),
    _e("e5", "comms.data_outlet_nr", ["gf", "ff"], legend=[{"row": "sch2.r1", "item": 1, "text": "Data point"}])]}


def q(i, e, storey, v, refs, basis=""):
    return {"id": i, "entry": e, "building": "B1", "storey": storey, "expr": str(v), "value": float(v),
            "refs": refs, "basis": basis, "unit": "nr"}


RIGHT = {"questions": [], "quantities": [
    q("e1.q1", "e1", "gf", 1, ["P001:s1/r2"]), q("e1.q2", "e1", "ff", 1, ["P001:s1/r5"]),
    q("e2.q1", "e2", "gf", 1, ["P001:s1/r3"]), q("e2.q2", "e2", "ff", 1, ["P001:s1/r6"]),
    q("e3.q1", "e3", "gf", 1, ["P001:s1/r4"]),
    q("e4.q1", "e4", "gf", 2, ["P001:s1/r1", "P001:s1/r7"]),
    q("e5.q1", "e5", "gf", 3, ["SYM-P003"]), q("e5.q2", "e5", "ff", 2, ["SYM-P004"])]}


def _with(*drop, add=()):
    h = copy.deepcopy(RIGHT)
    h["quantities"] = [x for x in h["quantities"] if x["id"] not in drop] + list(add)
    return h


def doors(h, ks=KS, everyone=None):
    return C.door_rows_differ(ks, h, NODES, SHEETS, everyone)


# ---------------------------------------------------------------- K48a: doors against the schedule
def test_w1113_the_door_rows_read_storey_fire_pair_and_never_a_window():
    """Fails on main: no door_rows."""
    rows = {r["id"]: (r["storey"], r["fire"], r["pair"]) for r in C.door_rows(SHEETS)}
    assert rows["1D01"] == ("ff", "fd30", False)                        # FD30S is FD30 with smoke seals
    assert rows["D04"] == ("gf", "fd30", True)                          # a 1500 leaf is a pair
    assert rows["D02"] == ("gf", "fd30", False) and "W01" not in rows   # the window schedule's 'Door No.'


def test_w1113_control_doors_equal_to_the_schedule_are_quiet():
    assert doors(RIGHT) == []


def test_w1113_an_fd30_row_left_out_is_sent_back_naming_the_row_and_storey():
    f = doors(_with("e1.q2"))
    texts = [x.text for x in f]
    assert any("fire rated FD30 on ff" in t and "1D01 (P001:s1/r5)" in t and "(-1)" in t for t in texts), texts
    assert any("all internal doors on ff" in t for t in texts)
    assert {x.entry for x in f} == {"e1"}


def test_w1113_a_pair_counted_as_a_single_leaf_is_sent_back():
    f = doors(_with("e3.q1", add=[q("e1.q3", "e1", "gf", 1, ["P001:s1/r4"])]))
    assert [x.entry for x in f] == ["e3"] and "door pairs on gf" in f[0].text and "D04 (P001:s1/r4)" in f[0].text


def test_w1113_a_count_on_the_wrong_storey_is_sent_back_though_the_total_agrees():
    f = doors(_with("e2.q2", add=[q("e2.q3", "e2", "gf", 1, ["P001:s1/r6"])]))
    assert any("all internal doors on ff" in x.text and "(-1)" in x.text for x in f)
    assert any("all internal doors on gf" in x.text and "(+1)" in x.text for x in f)


def test_w1113_external_rows_by_wall_or_by_an_external_count_are_not_internal_doors():
    assert all("D01" not in x.text and "D05" not in x.text for x in doors(_with("e2.q1")))
    h = _with("e4.q1", add=[q("e4.q2", "e4", "gf", 1, ["P001:s1/r1"])])     # D05 now cited by no external count
    assert any("D05" in x.text and "all internal doors on gf" in x.text for x in doors(h))


def test_w1113_a_count_on_all_compares_totals_only():
    h = _with("e2.q1", "e2.q2", add=[q("e2.q3", "e2", "all", 2, ["P001:s1"])])
    assert doors(h) == []


def test_w1113_a_class_with_entries_in_another_call_is_left_to_the_whole_house():
    part = {**KS, "entries": [e for e in KS["entries"] if e["id"] in ("e1", "e4")]}
    h = _with("e2.q1", "e2.q2", "e3.q1")
    assert doors(h, part, KS["entries"]) == []                     # e2, e3 elsewhere: all doors, FD30 not here
    alone = [x.text for x in doors(h, part, [e for e in KS["entries"] if e["id"] != "e3"])]
    assert any("fire rated FD30 on gf" in t for t in alone)        # every FD30 entry in this call: checked


def test_w1113_left_after_the_send_back_is_a_code_question_never_a_number():
    h = _with("e1.q2")
    qs = H8.coverage_questions(KS, h, NODES, SHEETS)
    assert {(x["entry"], x["kind"], x["by"]) for x in qs} == {("e1", "count", H8.COVERAGE_BY)}
    assert [x["value"] for x in h["quantities"]] == [x["value"] for x in _with("e1.q2")["quantities"]]   # rule 4


def test_w1113_no_door_schedule_no_check():
    assert C.door_rows_differ(KS, _with("e1.q2"), NODES, {"P002": SHEETS["P002"]}) == []


# ---------------------------------------------------------------- K48b: a legend row is a kind, not a count
LKS = {"schedules": [{"id": "sch1", "kind": "door"}, {"id": "sch2", "kind": "me_legend"}],
       "entries": [_e("d1", "int_door.room_fd30", ["gf"], rows=["sch1.r2"], expect_count=1),
                   _e("l1", "comms.data_outlet_nr", ["gf"], rows=["sch2.r1", "sch2.r2"], expect_count=15)]}


def test_w1113_legend_rows_give_no_expect_count_door_rows_do():
    """Fails on main: no schedule_count; the house asked 'the schedule 15' for 8 data outlets drawn."""
    d1, l1 = LKS["entries"]
    assert schedule_count(l1, LKS) is None and schedule_count(d1, LKS) == 1
    assert schedule_count(l1, {"entries": LKS["entries"]}) == 15        # one call's part: no kinds, kept
    assert H8.entry_view(l1, NODES[l1["node"]], ks=LKS)["expect_count"] is None


def test_w1113_no_count_question_needed_on_legend_rows():
    res = {"d1": {"outcome": "measured"}, "l1": {"outcome": "measured"}}
    by = {"d1": [{"value": 2}], "l1": [{"value": 8}]}
    ents = {e["id"]: e for e in LKS["entries"]}
    assert count_is_the_schedule({"d1", "l1"}, ents, res, by, [], LKS) == [
        "d1: count 2 is not the schedule's 1 and no count question"]


# ---------------------------------------------------------------- K48c: legend kinds sheet by sheet
def test_w1113_control_symbols_counted_sheet_by_sheet_are_quiet():
    assert S.node_symbols_by_sheet(KS, RIGHT, GROUNDS) == []


def test_w1113_a_count_moved_between_storeys_sheets_is_sent_back():
    """Fails on main: no node_symbols_by_sheet; the totals (5 = 5) hid it."""
    h = _with("e5.q1", "e5.q2", add=[q("e5.q3", "e5", "gf", 2, ["SYM-P003"]), q("e5.q4", "e5", "ff", 3, ["SYM-P004"])])
    f = S.node_symbols_by_sheet(KS, h, GROUNDS)
    assert len(f) == 1 and f[0].entry == "e5"
    assert "SYM-P003: house 2, symbols 3" in f[0].text and "SYM-P004: house 3, symbols 2" in f[0].text


def test_w1113_a_storey_sheet_no_count_cites_is_short_by_its_symbols():
    """Fails on main: the older checks read only the cited sheets (3 = 3 on SYM-P003), so SYM-P004 was silent."""
    h = _with("e5.q2")
    assert S.node_symbols_short(KS, h, GROUNDS) == []
    f = S.node_symbols_by_sheet(KS, h, GROUNDS)
    assert len(f) == 1 and "SYM-P004: house 0, symbols 2" in f[0].text


def test_w1113_a_total_off_on_the_cited_sheets_is_said_once_by_the_older_checks():
    h = _with("e5.q1", add=[q("e5.q3", "e5", "gf", 2, ["SYM-P003"])])
    assert S.node_symbols_by_sheet(KS, h, GROUNDS) == []
    assert [x.entry for x in S.node_symbols_short(KS, h, GROUNDS)] == ["e5"]
