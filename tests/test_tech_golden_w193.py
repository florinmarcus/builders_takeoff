"""Technical golden set, W1.93 (ADR 0066; causes.md C, NRM 1 2.7.1): internal walls of every thickness class.

Golden bug (W1.89, F-012 house v15; numbers only): the house took one wall runs class per wall type and dropped the
rest (160 to 250 and over 250 mm: 27 m of internal wall, block 91 vs 270, stud 82 vs 133); a thick internal wall
was counted as external; the code check (cq36) only asked. 7 of 8 work jobs have internal walls of 2+ classes.

Bench house T-W193 (invented, no firm data, no model): a two-storey core and a single-storey wing.
  gf wall runs (WR-P001): 100 stud 20 m (up to 110), 140 block 12 m (110 to 160), 215 block 8 m (160 to 250),
                          the 300 spine wall between core and wing 6 m (over 250): 46 m; height 2.5 m
  ff wall runs (WR-P002): 100 stud 14 m, 140 block 6 m: 20 m; height 2.4 m
Room perimeters agree with the runs: (perimeters - inside girth) / 2 = the run on each storey.
The entries answers are written here by hand and replayed by a fake model.
"""
import copy
import json

import pytest

from extract import house8 as H8
from extract import house_calls as HC
from extract import keyset as K
from extract import tasks as T
from extract.measurement import validate_house
from extract.measurement import walls as W

pytestmark = [pytest.mark.techgolden]

DIC = json.loads(K.DICTIONARY.read_text(encoding="utf-8"))
NODES = K.dict_nodes(DIC)

KS = {"job": "T-W193", "buildings": [{"id": "B1"}], "questions": [], "entries": [
    {"id": "e1", "node": "int_wall.stud_partition", "group": "2.7.1", "outcome": "listed", "unit": "m2",
     "buildings": ["B1"], "storeys": ["gf", "ff"], "type": {"value": "100 stud"}},
    {"id": "e2", "node": "int_wall.block", "group": "2.7.1", "outcome": "listed", "unit": "m2",
     "buildings": ["B1"], "storeys": ["gf", "ff"], "type": {"value": "140 block"}},
    {"id": "e3", "node": "int_wall.block", "group": "2.7.1", "outcome": "listed", "unit": "m2",
     "buildings": ["B1"], "storeys": ["gf"], "type": {"value": "215 block"}},
    {"id": "e4", "node": "int_wall.cavity_block", "group": "2.7.1", "outcome": "listed", "unit": "m2",
     "buildings": ["B1"], "storeys": ["gf"], "type": {"value": "300 spine wall"}},
    {"id": "e5", "node": "ext_wall.cavity_masonry", "group": "2.5.1", "outcome": "listed", "unit": "m2",
     "buildings": ["B1"], "storeys": ["gf", "ff"]}]}

FRAME = [
    {"id": "FR1", "kind": "outline_gross", "building": "B1", "part": None, "storey": "gf", "expr": "120", "refs": ["P001:d1"]},
    {"id": "FR2", "kind": "girth", "building": "B1", "part": None, "storey": "gf", "expr": "44", "refs": ["P001:d1"]},
    {"id": "FR3", "kind": "outline_inside", "building": "B1", "part": None, "storey": "gf", "expr": "106.8", "refs": ["P001:d1"]},
    {"id": "FR4", "kind": "height", "building": "B1", "part": None, "storey": "gf", "expr": "2.5", "refs": ["P003:d1"]},
    {"id": "FR5", "kind": "outline_gross", "building": "B1", "part": None, "storey": "ff", "expr": "64", "refs": ["P002:d1"]},
    {"id": "FR6", "kind": "girth", "building": "B1", "part": None, "storey": "ff", "expr": "32", "refs": ["P002:d1"]},
    {"id": "FR7", "kind": "outline_inside", "building": "B1", "part": None, "storey": "ff", "expr": "54.4", "refs": ["P002:d1"]},
    {"id": "FR8", "kind": "height", "building": "B1", "part": None, "storey": "ff", "expr": "2.4", "refs": ["P003:d1"]}]
H8.compute_frame(FRAME)

# t = (gross - inside) / girth = 0.3; inside girth = girth - 8t: gf 41.6, ff 29.6; perimeters = 2 x run + inside girth
WR = {"WR-P001": {"basis": "vector", "storey": "gf", "internal_wall_run_m": 46.0, "room_perimeter_m": 133.6,
                  "internal_runs_m_by_class": {"up to 110": 20.0, "110 to 160": 12.0, "160 to 250": 8.0,
                                               "over 250": 6.0}},
      "WR-P002": {"basis": "vector", "storey": "ff", "internal_wall_run_m": 20.0, "room_perimeter_m": 69.6,
                  "internal_runs_m_by_class": {"up to 110": 14.0, "110 to 160": 6.0}}}
