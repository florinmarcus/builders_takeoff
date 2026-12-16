"""Technical golden set, W1.121 (ADR 0066; causes.md K53): roof layers against the frame's roof parts.

Golden bug (W1.117 houses, F-012, numbers only): the frame gave each roof part its plan area and pitch and code its
slope, yet the rigid insulation came to 148.5 m2 on parts whose slope is 171.5 (r1) and 57.4 on parts of 36.9 (r2),
and the VCL lay on the flat parts only while the insulation lay on the pitched ones too (answer 262 for both). No
check held a roof layer to the parts it cites.

Bench house T-W1121 (invented, no firm data, no model): one building, two roof parts.
  FR1 pitched 60 deg, plan 50 m2: slope 100 m2 (cos 60 = 0.5)
  FR2 flat, plan 20 m2
Checks: A each roof layer entry citing parts within 0.9 to 1.1 x their areas (slope for pitched, plan for flat);
B a VCL, where measured, on every part the roof insulation cites. Lead and gutters are not field layers: no check.
The entries answers are written here by hand and replayed by a fake model.
"""
import copy
import json

import pytest

from extract import house8 as H8
from extract import house_calls as HC
from extract import keyset as K
from extract import tasks as T

pytestmark = [pytest.mark.techgolden]

DIC = json.loads(K.DICTIONARY.read_text(encoding="utf-8"))
NODES = K.dict_nodes(DIC)


def ent(i, node):
    return {"id": i, "node": node, "group": NODES[node]["element"], "outcome": "listed", "unit": NODES[node]["unit"],
            "buildings": ["B1"], "storeys": ["roof"]}


KS = {"job": "T-W1121", "buildings": [{"id": "B1"}], "questions": [], "entries": [
    ent("e1", "roof_struct.rigid_insulation_m2"), ent("e2", "roof_cover.vcl"), ent("e3", "roof_cover.batten_m2"),
    ent("e4", "roof_cover.single_ply"), ent("e5", "roof_cover.lead"), ent("e6", "rwg.plastic_gutter_m")]}

FRAME = [
    {"id": "FR1", "kind": "roof_part", "building": "B1", "part": "main", "storey": "roof", "roof": "pitched",
     "pitch_deg": 60, "expr": "10*5", "refs": ["P004:d1", "P004:d2"]},
    {"id": "FR2", "kind": "roof_part", "building": "B1", "part": "rear", "storey": "roof", "roof": "flat",
     "expr": "4*5", "refs": ["P004:d3", "P004:d2"]}]
H8.compute_frame(FRAME)
GROUNDS = H8.frame_grounds(FRAME)


def m(entry, expr, refs, basis="from the roof parts"):
    return {"entry": entry, "outcome": "measured", "quantities": [
        {"building": "B1", "storey": "roof", "room": None, "expr": expr, "refs": refs, "basis": basis}]}


LEAD = m("e5", "3", ["FR1"], "dormer cheeks")                     # not a field layer: never checked
GUTTER = m("e6", "12", ["FR1"], "eaves of the main roof")          # no eaves length in the frame
# the right run: each layer over every part it lies on, slope for the pitched part, plan for the flat
GOOD = {"results": [m("e1", "100", ["FR1"]), m("e2", "100+20", ["FR1", "FR2"]), m("e3", "100", ["FR1"]),
                    m("e4", "{FR2}-1.2", ["FR2"]), LEAD, GUTTER]}
# the wrong run (F-012's shape): insulation on part of the slope, VCL on the flat part only, battens on plan
BAD = {"results": [m("e1", "70", ["FR1"]), m("e2", "{FR2}", ["FR2"]), m("e3", "{FR1}", ["FR1"]),
                   m("e4", "{FR2}-1.2", ["FR2"]), LEAD, GUTTER]}


class Replay:
    """The answers in turn as the entries call's model; records every turn's message."""

    def __init__(self, *answers):
        self.texts, self.turns = [json.dumps(a) for a in answers], []

    def ask(self, prompt):
        self.turns.append(prompt)
        return T.Reply(self.texts.pop(0), 0.0, 0.0, "s1", prompt)

    def fix(self, reply, message):
        self.turns.append(message)
        return T.Reply(self.texts.pop(0), 0.0, 0.0, "s1", reply.prompt)


def job(ks=KS):
    entries = {e["id"]: e for e in ks["entries"]}
    views = {i: H8.entry_view(e, NODES[e["node"]]) for i, e in entries.items()}
    return HC.HouseJob(ks, NODES, DIC["enums"], entries, views, "HEAD", "FRAME", "ENTRIES", {}, GROUNDS, "", [])


def run(*answers, ks=KS):
    mdl, hj = Replay(*answers), job(ks)
    ans = HC.measure_entries(mdl, hj, "env", list(hj.views.values()), FRAME, H8.frame_values(FRAME))
    return mdl, ans


def house_of(ans, ks=KS):
    entries = {e["id"]: e for e in ks["entries"]}
    res, qs, tg, cl, qq = H8.take_entries(ans, "env", NODES, entries, H8.frame_values(FRAME))
    return {"frame": FRAME, "results": res, "quantities": qs, "tags": tg, "changelog": cl, "questions": qq}


