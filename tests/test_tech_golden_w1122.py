"""Technical golden set, W1.122 (ADR 0066; causes.md K54): the roof frame against a wall-line roof plan.

Golden bug (W1.117 houses, F-012, numbers only): the roof plan's roof lines did not close, so code measured the
external wall line drawn on it (RP-P349: 184.7 m2, 66.2 m) and called it the eaves outline, "add no overhang". Both
runs forced the main roof's parts to 184.7 m2 plan, and carved a flat crown out of it on a guessed figure (51.4 and
28.7 m2) where the roof plan draws ridges and slopes only: pitched slope 171.5 / 200.7 m2 against the answer's 262.
The gutter took the wall plate (57.6 m) against the wall line's 66.2 m (answer 75).

Bench house T-W1122 (invented, no firm data, no model): one building, one roof plan RP-P004 measured on the wall line
(100 m2, 40 m), roof pitched 60 deg all round (slope = 2 x plan), a 0.3 m overhang the eaves detail prints (a1).
  right frame: FR1 pitched, plan 100 + 40 x 0.3 + 4 x 0.3 x 0.3 = 112.36 (RP-P004, a1)
  wrong frame: FR1 pitched 100 - 20, FR2 flat crown 20 on a guessed 4 x 5 (a2, guess), together 100 = the wall line
Checks: C the parts over a wall-line plan exceed its area; D no flat part on a guess; E gutter (with verges) at least
0.95 x the wall line's length. The frame and entries answers are written here by hand and replayed by a fake model.
"""
import copy
import json

import pytest

from extract import house8 as H8
from extract import house_calls as HC
from extract import keyset as K
from extract import roofplan as RPL
from extract import tasks as T

pytestmark = [pytest.mark.techgolden]

DIC = json.loads(K.DICTIONARY.read_text(encoding="utf-8"))
NODES = K.dict_nodes(DIC)

NOTE = getattr(RPL, "WALL_LINE_NOTE", "eaves outline (the external wall line on the roof plan): add no overhang to it")
RP = {"RP-P004": {"basis": "vector", "sheet_title": "Roof plan", "roof_plan_m2": 100.0, "edge_m": 40.0,
                  "outline": "wall_line", "note": NOTE}}
OLD_RP = {"RP-P004": {"basis": "vector", "sheet_title": "Roof plan", "roof_plan_m2": 100.0, "edge_m": 40.0,
                      "note": "eaves outline (the external wall line on the roof plan): add no overhang to it"}}

OVERHANG = {"id": "a1", "what": "eaves overhang", "value": 0.3, "why": "printed on the eaves detail"}
CROWN = {"id": "a2", "what": "crown edge set back 2 m from the eaves", "value": 2.0, "why": "fits the section",
         "guess": True}


def part(i, roof, expr, refs, pitch=None):
    f = {"id": i, "kind": "roof_part", "building": "B1", "part": "main", "storey": "roof", "roof": roof, "expr": expr,
         "refs": refs}
    return f | ({"pitch_deg": pitch} if pitch else {})


GOOD_FRAME = {"frame": [part("FR1", "pitched", "100+40*0.3+4*0.3*0.3", ["RP-P004", "a1"], 60)],
              "assumptions": [OVERHANG], "questions": []}
BAD_FRAME = {"frame": [part("FR1", "pitched", "100-20", ["RP-P004", "FR2"], 60),
                       part("FR2", "flat", "4*5", ["RP-P004", "a2"])],
             "assumptions": [CROWN], "questions": []}


class Replay:
    """The answers in turn as one call's model; records every turn's message."""

    def __init__(self, *answers):
        self.texts, self.turns = [json.dumps(a) for a in answers], []

    def ask(self, prompt):
        self.turns.append(prompt)
        return T.Reply(self.texts.pop(0), 0.0, 0.0, "s1", prompt)

    def fix(self, reply, message):
        self.turns.append(message)
        return T.Reply(self.texts.pop(0), 0.0, 0.0, "s1", reply.prompt)


def ent(i, node):
    return {"id": i, "node": node, "group": NODES[node]["element"], "outcome": "listed", "unit": NODES[node]["unit"],
            "buildings": ["B1"], "storeys": ["roof"]}


KS = {"job": "T-W1122", "buildings": [{"id": "B1"}], "questions": [], "entries": [
    ent("e1", "rwg.plastic_gutter_m"), ent("e2", "roof_cover.fascia_soffit_m")]}


