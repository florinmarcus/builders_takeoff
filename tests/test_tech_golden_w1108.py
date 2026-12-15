"""Technical golden set, W1.108 (ADR 0066; causes.md K45): one item one entry, and every tag, row and printed
build-up a quantity depends on is cited (W1.106 checks C, D1, D2, E).

Golden bugs (W1.103 F-012, house v15, r1 against r2 on the same inventory; numbers only):
  C   the fascia listed on two nodes (roof_cover 2.3.2, roof_struct 2.3.1): r1 one, r2 both (66.2 twice)
  D1  downpipes from the first floor plan's 5 RWP tags (25.1 m), the elevations show 11 (r2 43.5, firm 45)
  D2  lintels over the 140 mm block doors only (9), the 2 doors in 100 mm block walls left out (r2 13, firm 14)
  E   floor disposal at an assumed 0.30 m depth (76 m3) where the sheets print the build-up (r1 172, firm 150)

Bench house T-W1108 (invented, no firm data, no model). Sheets:
  P001 plans: ground and first floor plan pictures, 3 RWP tags on each (the same 3 pipes)
  P002 elevations: front 3 RWP, rear 2 RWP (the wing's 2 pipes show only here): 5 pipes
  P003 schedules and specs: door schedule s1 (D01 300 mm external, D02 140 mm, D03 100 mm, D04 125 mm stud,
       D05 no wall given); specs p1 140 block walls, p2 100 block inner leaf, p3 100 timber studs,
       p4 the ground floor build-up (65 screed, 100 PIR, 150 beam), p5 floor infill blocks 440 x 215 x 100
"""
import copy
import json

import pytest

from extract import dictionary as DI
from extract import house8 as H8
from extract import house_calls as HC
from extract import keyset as K
from extract import tasks as T
from extract.measurement import coverage as C
from tests.test_keyset import _good, job  # noqa: F401  (the fixture)

pytestmark = [pytest.mark.techgolden]

DIC = DI.load()
NODES = K.dict_nodes(DIC)

SHEETS = {
    "P001": {"views": [{"id": "v1", "what": "ground floor plan"}, {"id": "v2", "what": "first floor plan"}],
             "tags": [{"tag": "RWP", "view": v} for v in ("v1", "v2") for _ in range(3)],
             "dimensions": [{"id": "d1", "mm": 5}]},
    "P002": {"views": [{"id": "v1", "what": "front elevation"}, {"id": "v2", "what": "rear elevation"}],
             "tags": [{"tag": "RWP", "view": "v1"}] * 3 + [{"tag": "RWP", "view": "v2"}] * 2,
             "dimensions": [{"id": "d1", "mm": 5}]},
    "P003": {"tables": [{"id": "s1", "title": "DOOR SCHEDULE", "columns": ["Door No.", "Location", "Lintel",
                                                                          "Wall thickness"],
                         "rows": [["D01", "Entrance", "to engineer", "300mm"], ["D02", "Study", "to engineer", "140mm"],
                                  ["D03", "Store", "to engineer", "100mm"], ["D04", "WC", "to engineer", "125mm"],
                                  ["D05", "Cupboard", "to engineer", "-"]]}],
             "specs": [{"id": "p1", "element": "internal block walls", "material": "block", "sizes_mm": [140],
                        "text": "140mm block work walls"},
                       {"id": "p2", "element": "external wall inner leaf blockwork", "material": "concrete block",
                        "sizes_mm": [100], "text": "Inner leaf 100mm concrete block"},
                       {"id": "p3", "element": "internal stud walls", "material": "timber", "sizes_mm": [100],
                        "text": "100mm timber studs, 12.5 board both sides"},
                       {"id": "p4", "element": "ground floor screed", "material": "screed", "sizes_mm": [65, 100, 150],
                        "text": "Build up: 65mm screed on 100mm PIR insulation on 150mm beam and block"},
                       {"id": "p5", "element": "ground floor infill blocks", "material": "concrete block",
                        "sizes_mm": [440, 215, 100], "text": "Infill blocks 440 x 215 x 100"}]}}


def _e(i, node, storeys, unit):
    n = NODES[node]
    return {"id": i, "node": node, "group": n["group"], "element": n["element"], "outcome": "listed", "unit": unit,
            "buildings": ["B1"], "storeys": storeys, "type": {"status": "confirmed", "codes": []}, "rows": []}


KS = {"job": "T-W1108", "buildings": [{"id": "B1"}], "questions": [], "entries": [
    _e("e1", "rwg.plastic_downpipe_m", ["all"], "m"),
    _e("e2", "ext_wall.lintel_nr", ["gf"], "nr"),
    _e("e3", "int_wall.lintel_nr", ["gf"], "nr"),
    _e("e4", "low_floor.disposal", ["gf"], "m3"),
    _e("e5", "ext_wall.block", ["gf", "ff"], "m2")]}


def q(i, e, storey, expr, refs, basis, unit):
    return {"id": i, "entry": e, "building": "B1", "storey": storey, "expr": expr, "value": eval(expr),
            "refs": refs, "basis": basis, "unit": unit}


