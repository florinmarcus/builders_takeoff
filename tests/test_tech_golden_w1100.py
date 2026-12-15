"""Technical golden set, T-W1100 (W1.100, K35, ADR 0066): a legend kind folded into another node's entry. Invented
box, answers written by hand in the house v15 form, replayed by a fake model: no model, no firm data. Golden bug
(W1.94b splice, 15 Dec; numbers only): an inventory entry on the twin socket node held 3 legend items, one of them
"double switched socket outlets with integral USB charger socket"; the legend rule cut the item at "with" and lost
"USB". A USB socket entry was listed too. W1.92 then made the house count every item of the entry: the twin socket
entry went from 1 to 47 (expected 10), the USB symbols counted twice.

Box: one storey. e1 twin socket holds "Double switched socket outlet at low level", "Double switched socket outlet
above worktop", "Double switched socket outlets with integral USB charger socket"; e2 USB socket, listed, no legend.
Symbols sheet SYM-P001: low level 1, above worktop 11, USB 35.
Expected: the legend rule puts the USB item on the USB socket node; the house check never asks for it in e1, and an
e1 count naming it is sent back, then refused. Control: e1 counts 12, e2 counts 35: quiet.
"""
import json

import pytest

from extract import house8 as H8
from extract import house_calls as HC
from extract import keyset as K
from extract import keyset_rules as R
from extract import tasks as T
from extract.measurement import validate_house
from extract.measurement.services import held_elsewhere, symbol_counts
from extract.measurement.validate import SheetFacts

pytestmark = [pytest.mark.techgolden, pytest.mark.tech_l3]

LOW, TOP, USB = ("Double switched socket outlet at low level", "Double switched socket outlet above worktop",
                 "Double switched socket outlets with integral USB charger socket")
ITEMS = [{"row": "r1", "item": 1, "symbol": "", "text": LOW}, {"row": "r2", "item": 1, "symbol": "", "text": TOP},
         {"row": "r3", "item": 1, "symbol": "USB", "text": USB}]
KS = {"job": "T-W1100", "buildings": [{"id": "B1"}], "entries": [
    {"id": "e1", "node": "power.twin_socket_nr", "group": "5.8", "element": "5.8.2", "outcome": "listed",
     "unit": "nr", "buildings": ["B1"], "storeys": ["gf"], "legend": ITEMS},
    {"id": "e2", "node": "power.usb_socket_nr", "group": "5.8", "element": "5.8.2", "outcome": "listed",
     "unit": "nr", "buildings": ["B1"], "storeys": ["gf"]}]}
GROUNDS = {"SYM-P001": {"legend": [{"symbol": "double socket low level", "meaning": LOW},
                                   {"symbol": "double socket above worktop", "meaning": TOP},
                                   {"symbol": "double socket with USB", "meaning": USB}],
                        "rooms": [{"room": "KITCHEN", "counts": {"double socket above worktop": 11,
                                                                 "double socket with USB": 2}},
                                  {"room": "LANDING", "counts": {"double socket low level": 1,
                                                                 "double socket with USB": 33}}],
                        "totals": {"double socket low level": 1, "double socket above worktop": 11,
                                   "double socket with USB": 35}, "unsure": []}}


def qty(expr, basis):
    return {"building": "B1", "storey": "gf", "expr": expr, "refs": ["SYM-P001"], "basis": basis}


def answer(e1, e2=None):
    res = [{"entry": "e1", "outcome": "measured", "quantities": [e1]}]
    if e2:
        res.append({"entry": "e2", "outcome": "measured", "quantities": [e2]})
    return {"results": res, "assumptions": [], "questions": []}


USB_E2 = qty("35", "double socket with USB 35")
FOLDED = answer(qty("11+1+35", "double socket above worktop 11 + double socket low level 1 + double socket with "
                               "USB 35"), USB_E2)
SPLIT = answer(qty("11+1", "double socket above worktop 11 + double socket low level 1"), USB_E2)


@pytest.fixture(scope="module")
def dic():
    return json.loads(K.DICTIONARY.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def d(dic):
    return {"nodes": K.dict_nodes(dic), "enums": dic["enums"]}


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


def test_w1100_the_legend_rule_puts_the_usb_item_on_the_usb_node_not_the_twin_socket(dic):
    assert R.pick_legend(USB, dic)[0] == "power.usb_socket_nr"
    assert R.pick_legend(LOW, dic)[0] == "power.twin_socket_nr"
    assert R.pick_legend(TOP, dic)[0] == "power.twin_socket_nr"
    assert R.pick_legend("Illuminated mirror with shaver socket", dic)[0] == "san_anc.mirror_nr"   # head stays


def test_w1100_the_usb_item_is_held_by_the_usb_entry():
    e1 = KS["entries"][0]
    assert held_elsewhere(ITEMS[2], e1, KS["entries"])["id"] == "e2"
    assert held_elsewhere(ITEMS[0], e1, KS["entries"]) is None
    assert held_elsewhere(ITEMS[1], e1, KS["entries"]) is None
    assert held_elsewhere(ITEMS[2], e1, KS["entries"][:1]) is None        # no USB entry listed: e1's own


def test_w1100_usb_folded_into_the_twin_socket_count_is_a_house_problem(d):
    probs = legend_problems(house_of(d["nodes"], FOLDED), d)
    assert len(probs) == 1 and "e1" in probs[0] and "another node counted here" in probs[0]
    assert "is e2 (power.usb_socket_nr)" in probs[0]


def test_w1100_the_twin_socket_entry_over_its_own_kinds_is_a_doubt(d):
    f = symbol_counts(KS, house_of(d["nodes"], FOLDED), GROUNDS)
    assert any("counts 47" in x.text and "finds 12" in x.text for x in f)


def test_w1100_the_svc_call_is_sent_back_and_the_split_stands(d):
    m = Replay(FOLDED, SPLIT)
    ans = HC.measure_entries(m, job(d), "svc", list(job(d).views.values()), [], {})
    assert len(m.turns) == 2
    assert "is e2 (power.usb_socket_nr)" in m.turns[1] and "never one kind folded" in m.turns[1]
    house = house_of(d["nodes"], ans)
    assert legend_problems(house, d) == []
    assert sorted(q["value"] for q in house["quantities"]) == [12, 35]


def test_w1100_control_the_split_never_asks_for_usb_in_the_twin_socket_entry(d):
    house = house_of(d["nodes"], SPLIT)
    assert legend_problems(house, d) == []
    assert symbol_counts(KS, house, GROUNDS) == []