def code_questions(ans, ks=KS):
    h = house_of(ans, ks)
    H8.settle(ks, NODES, h)
    return [x for x in h["questions"] if x.get("by") == "code" and x["kind"] == "roof_layer"]


def total(ans, entry):
    return sum(x["value"] for x in house_of(ans)["quantities"] if x["entry"] == entry)


def test_w1121_bench_numbers():
    assert FRAME[0]["slope"] == pytest.approx(100.0) and FRAME[1]["slope"] == pytest.approx(20.0)
    assert total(GOOD, "e1") == 100 and total(GOOD, "e2") == 120 and total(GOOD, "e4") == pytest.approx(18.8)
    assert total(BAD, "e1") == 70 and total(BAD, "e2") == 20 and total(BAD, "e3") == 50


# ---------------------------------------------------------------- A. a layer against the parts it cites
def test_w1121_a_layers_short_of_their_parts_are_sent_back_and_the_fix_stands():
    """Fails on main: no check held a roof layer to its parts; the call was never sent back."""
    mdl, ans = run(BAD, GOOD)
    assert len(mdl.turns) == 2
    back = mdl.turns[1]
    assert "e1 (roof_struct.rigid_insulation_m2) comes to 70.0 m2; the roof parts it cites give 100.0 m2" in back
    assert "FR1 pitched 60 deg, plan 50.0 m2, slope 100.0 m2" in back and "expected 90.0 to 110.0 m2" in back
    assert "e3 (roof_cover.batten_m2) comes to 50.0 m2" in back                     # plan, not slope
    assert "e4 (" not in back and "e5 (" not in back and "e6 (" not in back        # right, lead, gutter: quiet
    assert ans == GOOD


def test_w1121_a_still_short_after_the_send_back_is_a_code_question_never_a_number():
    mdl, ans = run(BAD, BAD, BAD)
    assert len(mdl.turns) == 2                                      # ask + one send-back, never twice
    assert total(ans, "e1") == 70                                   # the answer stands: code adds no number (rule 4)
    qs = {x["entry"]: x["text"] for x in code_questions(ans)}
    assert "comes to 70.0 m2" in qs["e1"] and "comes to 50.0 m2" in qs["e3"]


def test_w1121_a_layer_over_its_parts_is_sent_back_too():
    """F-012 r2's shape: insulation 57.4 on parts of 36.9: over the band is off too."""
    over = copy.deepcopy(GOOD)
    over["results"][0] = m("e1", "160", ["FR1", "FR2"])             # parts give 120: 160 over 132
    mdl, _ = run(over, GOOD)
    assert "e1 (roof_struct.rigid_insulation_m2) comes to 160.0 m2" in mdl.turns[1]
    assert "expected 108.0 to 132.0 m2" in mdl.turns[1]


def test_w1121_the_right_run_is_quiet():
    mdl, ans = run(GOOD)
    assert len(mdl.turns) == 1 and ans == GOOD
    assert code_questions(GOOD) == []


def test_w1121_a_layer_split_over_two_quantities_is_summed():
    split = copy.deepcopy(GOOD)
    split["results"][2]["quantities"] = [dict(split["results"][2]["quantities"][0], expr="55"),
                                         dict(split["results"][2]["quantities"][0], expr="45")]
    assert code_questions(split) == []


def test_w1121_a_layer_citing_no_roof_part_is_not_checked():
    nopart = copy.deepcopy(BAD)
    for r in nopart["results"]:
        for x in r["quantities"]:
            x["refs"] = ["P004:d1"]          # a sheet figure, no roof part (a {FRn} token is a citation)
            x["expr"] = {"{FR1}": "50", "{FR2}": "20", "{FR2}-1.2": "18.8"}.get(x["expr"], x["expr"])
    assert code_questions(nopart) == []


# ---------------------------------------------------------------- B. a VCL on every insulated part
def test_w1121_b_vcl_missing_from_an_insulated_part_is_sent_back():
    """Fails on main. F-012 r1: VCL on the flat parts only, rigid insulation on the pitched ones."""
    mdl, _ = run(BAD, GOOD)
    back = mdl.turns[1]
    assert "e2 (roof_cover.vcl) cites roof parts FR2 but not FR1, where e1 lays roof insulation" in back


def test_w1121_b_no_vcl_entry_no_question():
    """A roof the key set lists no VCL for: B is silent (the inventory's business, not the house's)."""
    ks = copy.deepcopy(KS)
    ks["entries"] = [e for e in ks["entries"] if e["id"] != "e2"]
    ans = copy.deepcopy(GOOD)
    ans["results"] = [r for r in ans["results"] if r["entry"] != "e2"]
    assert code_questions(ans, ks) == []


def test_w1121_roof_module_thresholds():
    from extract.measurement import roof as R
    assert R.ROOF_LAYER_BAND == (0.9, 1.1)
    assert R.is_roof_layer("roof_cover.vcl", NODES["roof_cover.vcl"])
    assert R.is_roof_layer("roof_struct.rigid_insulation_m2", NODES["roof_struct.rigid_insulation_m2"])
    assert not R.is_roof_layer("roof_cover.lead", NODES["roof_cover.lead"])
    assert not R.is_roof_layer("roof_struct.trussed_m2", NODES["roof_struct.trussed_m2"])
    assert not R.is_roof_layer("roof_cover.mineral_wool_insulation", NODES["roof_cover.mineral_wool_insulation"])
