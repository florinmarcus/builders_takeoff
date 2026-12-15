"""Technical golden set, T-L3S2 (W1.60, ADR 0066, ADR 0077): two more services losses of the svc call, run through
its fix turns. Invented boxes, answers written by hand in the house v15 form, replayed by a fake model: no model, no
firm data. Golden bugs (deep dive of saved runs, 15 Dec; numbers and NRM codes only):

- C1 part c (5.8): two legend kinds mapped to one nr node (11 + 1 symbols); the house counted 1, no check caught it.
  Box A: one storey, 10 x 8 m; "Double switched socket outlet above worktop" 6 symbols, "... at low level" 4, both
  on the twin socket node; the house answers 4.
- C3 (5.1): wet rooms differ between fitting nodes; the GF WC got a pan and a shower and no basin (basins from an FF
  tag tally). Box B: two storeys; GF hall, WC (1.6 x 1.7 m), kitchen; FF 2 bedrooms, 2 en-suites; the FF plan
  prints "WC x2, Sink x2", the GF WC a "wetroom shower" note, no sink tag on the GF.

Expected: a soft doubt sent back as a fix turn, then a count question by code; never a count set by the check.
"""
import json

import pytest

from extract import house8 as H8
from extract import house_calls as HC
from extract import keyset as K
from extract import tasks as T
from extract.measurement import validate_house
from extract.measurement.services import services_findings

pytestmark = [pytest.mark.techgolden, pytest.mark.tech_l3]


def entry(i, node, group, storeys, legend=None):
    e = {"id": i, "node": node, "group": group, "outcome": "listed", "unit": "nr", "buildings": ["B1"],
         "storeys": storeys}
    return e | ({"legend": legend} if legend else {})


def qty(storey, expr, refs, basis, room=None):
    return {"building": "B1", "storey": storey, "expr": expr, "refs": refs, "basis": basis} | (
        {"room": room} if room else {})


def answer(*results):
    return {"results": [{"entry": i, "outcome": "measured", "quantities": list(qs)} for i, qs in results],
            "assumptions": [], "questions": []}


# Box A: sockets (C1 part c)
KS_A = {"job": "T-L3S2-A", "buildings": [{"id": "B1"}], "entries": [entry("e1", "power.twin_socket_nr", "5.8.2", ["gf"], [
    {"row": "r1", "item": 1, "symbol": "", "text": "Double switched socket outlet above worktop"},
    {"row": "r1", "item": 2, "symbol": "", "text": "Double switched socket outlet at low level"}])]}
GROUNDS_A = {"SYM-P001": {"legend": [{"symbol": "worktop double", "meaning": "Double switched socket outlet above worktop"},
                                     {"symbol": "low double", "meaning": "Double switched socket outlet at low level"}],
                          "rooms": [{"room": "KITCHEN", "counts": {"worktop double": 6}},
                                    {"room": "LIVING", "counts": {"low double": 4}}],
                          "totals": {"worktop double": 6, "low double": 4}, "unsure": []}}
SHORT_A = answer(("e1", [qty("gf", "4", ["SYM-P001"], "double socket symbols, low level")]))
FIXED_A = answer(("e1", [qty("gf", "6+4", ["SYM-P001"], "worktop doubles 6 + low level doubles 4")]))

# Box B: sanitary (C3)
KS_B = {"job": "T-L3S2-B", "buildings": [{"id": "B1"}], "entries": [
    entry("w", "sanitary.wc_nr", "5.1.1", ["gf", "ff"]), entry("b", "sanitary.basin_nr", "5.1.1", ["ff"]),
    entry("s", "sanitary.level_shower_nr", "5.1.1", ["gf"]), entry("k", "sanitary.sink_nr", "5.1.1", ["gf"])]}
GROUNDS_B = {"RS-P001": {"basis": "scaled", "rooms": [
    {"id": "RS-P001/r1", "name": "HALL", "area_m2": 6.0, "perimeter_m": 10.0},
    {"id": "RS-P001/r2", "name": "WC", "area_m2": 2.72, "perimeter_m": 6.6},
    {"id": "RS-P001/r3", "name": "KITCHEN", "area_m2": 16.0, "perimeter_m": 16.0}], "sum": {"not_sized": []}},
    "RS-P002": {"basis": "scaled", "rooms": [
        {"id": "RS-P002/r1", "name": "BEDROOM 1", "area_m2": 14.0, "perimeter_m": 15.0},
        {"id": "RS-P002/r2", "name": "BEDROOM 2", "area_m2": 12.0, "perimeter_m": 14.0},
        {"id": "RS-P002/r3", "name": "EN-SUITE 1", "area_m2": 4.0, "perimeter_m": 8.0},
        {"id": "RS-P002/r4", "name": "EN-SUITE 2", "area_m2": 4.0, "perimeter_m": 8.0}], "sum": {"not_sized": []}}}