def job(rp=RP, ks=KS):
    entries = {e["id"]: e for e in ks["entries"]}
    views = {i: H8.entry_view(e, NODES[e["node"]]) for i, e in entries.items()}
    grounds = dict(rp) | {"FR2": {"expr": "4*5"}}            # the joined frame's ids are grounds in the house
    return HC.HouseJob(ks, NODES, DIC["enums"], entries, views, "HEAD", "FRAME", "ENTRIES", {}, grounds, "", [])


def run_frame(*answers, rp=RP):
    m = Replay(*answers)
    return m, HC.frame(m, job(rp), "roof", "ROOF PART")


def exprs(ans):
    return [f["expr"] for f in ans["frame"]]


def frame_of(ans):
    fr = copy.deepcopy(ans["frame"])
    H8.compute_frame(fr)
    return fr


def runs(gutter, fascia):
    return {"results": [
        {"entry": "e1", "outcome": "measured", "quantities": [
            {"building": "B1", "storey": "roof", "room": None, "expr": gutter, "refs": ["RP-P004"],
             "basis": "eaves all round"}]},
        {"entry": "e2", "outcome": "measured", "quantities": [
            {"building": "B1", "storey": "roof", "room": None, "expr": fascia, "refs": ["RP-P004"],
             "basis": "eaves all round"}]}]}


GOOD_RUNS = runs("40+8*0.3", "40+8*0.3")        # at the overhang: 42.4 m
BAD_RUNS = runs("34", "40+8*0.3")               # the wall plate of part of the walls (F-012's shape)


def house_of(frame_ans, runs_ans, rp=RP, ks=KS):
    fr = frame_of(frame_ans)
    entries = {e["id"]: e for e in ks["entries"]}
    res, qs, tg, cl, qq = H8.take_entries(runs_ans, "env", NODES, entries, H8.frame_values(fr))
    return {"frame": fr, "roof_plans": rp, "assumptions": [dict(a, id=f"frame_{a['id']}") for a in
                                                           frame_ans["assumptions"]],
            "results": res, "quantities": qs, "tags": tg, "changelog": cl, "questions": qq}


def code_questions(frame_ans, runs_ans, rp=RP, kinds=("roof_frame", "roof_edge", "roof")):
    h = house_of(frame_ans, runs_ans, rp)
    for f in h["frame"]:                          # the house names frame assumptions frame_<id>
        f["refs"] = [f"frame_{r}" if r in ("a1", "a2") else r for r in f["refs"]]
    H8.settle(KS, NODES, h)
    return [x for x in h["questions"] if x.get("by") == "code" and x["kind"] in kinds]


def test_w1122_bench_numbers():
    good, bad = frame_of(GOOD_FRAME), frame_of(BAD_FRAME)
    assert good[0]["value"] == pytest.approx(112.36) and good[0]["slope"] == pytest.approx(224.72)
    assert bad[0]["value"] + bad[1]["value"] == pytest.approx(100.0)        # forced to the wall line
    assert bad[0]["slope"] == pytest.approx(160.0)                          # the slope short by the crown and overhang


def test_w1122_the_wall_line_note_no_longer_says_add_no_overhang():
    """Fails on main: the wall-line fallback was called the eaves outline, 'add no overhang to it'."""
    assert "add no overhang" not in NOTE and "overhang lies outside" in NOTE


# ---------------------------------------------------------------- C and D: the roof frame call
def test_w1122_c_d_parts_forced_to_the_wall_line_and_a_guessed_crown_are_sent_back():
    """Fails on main: the roof frame call had no doubts; the parts adding up to the wall line passed."""
    m, ans = run_frame(BAD_FRAME, GOOD_FRAME)
    assert len(m.turns) == 2
    back = m.turns[1]
    assert "roof parts FR1, FR2 over RP-P004 add up to 100.0 m2 plan" in back
    assert "40.0 m (edge_m) x the overhang" in back
    assert "FR2 is a flat part of 20.0 m2 carved out of the roof over RP-P004 on a guessed figure (a2)" in back
    assert exprs(ans) == exprs(GOOD_FRAME)


def test_w1122_the_right_frame_is_quiet():
    """Fails on main: the old roof plan check (parts within 0.85 to 1.05 x RP) asked the right frame (112.36 m2,
    the overhang added) "a part left out or taken as a share?", pushing it back to the wall line."""
    m, ans = run_frame(GOOD_FRAME)
    assert len(m.turns) == 1 and exprs(ans) == exprs(GOOD_FRAME)
    assert code_questions(GOOD_FRAME, GOOD_RUNS) == []