GROUNDS = WR | H8.frame_grounds(FRAME)


def q(storey, expr, basis, refs):
    return {"building": "B1", "storey": storey, "expr": expr, "refs": refs, "basis": basis}


STUD = {"entry": "e1", "outcome": "measured", "quantities": [
    q("gf", "20*{FR4}", "scaled (WR): internal runs up to 110 (100 stud) times the storey height", ["WR-P001"]),
    q("ff", "14*{FR8}", "scaled (WR): internal runs up to 110 times the storey height", ["WR-P002"])]}
B140 = {"entry": "e2", "outcome": "measured", "quantities": [
    q("gf", "12*{FR4}", "scaled (WR): internal runs 110 to 160 (140 block) times the storey height", ["WR-P001"]),
    q("ff", "6*{FR8}", "scaled (WR): runs 110 to 160 times the storey height", ["WR-P002"])]}
B215 = {"entry": "e3", "outcome": "measured", "quantities": [
    q("gf", "8*{FR4}", "scaled (WR): internal runs 160 to 250 (215 block) times the storey height", ["WR-P001"])]}
SPINE = {"entry": "e4", "outcome": "measured", "quantities": [
    q("gf", "6*{FR4}", "scaled (WR): internal runs over 250 (the 300 spine wall) times the storey height", ["WR-P001"])]}
EXT = {"entry": "e5", "outcome": "measured", "quantities": [
    q("gf", "{FR2}*{FR4}", "girth times height, gross", ["FR2", "FR4"]),
    q("ff", "{FR6}*{FR8}", "girth times height, gross", ["FR6", "FR8"])]}


def asked(e):
    return {"entry": e, "outcome": "question", "question": f"{e}: which runs are this wall type?"}


ALL = {"results": [STUD, B140, B215, SPINE, EXT]}                   # every class measured: the control
ONE = {"results": [STUD, asked("e2"), asked("e3"), asked("e4"), EXT]}  # only the stud class
ONE_PER_TYPE = {"results": [STUD, B140, asked("e3"), asked("e4"), EXT]}  # F-012's shape: one class per type
SPINE_OUT = copy.deepcopy(ONE_PER_TYPE)                            # and the spine wall as external wall
SPINE_OUT["results"][4]["quantities"][0] = q(
    "gf", "({FR2}+6)*{FR4}", "girth plus the 300 spine wall (cavity masonry, 6 m in the wall runs) times height",
    ["FR2", "FR4", "WR-P001"])


class Replay:
    """The answers in turn as the entries call's model; records every turn's message."""

    def __init__(self, *answers):
        self.texts, self.turns, self.store = [json.dumps(a) for a in answers], [], None

    def ask(self, prompt):
        self.turns.append(prompt)
        return T.Reply(self.texts.pop(0), 0.0, 0.0, "s1", prompt)

    def fix(self, reply, message):
        self.turns.append(message)
        return T.Reply(self.texts.pop(0), 0.0, 0.0, "s1", reply.prompt)


def job():
    entries = {e["id"]: e for e in KS["entries"]}
    views = {i: H8.entry_view(e, NODES[e["node"]]) for i, e in entries.items()}
    return HC.HouseJob(KS, NODES, DIC["enums"], entries, views, "HEAD", "FRAME", "ENTRIES", {}, GROUNDS, "", [])


def run(*answers):
    m, hj = Replay(*answers), job()
    ans = HC.measure_entries(m, hj, "int", list(hj.views.values()), FRAME, H8.frame_values(FRAME))
    return m, ans


def house_of(ans, wr=WR):
    entries = {e["id"]: e for e in KS["entries"]}
    res, qs, tg, cl, qq = H8.take_entries(ans, "int", NODES, entries, H8.frame_values(FRAME))
    return {"frame": FRAME, "wall_runs": wr, "results": res, "quantities": qs, "tags": tg, "changelog": cl,
            "questions": qq}


def problems(ans, wr=WR):
    return [p for p in validate_house(KS, house_of(ans, wr), NODES, DIC["enums"]) if p.startswith("W1.93")]