MISSED_B = answer(
    ("w", [qty("gf", "1", ["RS-P001"], "WC pan in the WC", "WC"),
           qty("ff", "1", ["RS-P002"], "WC x2 tag", "EN-SUITE 1"), qty("ff", "1", ["RS-P002"], "WC x2 tag", "EN-SUITE 2")]),
    ("b", [qty("ff", "1", ["RS-P002"], "Sink x2 tag", "EN-SUITE 1"), qty("ff", "1", ["RS-P002"], "Sink x2 tag", "EN-SUITE 2")]),
    ("s", [qty("gf", "1", ["RS-P001"], "wetroom shower note", "WC")]),
    ("k", [qty("gf", "1", ["RS-P001"], "sink drawn in the kitchen", "KITCHEN")]))


@pytest.fixture(scope="module")
def dic():
    d = json.loads(K.DICTIONARY.read_text(encoding="utf-8"))
    return {"nodes": K.dict_nodes(d), "enums": d["enums"]}


def house_of(ks, nodes, ans):
    entries = {e["id"]: e for e in ks["entries"]}
    res, qs, tg, cl, qq = H8.take_entries(ans, "svc", nodes, entries, {})
    return {"results": res, "quantities": qs, "tags": tg, "changelog": cl, "questions": qq}


class Replay:
    def __init__(self, *answers):
        self.texts, self.turns = [json.dumps(a) for a in answers], []

    def ask(self, prompt):
        self.turns.append(prompt)
        return T.Reply(self.texts.pop(0), 0.0, 0.0, "s1", prompt)

    def fix(self, reply, message):
        self.turns.append(message)
        return T.Reply(self.texts.pop(0), 0.0, 0.0, "s1", reply.prompt)


def job(ks, grounds, d):
    entries = {e["id"]: e for e in ks["entries"]}
    views = {i: H8.entry_view(e, d["nodes"][e["node"]]) for i, e in entries.items()}
    return HC.HouseJob(ks, d["nodes"], d["enums"], entries, views, "HEAD", "FRAME", "ENTRIES", {}, grounds, "", [])


def test_l3s2_a_two_legend_kinds_one_node_short_is_found_with_both_numbers(dic):
    house = house_of(KS_A, dic["nodes"], SHORT_A)
    assert validate_house(KS_A, house, dic["nodes"], dic["enums"]) == []          # the old rules pass it silently
    f = services_findings(KS_A, house, dic["nodes"], GROUNDS_A)
    assert [x.entry for x in f] == ["e1"] and "symbols 10, house 4" in f[0].text


def test_l3s2_a_the_fix_turn_carries_the_doubt_and_its_fix_stands(dic):
    hj = job(KS_A, GROUNDS_A, dic)
    m = Replay(SHORT_A, FIXED_A)
    ans = HC.measure_entries(m, hj, "svc", list(hj.views.values()), [], {})
    assert len(m.turns) == 2 and "symbols 10, house 4" in m.turns[1]
    assert services_findings(KS_A, house_of(KS_A, dic["nodes"], ans), dic["nodes"], GROUNDS_A) == []


@pytest.mark.parametrize("box", ["A", "B"])
def test_l3s2_still_wrong_after_the_fixes_is_a_question_never_a_count(dic, box):
    ks, grounds, wrong = (KS_A, GROUNDS_A, SHORT_A) if box == "A" else (KS_B, GROUNDS_B, MISSED_B)
    hj = job(ks, grounds, dic)
    m = Replay(wrong, wrong, wrong)
    ans = HC.measure_entries(m, hj, "svc", list(hj.views.values()), [], {})
    assert len(m.turns) == 3
    house = house_of(ks, dic["nodes"], ans)
    before = [q["value"] for q in house["quantities"]]
    qs = H8.services_questions(ks, house, dic["nodes"], grounds)
    assert len(qs) == 1 and qs[0]["kind"] == "count" and qs[0]["by"] == H8.SERVICES_BY
    house["questions"] += qs
    assert [q["value"] for q in house["quantities"]] == before
    assert validate_house(ks, house, dic["nodes"], dic["enums"]) == []
    if box == "B":
        assert qs[0]["entry"] == "b" and "'wc'" in qs[0]["text"] and "no basin" in qs[0]["text"]
        assert sum(q["value"] for q in house["quantities"] if q["entry"] == "b") == 2      # 2, never 3 invented


def test_l3s2_b_the_gf_wc_with_a_pan_and_a_shower_and_no_basin_is_the_one_finding(dic):
    house = house_of(KS_B, dic["nodes"], MISSED_B)
    assert validate_house(KS_B, house, dic["nodes"], dic["enums"]) == []
    f = services_findings(KS_B, house, dic["nodes"], GROUNDS_B)
    assert [x.entry for x in f] == ["b"] and "WC pan and shower" in f[0].text and "gf" in f[0].text