def test_w1122_still_wrong_after_the_send_back_is_a_code_question_never_a_number():
    m, ans = run_frame(BAD_FRAME, BAD_FRAME, BAD_FRAME)
    assert len(m.turns) == 2                                         # once, never twice
    assert exprs(ans) == exprs(BAD_FRAME)                            # code changes no figure (rule 4)
    qs = [x["text"] for x in code_questions(BAD_FRAME, GOOD_RUNS, kinds=("roof_frame",))]
    assert any("add up to 100.0 m2 plan" in t for t in qs)
    assert any("FR2 is a flat part" in t and "frame_a2" in t for t in qs)


def test_w1122_a_saved_house_with_the_old_note_is_checked_too():
    assert code_questions(BAD_FRAME, GOOD_RUNS, rp=OLD_RP, kinds=("roof_frame",))


def test_w1122_a_roof_edge_plan_is_not_checked_here():
    """A roof plan measured on its own roof lines (overhangs in): C, D and E stay quiet; the old check holds it."""
    edge = {"RP-P004": dict(RP["RP-P004"], outline="roof_edge", note="outer edge of the roof lines")}
    assert code_questions(BAD_FRAME, BAD_RUNS, rp=edge, kinds=("roof_frame", "roof_edge")) == []


def test_w1122_a_crown_on_printed_figures_is_not_asked():
    printed = copy.deepcopy(BAD_FRAME)
    printed["assumptions"] = [dict(CROWN, guess=False)]
    qs = [x["text"] for x in code_questions(printed, GOOD_RUNS, kinds=("roof_frame",))]
    assert not any("flat part" in t for t in qs) and any("add up to 100.0" in t for t in qs)


def test_w1122_parts_that_subtract_the_roof_plan_are_not_over_it():
    """F-012's rear flat roofs: ground outline less the roof plan, a part beside it, never over it."""
    beside = copy.deepcopy(GOOD_FRAME)
    beside["frame"].append(part("FR2", "flat", "150-100", ["RP-P004", "a1"]))
    assert code_questions(beside, GOOD_RUNS, kinds=("roof_frame",)) == []


# ---------------------------------------------------------------- E: the edges against the wall line
def test_w1122_e_a_gutter_short_of_the_wall_line_is_asked_and_the_right_one_quiet():
    """Fails on main: no check held the gutter to the roof plan's wall line."""
    qs = code_questions(GOOD_FRAME, BAD_RUNS, kinds=("roof_edge",))
    assert [x["entry"] for x in qs] == ["e1"]
    assert "the gutter runs come to 34.0 m" in qs[0]["text"] and "expected at least 38.0 m" in qs[0]["text"]
    assert code_questions(GOOD_FRAME, GOOD_RUNS, kinds=("roof_edge",)) == []


def test_w1122_e_the_entries_call_is_sent_back_once():
    entries = {e["id"]: e for e in KS["entries"]}
    hj = job()
    m = Replay(BAD_RUNS, GOOD_RUNS)
    fr = frame_of(GOOD_FRAME)
    ans = HC.measure_entries(m, hj, "env", list(hj.views.values()), fr, H8.frame_values(fr))
    assert len(m.turns) == 2 and "e1 (rwg.plastic_gutter_m): the gutter runs come to 34.0 m" in m.turns[1]
    assert ans == GOOD_RUNS and entries


# ---------------------------------------------------------------- a storey height under 1.5 m (F-012 r2 FR24)
def heights(sf_expr):
    return {"frame": [{"id": "FR1", "kind": "height", "building": "B1", "part": None, "storey": "gf", "expr": "2.4",
                       "refs": ["RP-P004"]},
                      {"id": "FR2", "kind": "height", "building": "B1", "part": None, "storey": "sf", "expr": sf_expr,
                       "refs": ["RP-P004"]}], "assumptions": [], "questions": []}


def test_w1122_a_storey_height_under_1_5_m_is_sent_back_in_the_plan_call():
    """Fails on main: F-012 r2 took the sf height as the wall plate level less the floors below, 0.018 m."""
    m = Replay(heights("(5390-2689-2683)/1000"), heights("2129/1000"))
    ans = HC.frame(m, job(), "plan", "PLAN PART")
    assert len(m.turns) == 2 and "FR2: the sf height of B1 is 0.018 m" in m.turns[1]
    assert exprs(ans) == ["2.4", "2129/1000"]


def test_w1122_a_low_height_left_is_a_code_question_and_a_right_one_quiet():
    fr = heights("0.018")["frame"]
    H8.compute_frame(fr)
    h = {"frame": fr, "results": [], "quantities": [], "questions": []}
    H8.settle({"entries": [], "buildings": [{"id": "B1"}]}, NODES, h)
    assert any("FR2: the sf height of B1 is 0.018 m" in q["text"] for q in h["questions"] if q["kind"] == "frame")
    assert H8.low_heights(frame_of(heights("2129/1000"))) == []