# ---------------------------------------------------------------- 1. every class covered, per storey
def test_w193_one_class_measured_is_a_problem_naming_each_class_left_out():
    """Fails on main: the old rule raised a question only, the house was valid."""
    p = problems(ONE)
    gf = next(x for x in p if "internal walls on gf" in x)
    assert "20.0 m" in gf and "46.0 m" in gf and "WR-P001" in gf
    assert "110 to 160 mm 12.0 m" in gf and "160 to 250 mm 8.0 m" in gf and "over 250 mm 6.0 m" in gf
    assert "up to 110" not in gf.split("not measured:")[1].split("(storey")[0]
    ff = next(x for x in p if "internal walls on ff" in x)
    assert "110 to 160 mm 6.0 m" in ff


def test_w193_one_class_per_wall_type_drops_the_thick_classes_and_is_found():
    """F-012's shape: stud on up to 110, block on 110 to 160, the 215 and spine runs dropped: gf short, ff whole."""
    p = problems(ONE_PER_TYPE)
    assert len(p) == 1 and "internal walls on gf" in p[0]
    assert "160 to 250 mm 8.0 m" in p[0] and "over 250 mm 6.0 m" in p[0] and "110 to 160 mm" not in p[0]


def test_w193_the_int_call_is_sent_back_once_naming_the_runs_and_its_fix_stands():
    m, ans = run(ONE, ALL)
    assert len(m.turns) == 2
    assert "160 to 250 mm 8.0 m" in m.turns[1] and "over 250 mm 6.0 m" in m.turns[1] and "(storey gf)" in m.turns[1]
    assert problems(ans) == []


def test_w193_still_short_after_the_send_back_is_a_house_problem():
    """Sent back once, never twice; the answer stands (no number added by code, rule 4) and the house is refused."""
    m, ans = run(ONE_PER_TYPE, ONE_PER_TYPE, ONE_PER_TYPE)
    assert len(m.turns) == 2                                       # ask + one send-back
    h = house_of(ans)
    assert [x["value"] for x in h["quantities"] if x["entry"] == "e1"] == [50.0, pytest.approx(33.6)]
    assert any("internal walls on gf" in x for x in problems(ans))


def test_w193_control_every_class_measured_is_quiet_with_no_send_back():
    m, ans = run(ALL)
    assert len(m.turns) == 1
    assert problems(ans) == []
    assert W.wall_problems(KS, house_of(ALL), NODES) == []


def test_w193_doors_left_out_of_the_area_stay_within_the_tolerance():
    """Area net of door openings: each class 15% under its run x height is still covered (80%)."""
    net = copy.deepcopy(ALL)
    for r in net["results"][:4]:
        for x in r["quantities"]:
            x["expr"] = f"0.85*{x['expr']}"
    assert problems(net) == []


# ---------------------------------------------------------------- 3. an internal run is never external
def test_w193_the_spine_wall_on_an_external_wall_entry_is_sent_back_and_a_problem():
    m, ans = run(SPINE_OUT, ALL)
    assert "e5 (ext_wall.cavity_masonry) on gf cites WR-P001" in m.turns[1]
    p = problems(SPINE_OUT)
    assert any("never an external wall" in x and "e5" in x for x in p)
    assert problems(ans) == []


# ---------------------------------------------------------------- 2. wall runs against the room perimeters
def test_w193_wall_runs_that_missed_walls_are_a_question_naming_the_storey_never_a_refusal():
    """The gf runs read 30 m (the 215 and spine walls missed); the rooms give 46 m: a code question naming gf. The
    model cannot mend the wall runs, so the house is not refused for it (manager, 15 Dec: F-012 must rerun)."""
    short = copy.deepcopy(WR)
    short["WR-P001"]["internal_wall_run_m"] = 30.0
    short["WR-P001"]["internal_runs_m_by_class"] = {"up to 110": 20.0, "110 to 160": 10.0}
    assert problems(ALL, short) == []
    h = house_of(ALL, short)
    H8.settle(KS, NODES, h)
    qs = [x["text"] for x in h["questions"] if x["kind"] == "wall_runs" and x["by"] == "code"]
    assert len(qs) == 1 and "wall runs on gf (WR-P001) find 30.0 m" in qs[0] and "give 46.0 m" in qs[0]


def test_w193_control_wall_runs_that_agree_with_the_rooms_are_quiet():
    assert W.cross_findings(FRAME, WR) == []
    within = copy.deepcopy(WR)
    within["WR-P001"]["internal_wall_run_m"] = 36.0                 # 78% of 46: within the 25% gap
    assert W.cross_findings(FRAME, within) == []