WRONG = {"assumptions": [{"id": "a1", "what": "dig depth", "value": 0.3, "guess": True}], "questions": [
    {"entry": "e3", "kind": "type", "text": "D03 in a 100mm wall: add a lintel if 100 block"}], "quantities": [
    q("e1.q1", "e1", "all", "3*5", ["P001:tag/RWP", "P001:d1"], "3 RWPs on the plans, eaves to ground", "m"),
    q("e2.q1", "e2", "gf", "1", ["P003:s1"], "one lintel over D01 in the external wall", "nr"),
    q("e3.q1", "e3", "gf", "1", ["P003:s1/r2"], "D02 in the 140 block wall", "nr"),
    q("e4.q1", "e4", "all", "100*0.3", ["FR3", "a1"], "inside area x 0.30 depth, assumed (a1)", "m3")]}
RIGHT = {"assumptions": [{"id": "a1", "what": "void below the beams", "value": 0.15, "guess": True}], "questions": [],
         "quantities": [
    q("e1.q1", "e1", "all", "5*5", ["P002:tag/RWP", "P002:d1"], "5 RWPs on the elevations, eaves to ground", "m"),
    q("e2.q1", "e2", "gf", "1", ["P003:s1"], "one lintel over D01 in the external wall", "nr"),
    q("e3.q1", "e3", "gf", "2", ["P003:s1/r2", "P003:s1/r3"], "D02 (140 block), D03 (100 block)", "nr"),
    q("e4.q1", "e4", "all", "100*(0.065+0.1+0.15+0.15)", ["FR3", "P003:p4", "a1"],
      "inside area x the printed build-up (65 screed + 100 PIR + 150 beam) + 150 void (a1)", "m3")]}


def findings(h):
    return C.coverage_findings(KS, h, NODES, SHEETS)


# ---------------------------------------------------------------- C: one item, one entry (inventory)
def test_w1108_the_fascia_is_a_twin_in_the_dictionary():
    """Fails on main: dictionary 2.6 held the fascia on two nodes with no twin mark."""
    assert NODES["roof_struct.fascia_soffit_m"].get("twin_of") == "roof_cover.fascia_soffit_m"
    assert DI.check_marks(DIC) == []
    assert ("roof_cover.fascia_soffit_m", "roof_struct.fascia_soffit_m") in K.twin_pairs(DIC)


def _fascia():
    return {"entries": [_e("f1", "roof_cover.fascia_soffit_m", ["roof"], "m"),
                        _e("f2", "roof_struct.fascia_soffit_m", ["roof"], "m")], "questions": []}


def test_w1108_one_fascia_on_two_nodes_becomes_one_entry_before_the_house():
    ks = _fascia()
    assert [(c["keep"], c["drop"]) for c in K.conflicts(ks, DIC)] == [("f1", "f2")]
    K.resolve_conflicts(ks, DIC)
    f2 = ks["entries"][1]
    assert f2["outcome"] == "question" and f2["counted_in"] == "f1"
    assert ks["questions"][0]["text"].startswith("counted in f1 (roof_cover.fascia_soffit_m)? Both name fascia soffit")
    assert K.twins(ks, DIC) == []                                     # once only


def test_w1108_every_dictionary_twin_pair_is_read_not_only_the_coded_one():
    pairs = K.twin_pairs(DIC)
    assert ("mains_dist.consumer_unit_nr", "power.consumer_unit_nr") in pairs              # W1.63 kept
    assert ("lift.platform_nr", "lift.platform_item") in pairs                            # W1.99 marks
    assert len(pairs) == len(set(pairs))


def test_w1108_check_refuses_an_inventory_with_both_fascias_listed(job):  # noqa: F811
    _, inp = job
    ks = _good()
    ks["entries"] += _fascia()["entries"]
    probs = K.check_keyset(ks, copy.deepcopy(DIC), inp["rows"], inp["texts"])
    assert any(p.startswith("f2: one fascia soffit on two nodes, listed in f1 too") for p in probs), probs


def test_w1108_control_two_buildings_keep_two_fascias():
    ks = _fascia()
    ks["entries"][1]["buildings"] = ["B2"]
    assert K.twins(ks, DIC) == []


# ---------------------------------------------------------------- D1: RWP tags
def test_w1108_downpipes_from_one_plan_are_sent_back_naming_the_fuller_sheet():
    """Fails on main (no such check): the plans show 3 pipes, the elevations 5."""
    f = [x for x in findings(WRONG) if x.entry == "e1"]
    assert len(f) == 1 and "P002 shows 5" in f[0].text and "P001 (3)" in f[0].text


def test_w1108_plan_pictures_of_one_sheet_count_once_elevations_add():
    assert C.rwp_tags(SHEETS) == {"P001": 3, "P002": 5}


def test_w1108_control_downpipes_from_the_fullest_sheet_are_quiet():
    assert not [x for x in findings(RIGHT) if x.entry == "e1"]


