"""Technical golden set, W1.134 (ADR 0066; causes.md K61): valleys and abutments a roof plan specifies are measured
or asked (coverage G); the door-set check D3 sums a class across every entry.

Golden bug (W1.133, runs-w1124 F-012; numbers only): flashing 46.6 m in both runs against the answer's 98: aprons,
lanterns and dormer steps measured; the valleys the roof plan P349 specifies (p9 valley linings, p19 dry fix or
code 5 leaded valley) measured by neither run (r2: "main roof valleys asked"; r1's eaves basis says the dormers meet
the slope "at valleys", which measures none). D3 was quiet on R91 R92 (door pairs 1 against 3) because the schedule
holds one internal pair (D 05; the other pairs sit in 353 mm external walls): the check was right, the line is an
answer-sheet doubt; the control below pins that D3 adds a class over split entries.

Bench (invented, no firm data, no model): P001 a roof plan with specs p1 valley linings (lead code 4) and p2 soakers
and abutments (lead code 3); entries roof_cover.flashing_m and roof_cover.eaves_m.
"""
import copy

import pytest

from extract import dictionary as DI
from extract import house8 as H8
from extract import keyset as K
from extract.measurement import coverage as C

pytestmark = [pytest.mark.techgolden]

NODES = K.dict_nodes(DI.load())
SHEETS = {"P001": {"title": "ROOF PLAN", "views": [{"id": "v1", "what": "roof plan 1:100"}],
                   "specs": [{"id": "p1", "element": "valley linings", "text": "Valley linings - lead code 4"},
                             {"id": "p2", "element": "soakers and abutments", "text": "Soakers and abutments - code 3"},
                             {"id": "p3", "element": "tiling battens", "text": "38 x 25 battens"}]}}


def ent(i, node):
    n = NODES[node]
    return {"id": i, "node": node, "group": n["group"], "element": n["element"], "outcome": "listed", "unit": n["unit"],
            "buildings": ["B1"], "storeys": ["roof"], "type": {"status": "confirmed"}, "rows": []}


KS = {"job": "T-W1134", "buildings": [{"id": "B1"}], "questions": [],
      "entries": [ent("e1", "roof_cover.flashing_m"), ent("e2", "roof_cover.eaves_m")]}


def q(i, e, v, basis, refs=()):
    return {"id": i, "entry": e, "storey": "roof", "value": v, "unit": "m", "refs": list(refs), "basis": basis}


WRONG = {"quantities": [q("q1", "e1", 18.4, "lead apron where the flat roof abuts the rear wall; main roof valleys asked"),
                        q("q2", "e2", 66.2, "eaves all round; the dormers meet the main slope at valleys")]}
RIGHT = {"quantities": [q("q1", "e1", 18.4, "lead apron where the flat roof abuts the rear wall"),
                        q("q3", "e1", 8.4, "valley runs either side of the dormer, 2 x 4.2", ["P001:p1"]),
                        q("q2", "e2", 66.2, "eaves all round")]}


def g(house, sheets=SHEETS, ks=KS):
    return C.roof_work_unmeasured(ks, house, NODES, sheets)


def test_w1134_valleys_a_roof_plan_specifies_and_nobody_measures_are_sent_back():
    """Fails on main: no such check (F-012 both runs)."""
    f = g(WRONG)
    assert len(f) == 1 and f[0].entry == "e1"
    assert "specifies valleys (P001:p1 'Valley linings - lead code 4')" in f[0].text and "e.g. P001:p1" in f[0].text


def test_w1134_an_eaves_basis_naming_valleys_measures_none_and_asked_does_not_count():
    assert [x.text for x in g(WRONG) if "valleys" in x.text]
    say = copy.deepcopy(WRONG)
    say["quantities"][0]["basis"] = "lead apron at the rear wall; valley linings 2 x 4.2 either side of the dormer"
    assert g(say) == []                                              # named on the flashing entry, not asked


def test_w1134_abutments_named_by_an_apron_or_soakers_are_covered():
    assert not [x for x in g(WRONG) if "abutments" in x.text]       # "apron ... abuts" on the flashing entry


def test_w1134_controls_quiet():
    assert g(RIGHT) == []
    assert g(WRONG, sheets={"P001": {**SHEETS["P001"], "title": "FIRST FLOOR PLAN",
                                     "views": [{"id": "v1", "what": "first floor plan"}]}}) == []   # not a roof plan
    assert g(WRONG, ks={**KS, "entries": []}) == []                                        # no roof edge entry


def test_w1134_left_after_the_send_back_is_a_code_question_never_a_number():
    h = copy.deepcopy(WRONG)
    qs = H8.coverage_questions(KS, h, NODES, SHEETS)
    assert [(x["entry"], x["kind"]) for x in qs] == [("e1", "roof_edge")]
    assert h["quantities"] == WRONG["quantities"]


# ---------------------------------------------------------------- D3 control: a class over split entries
def test_w1134_control_d3_adds_a_door_class_over_split_entries():
    """Passes on main too: D3 sums every entry of a class (F-012's pairs: the schedule holds one internal pair)."""
    sheets = {"P002": {"tables": [{"id": "s1", "title": "DOOR SCHEDULE",
                                   "columns": ["Door", "Level", "Size", "Wall thickness", "Fire rating"],
                                   "rows": [["D01", "GF", "1500", "140mm", "FD30"], ["D02", "GF", "1600", "140mm", "FD30"],
                                            ["D03", "GF", "838", "140mm", "FD30"]]}]}}
    ks = {"job": "T", "buildings": [{"id": "B1"}], "questions": [], "entries": [
        {**ent("d1", "int_door.room_pair_fd30"), "storeys": ["gf"]},
        {**ent("d2", "int_door.room_pair_fd30"), "storeys": ["gf"]},
        {**ent("d3", "int_door.room_fd30"), "storeys": ["gf"]}]}
    split = {"quantities": [{"id": "a", "entry": "d1", "storey": "gf", "value": 1, "refs": ["P002:s1/r1"], "basis": ""},
                            {"id": "b", "entry": "d2", "storey": "gf", "value": 1, "refs": ["P002:s1/r2"], "basis": ""},
                            {"id": "c", "entry": "d3", "storey": "gf", "value": 1, "refs": ["P002:s1/r3"], "basis": ""}]}
    assert C.door_rows_differ(ks, split, NODES, sheets) == []
    one = {"quantities": split["quantities"][:1] + split["quantities"][2:]}
    f = C.door_rows_differ(ks, one, NODES, sheets)
    assert any("door pairs on gf" in x.text and "D02" in x.text for x in f)
