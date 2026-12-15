"""Technical golden set, T-W192 (W1.92, ADR 0066, ADR 0077): an entry holding several legend items, the house
counting one and dropping the rest. Invented box, answers written by hand in the house v15 form, replayed by a fake
model: no model, no firm data. Golden bug (deep dive, house-short cause F, 15 Dec; numbers only): an inventory entry
held 3 socket legend items; the house counted 1 (twin sockets 1 vs 10, "above worktop" dropped). The checks of the
time compared counts with the sheet's legend kinds only ("no more than", and per node when a kind matched): the
items' words differ from the sheet's legend, no kind matched, nothing fired.

Box: one storey, 10 x 8 m. Entry e1 on the twin socket node holds "Twin socket", "Twin socket above worktop",
"USB socket". The symbols sheet SYM-P001 prints its legend in other words (13A switched double ...): 4, 11, 3.
Expected: the svc call is sent back naming the 2 items not counted; still missing after the fixes, the house is
refused (a problem naming them), never silent and never a count set by code. Control: all 3 counted, quiet.
"""
import json

import pytest

from extract import house8 as H8
from extract import house_calls as HC
from extract import keyset as K
from extract import tasks as T
from extract.measurement import validate_house
from extract.measurement.validate import SheetFacts

pytestmark = [pytest.mark.techgolden, pytest.mark.tech_l3]

ITEMS = [{"row": "r1", "item": 1, "symbol": "", "text": "Twin socket"},
         {"row": "r1", "item": 2, "symbol": "", "text": "Twin socket above worktop"},
         {"row": "r1", "item": 3, "symbol": "", "text": "USB socket"}]
KS = {"job": "T-W192", "buildings": [{"id": "B1"}], "entries": [
    {"id": "e1", "node": "power.twin_socket_nr", "group": "5.8.2", "outcome": "listed", "unit": "nr",
     "buildings": ["B1"], "storeys": ["gf"], "legend": ITEMS}]}
GROUNDS = {"SYM-P001": {"legend": [{"symbol": "D", "meaning": "13A switched double socket outlet, 450 AFFL"},
                                   {"symbol": "DW", "meaning": "13A switched double socket outlet, 1100 AFFL"},
                                   {"symbol": "DU", "meaning": "13A double socket outlet with USB charger"}],
                        "rooms": [{"room": "KITCHEN", "counts": {"DW": 11, "D": 1}},
                                  {"room": "LIVING", "counts": {"D": 3, "DU": 3}}],
                        "totals": {"D": 4, "DW": 11, "DU": 3}, "unsure": []}}


def qty(expr, basis, refs=("SYM-P001",)):
    return {"building": "B1", "storey": "gf", "expr": expr, "refs": list(refs), "basis": basis}


def answer(*qs, questions=()):
    return {"results": [{"entry": "e1", "outcome": "measured", "quantities": list(qs)}], "assumptions": [],
            "questions": [{"q": t} for t in questions]}


SHORT = answer(qty("1", "twin socket, low level, kitchen"))
FULL = answer(qty("4+11+3", "twin sockets at low level 4 + twin sockets above worktop 11 + USB sockets 3"))
ASKED = answer(qty("4+11", "twin sockets 4, twin socket above worktop 11"),
               questions=["USB socket: legend item printed, no symbol found on the plans; confirm the count"])


@pytest.fixture(scope="module")
def dic():
    d = json.loads(K.DICTIONARY.read_text(encoding="utf-8"))
    return {"nodes": K.dict_nodes(d), "enums": d["enums"]}


def house_of(nodes, ans):
    res, qs, tg, cl, qq = H8.take_entries(ans, "svc", nodes, {e["id"]: e for e in KS["entries"]}, {})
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


def job(d):
    entries = {e["id"]: e for e in KS["entries"]}
    views = {i: H8.entry_view(e, d["nodes"][e["node"]]) for i, e in entries.items()}
    return HC.HouseJob(KS, d["nodes"], d["enums"], entries, views, "HEAD", "FRAME", "ENTRIES", {}, GROUNDS, "", [])


def legend_problems(house, d):
    return [p for p in validate_house(KS, house, d["nodes"], d["enums"], SheetFacts({}, GROUNDS))
            if "legend item" in p]


def test_w192_one_of_three_legend_items_counted_is_a_house_problem_naming_the_two_dropped(dic):
    probs = legend_problems(house_of(dic["nodes"], SHORT), dic)
    assert len(probs) == 1 and "e1" in probs[0]
    assert "'Twin socket above worktop'" in probs[0] and "'USB socket'" in probs[0]
    assert "not counted: ['Twin socket above worktop', 'USB socket']" in probs[0]


def test_w192_the_svc_call_is_sent_back_naming_the_dropped_items_and_its_fix_stands(dic):
    m = Replay(SHORT, FULL)
    ans = HC.measure_entries(m, job(dic), "svc", list(job(dic).views.values()), [], {})
    assert len(m.turns) == 2
    assert "Twin socket above worktop" in m.turns[1] and "USB socket" in m.turns[1]
    assert "naming each item in the basis" in m.turns[1]
    assert legend_problems(house_of(dic["nodes"], ans), dic) == []


def test_w192_still_dropped_after_the_fixes_is_refused_never_a_count_by_code(dic):
    m = Replay(SHORT, SHORT, SHORT)
    ans = HC.measure_entries(m, job(dic), "svc", list(job(dic).views.values()), [], {})
    assert len(m.turns) == 3                                    # sent back, never silent, never a failed call
    house = house_of(dic["nodes"], ans)
    assert [q["value"] for q in house["quantities"]] == [1]     # the check never adds a count
    assert len(legend_problems(house, dic)) == 1


def test_w192_control_every_item_counted_or_asked_is_quiet(dic):
    assert legend_problems(house_of(dic["nodes"], FULL), dic) == []
    assert legend_problems(house_of(dic["nodes"], ASKED), dic) == []