# ---------------------------------------------------------------- D2: lintels over masonry rows
def test_w1108_a_door_in_a_100_block_wall_with_no_lintel_is_sent_back_a_question_does_not_settle_it():
    """Fails on main. The house's own question ('add if 100 block') does not settle a row the sheets put in a
    printed masonry size (F-012 r1); the stud wall row (125) and the row with no wall are never asked for."""
    f = [x for x in findings(WRONG) if x.entry == "e3"]
    assert len(f) == 1 and "D03 (P003:s1/r3, wall 100 mm)" in f[0].text
    assert "D04" not in f[0].text and "D05" not in f[0].text and "D02" not in f[0].text


def test_w1108_masonry_rows_read_the_printed_sizes_never_a_floor_block():
    rows = {r["id"]: r["external"] for r in C.schedule_rows(SHEETS, ext_masonry=True)}
    assert rows == {"D01": True, "D02": False, "D03": False}
    assert C.masonry_sizes(SHEETS) == {140.0, 100.0}


def test_w1108_an_external_row_named_in_the_basis_of_a_whole_table_cite_is_covered():
    assert not [x for x in findings(WRONG) if x.entry == "e2"]
    assert C.ids_named("W-01 to W-03 and 1D-05, D 01") >= {"W01", "W02", "W03", "1D05", "D01"}


def test_w1108_control_every_masonry_row_cited_is_quiet():
    assert not [x for x in findings(RIGHT) if x.entry in ("e2", "e3")]


# ---------------------------------------------------------------- E: depth from the printed build-up
def test_w1108_an_assumed_dig_depth_where_the_build_up_is_printed_is_sent_back_quoting_it():
    f = [x for x in findings(WRONG) if x.entry == "e4"]
    assert len(f) == 1 and "P003:p4" in f[0].text and "65mm screed" in f[0].text and "(a1)" in f[0].text
    assert "P003:p5" not in f[0].text or "Infill" in f[0].text                 # quoted, never a size taken


def test_w1108_control_a_depth_summing_the_printed_layers_is_quiet():
    assert not [x for x in findings(RIGHT) if x.entry == "e4"]


def test_w1108_no_printed_build_up_no_finding():
    sheets = copy.deepcopy(SHEETS)
    sheets["P003"]["specs"] = [s for s in sheets["P003"]["specs"] if s["id"] != "p4"]
    sheets["P003"]["specs"] = [s for s in sheets["P003"]["specs"] if s["id"] != "p5"]
    assert not [x for x in C.coverage_findings(KS, WRONG, NODES, sheets) if x.entry == "e4"]


# ---------------------------------------------------------------- send back first, then a code question
def test_w1108_left_after_the_send_back_is_a_code_question_never_a_number():
    h = copy.deepcopy(WRONG)
    qs = H8.coverage_questions(KS, h, NODES, SHEETS)
    assert sorted((x["entry"], x["kind"]) for x in qs) == [("e1", "count"), ("e3", "count"), ("e4", "depth")]
    assert all(x["by"] == H8.COVERAGE_BY for x in qs)
    assert [x["value"] for x in h["quantities"]] == [x["value"] for x in WRONG["quantities"]]   # rule 4
    assert H8.coverage_questions(KS, copy.deepcopy(RIGHT), NODES, SHEETS) == []


class Replay:
    def __init__(self, *answers):
        self.texts, self.turns, self.store = [json.dumps(a) for a in answers], [], None

    def ask(self, prompt):
        self.turns.append(prompt)
        return T.Reply(self.texts.pop(0), 0.0, 0.0, "s1", prompt)

    def fix(self, reply, message):
        self.turns.append(message)
        return T.Reply(self.texts.pop(0), 0.0, 0.0, "s1", reply.prompt)


def _answer(h, ids):
    by = {}
    for x in h["quantities"]:
        if x["entry"] in ids:
            by.setdefault(x["entry"], []).append({k: x[k] for k in ("building", "storey", "expr", "refs", "basis")})
    return {"results": [{"entry": i, "outcome": "measured", "quantities": by[i]} for i in ids],
            "assumptions": h["assumptions"]}


def _run(*answers):
    ks = {**KS, "entries": [e for e in KS["entries"] if e["id"] in ("e1", "e2", "e5")]}
    entries = {e["id"]: e for e in ks["entries"]}
    views = {i: H8.entry_view(e, NODES[e["node"]]) for i, e in entries.items()}
    hj = HC.HouseJob(ks, NODES, DIC["enums"], entries, views, "HEAD", "FRAME", "ENTRIES", SHEETS, {}, "", [])
    m = Replay(*answers)
    HC.measure_entries(m, hj, "env", [views["e1"], views["e2"]], [], {})
    return m


def test_w1108_the_env_call_is_sent_back_once_naming_the_tags():
    wrong, right = _answer(WRONG, ["e1", "e2"]), _answer(RIGHT, ["e1", "e2"])
    m = _run(wrong, right)
    assert len(m.turns) == 2 and "P002 shows 5" in m.turns[1]
    m = _run(wrong, wrong, wrong)
    assert len(m.turns) == 2                                           # once, never twice
    m = _run(right)
    assert len(m.turns) == 1                                           # control: quiet
