"""Technical golden set, W1.114 (ADR 0066; causes.md K49): ask or measure, the same in every run.

Golden bugs (W1.109 F-012 houses r1 and r2, same inventory, main 9bf5956; numbers only):
  A  r1 asked "board plus skim overlaps e267 (board) and e100 (skim)" on the wall finish and left it out (R67, R71,
     R72 not found); r2 measured 611 m2 (within 25%). Board, finish and skim are layers of one build-up.
  B  r1 counted a shower valve in 6 drawn rooms, then 1 tray and asked for screens, cold and waste points; r2 counted
     them per drawn room (R104 1 vs 6, R105 asked vs 6, R134 asked vs 14, R136 asked vs 20; firm 5, 5, 22, 22).

Bench house T-W1114 (invented, no firm data, no model): one building B1, gf and ff. Wall lining layers board (e1),
finish (e2, board plus skim), skim (e3), paint (e4), all element 3.1.1, faces wall_lining; a stud partition board
(e5, 2.7.1). Sanitary: shower valve e10, tray e11, screen e12, basin e13, WC e14, cold point e15, waste point e16,
wet room former e17. The wrong answers are written by hand in F-012 r1's shape, the right ones in r2's.
"""
import copy
import json

import pytest

from extract import dictionary as DI
from extract import house8 as H8
from extract import house_calls as HC
from extract import keyset as K
from extract import tasks as T

pytestmark = [pytest.mark.techgolden]

DIC = DI.load()
NODES = K.dict_nodes(DIC)


def _e(i, node, storeys=("gf", "ff")):
    n = NODES[node]
    return {"id": i, "node": node, "group": n["group"], "element": n["element"], "outcome": "listed",
            "buildings": ["B1"], "storeys": list(storeys), "unit": n["unit"], "rows": [], "rooms": []}


ENTRIES = [_e("e1", "wall_finish.plasterboard_board"), _e("e2", "wall_finish.plasterboard_finish"),
           _e("e3", "wall_finish.plaster_skim"), _e("e4", "wall_finish.paint_paint"),
           _e("e5", "int_wall.stud_partition_board"),
           _e("e10", "sanitary.shower_valve_nr"), _e("e11", "sanitary.shower_tray_nr"),
           _e("e12", "san_anc.shower_screen_nr"), _e("e13", "sanitary.basin_nr"), _e("e14", "sanitary.wc_nr"),
           _e("e15", "cold_water.point_nr"), _e("e16", "foul_ag.waste_point_nr"),
           _e("e17", "sanitary.wet_room_former_nr")]
KS = {"job": "T-W1114", "buildings": [{"id": "B1"}], "entries": ENTRIES, "questions": []}


def _q(entry, i, storey, room, value, refs, basis, unit=None):
    e = next(x for x in ENTRIES if x["id"] == entry)
    n = NODES[e["node"]]
    return {"id": f"{entry}.q{i}", "entry": entry, "node": e["node"], "building": "B1", "storey": storey,
            "room": room, "layer": n["layer"], "unit": unit or n["unit"], "expr_in": f"{value}", "expr": f"{value}",
            "value": float(value), "refs": refs, "basis": basis}


def _res(entry, outcome="measured", question=None):
    return {"entry": entry, "outcome": outcome, "question": question, "call": "int"}


OVERLAP = ("Board plus skim as one build-up overlaps e1 (board) and e3 (skim), which hold every room's wall lining. "
           "To avoid counting twice it is left out.")
ROOMS = [("gf", "LOUNGE", 40.0, "P001:room/LOUNGE"), ("gf", "KITCHEN", 30.0, "P001:room/KITCHEN"),
         ("ff", "BEDROOM 1", 35.0, "P002:room/BEDROOM 1")]
WET = [("gf", "SHOWER ROOM", "P001:room/SHOWER ROOM"), ("ff", "EN-SUITE 1", "P002:room/EN-SUITE"),
       ("ff", "EN-SUITE 2", "P002:room/EN-SUITE")]


def _lining(entries, scale=1.0):
    return [_q(i, j + 1, st, room, round(a * scale, 1), [ref, "WR-P001"], f"scaled (WR) {room}")
            for i in entries for j, (st, room, a, ref) in enumerate(ROOMS)]


def _house(wrong_a=True, wrong_b=True) -> dict:
    qs = _lining(["e1", "e3", "e4"]) + ([] if wrong_a else _lining(["e2"]))
    qs += [_q("e5", 1, "ff", "BEDROOM 1", 20.0, ["WR-P002"], "stud runs x storey height")]
    res = [_res(i) for i in ("e1", "e3", "e4", "e5")]
    res += [_res("e2", "question", OVERLAP) if wrong_a else _res("e2")]
    for j, (st, room, ref) in enumerate(WET):
        qs += [_q("e10", j + 1, st, room, 1, [ref], f"implied by the room set, {room}: shower"),
               _q("e13", j + 1, st, room, 1, [ref], f"implied by the room set, {room}"),
               _q("e14", j + 1, st, room, 1, [ref], f"implied by the room set, {room}")]
    res += [_res(i) for i in ("e10", "e13", "e14")] + [_res("e17", "question", "No room is named as a wet room.")]
    if wrong_b:          # r1's shape: one tray (gf), the rest asked
        qs += [_q("e11", 1, "gf", "SHOWER ROOM", 1, ["P001:room/SHOWER ROOM"], "shower room: one tray")]
        res += [_res("e11"), _res("e12", "question", "Shower screens are not drawn. Which showers have screens?"),
                _res("e15", "question", "Cold points: count per point, or as one installation?"),
                _res("e16", "question", "Sanitary fittings not read on the plans: waste points per fitting?")]
    else:                # r2's shape: per drawn room, storey totals where the room is not named
        for j, (st, room, ref) in enumerate(WET):
            qs += [_q("e11", j + 1, st, room, 1, [ref, "svc_a1"], "tray, assumed")]
        qs += [_q("e12", 1, "gf", None, 1, ["P001:room/SHOWER ROOM", "svc_a1"], "one per shower, assumed"),
               _q("e12", 2, "ff", None, 2, ["P002:room/EN-SUITE", "svc_a1"], "one per en-suite shower, assumed"),
               _q("e15", 1, "gf", None, 3, ["P001:room/SHOWER ROOM", "svc_a1"], "WC, basin, shower, assumed"),
               _q("e15", 2, "ff", None, 6, ["P002:room/EN-SUITE", "svc_a1"], "WC, basin, shower x 2, assumed"),
               _q("e16", 1, "gf", None, 2, ["P001:room/SHOWER ROOM", "svc_a1"], "basin and shower, assumed"),
               _q("e16", 2, "ff", None, 4, ["P002:room/EN-SUITE", "svc_a1"], "basin and shower x 2, assumed")]
        res += [_res(i) for i in ("e11", "e12", "e15", "e16")]
    questions = [{"entry": r["entry"], "kind": "measure", "text": r["question"], "by": "int"}
                 for r in res if r["outcome"] == "question"]
    return {"schema": H8.SCHEMA, "job": "T-W1114", "frame": [], "results": res, "quantities": qs, "checks": [],
            "tags": [], "changelog": [], "questions": questions, "assumptions": [
                {"id": "svc_a1", "what": "fittings per drawn room", "value": 1, "why": "room set", "refs": ["P002"]}]}


def _replay(h: dict) -> dict:
    """resettle with no scan (sheet rules off); every other house rule runs, and none may fail."""
    out = H8.resettle(copy.deepcopy(h), KS, DIC)
    assert out["_meta"]["problems"] == [], out["_meta"]["problems"]
    return out


def _total(h, entry):
    return round(sum(q["value"] for q in h["quantities"] if q["entry"] == entry and not q.get("check")), 3)


def _outcome(h, entry):
    return next(r["outcome"] for r in h["results"] if r["entry"] == entry)


def _asked(h):
    return sorted({q["entry"] for q in h["questions"] if q.get("kind") == "measure" and q.get("entry")})


# ---------- A: layers of one build-up ----------

def test_w1114_a_layer_asked_as_an_overlap_with_its_build_up_is_measured_on_the_same_area():
    """Fails on main 9bf5956: e2 stays a question, nothing measured (F-012 r1 e99, R67 R71 R72 not found)."""
    h = _replay(_house())
    assert _outcome(h, "e2") == "measured"
    assert _total(h, "e2") == _total(h, "e1") == 105.0
    q = [x for x in h["quantities"] if x["entry"] == "e2"]
    assert {x["layer"] for x in q} == {"finish"} and all(x["refs"] and x["basis"] for x in q)
    assert "e2" not in _asked(h)
    assert next(r for r in h["results"] if r["entry"] == "e2")["was_asked"] == OVERLAP


def test_w1114_a_the_call_that_asked_is_sent_back_once_naming_the_sibling():
    from extract.measurement.carry import layer_doubts
    d = layer_doubts(KS, NODES, _house())
    assert len(d) == 1 and d[0].startswith("e2:") and "e1" in d[0] and "same area" in d[0]
    assert layer_doubts(KS, NODES, _house(wrong_a=False)) == []


def test_w1114_a_control_two_elements_are_never_layers_of_one_build_up():
    """A partition's board (2.7.1) asked as an overlap with the wall finish board (3.1.1): E52 / W1.98's pair, not
    one build-up. It stays asked."""
    h = _house()
    r5 = next(r for r in h["results"] if r["entry"] == "e5")
    r5.update(outcome="question", question="Partition board overlaps e1 (wall board): counted in e1?")
    h["quantities"] = [q for q in h["quantities"] if q["entry"] != "e5"]
    h["questions"].append({"entry": "e5", "kind": "measure", "text": r5["question"], "by": "int"})
    h = _replay(h)
    assert _outcome(h, "e5") == "question" and "e5" in _asked(h)


def test_w1114_a_control_a_question_with_no_overlap_words_stays():
    h = _house()
    r = next(r for r in h["results"] if r["entry"] == "e2")
    r["question"] = h["questions"][0]["text"] = "Which walls take the DET 1 lining (e1, e3)? Not drawn."
    assert _outcome(_replay(h), "e2") == "question"


# ---------- B: implied counts, one per counted parent ----------

def _implied(h):
    return {q["entry"]: q["text"] for q in h["questions"] if q.get("kind") == "implied_count" and q.get("by") == "code"}


def test_w1114_b_counts_short_of_their_counted_fittings_are_sent_back_then_asked_by_code():
    """Fails on main f9ce1fe: no check; 1 tray beside 3 counted showers, screens and points asked, all silent
    (F-012 r1: R104 1, R105 R134 R136 not found). Code writes no count (rule 4): it names parents and rooms."""
    from extract.measurement.carry import implied_doubts
    h0 = _house(wrong_a=False)
    d = implied_doubts(KS, NODES, h0)
    assert any(t.startswith("e11 ") and "ff" in t and "EN-SUITE 1" in t and "EN-SUITE 2" in t for t in d)
    h = _replay(h0)
    q = _implied(h)
    assert set(q) == {"e11", "e12", "e15", "e16"}
    assert "2 shower_valve counted" in [t for t in d if t.startswith("e11 ") and " ff:" in t][0]
    assert _total(h, "e11") == 1 and _total(h, "e12") == _total(h, "e15") == _total(h, "e16") == 0
    assert not [x for x in h["quantities"] if x.get("by") == "code-carry" and x["entry"] in q]
    assert {_outcome(h, i) for i in ("e12", "e15", "e16")} == {"question"}


def test_w1114_b_waste_points_leave_the_wc_out_cold_points_take_it():
    d = implied_doubts_text(_house(wrong_a=False))
    cold = [t.split(" counted")[0] for t in d if t.startswith("e15 ")]
    waste = [t.split(" counted")[0] for t in d if t.startswith("e16 ")]
    assert cold and all(" wc" in t for t in cold)
    assert waste and not any(" wc" in t for t in waste) and all("basin" in t for t in waste)


def implied_doubts_text(h):
    from extract.measurement.carry import implied_doubts
    return implied_doubts(KS, NODES, h)


def test_w1114_b_control_the_right_run_is_quiet():
    """r2's shape (per room, or per storey naming no room): nothing added, nothing asked anew."""
    h0 = _house(wrong_a=False, wrong_b=False)
    h = _replay(h0)
    assert [q["id"] for q in h["quantities"]] == [q["id"] for q in h0["quantities"]]
    assert _asked(h) == _asked(h0) == ["e17"] and _implied(h) == {}
    assert implied_doubts_text(h0) == []


def test_w1114_b_a_wet_room_former_takes_its_room_out_of_the_trays():
    h = _house(wrong_a=False)
    h["quantities"].append(_q("e17", 1, "ff", "EN-SUITE 2", 1, ["P002:room/EN-SUITE"], "wet room former drawn"))
    next(r for r in h["results"] if r["entry"] == "e17").update(outcome="measured", question=None)
    h["questions"] = [q for q in h["questions"] if q["entry"] != "e17"]
    t = _implied(_replay(h))["e11"]
    assert "EN-SUITE 1" in t and "EN-SUITE 2" not in t


def test_w1114_b_control_no_counted_parent_no_question():
    """With no shower valve counted nothing names a tray or screen short: the model's own questions stand alone."""
    h = _house(wrong_a=False)
    h["quantities"] = [q for q in h["quantities"] if q["entry"] not in ("e10", "e11")]
    for i in ("e10", "e11"):
        next(r for r in h["results"] if r["entry"] == i).update(outcome="question", question="Showers? Trays?")
        h["questions"].append({"entry": i, "kind": "measure", "text": "Showers? Trays?", "by": "int"})
    h = _replay(h)
    assert _outcome(h, "e11") == "question" and _outcome(h, "e12") == "question"
    assert "e11" not in _implied(h) and "e12" not in _implied(h)


def test_w1114_replay_is_idempotent():
    once = _replay(_house())
    twice = _replay(once)
    assert [q["id"] for q in twice["quantities"]] == [q["id"] for q in once["quantities"]]
    assert _asked(twice) == _asked(once)
    assert sorted(q["text"] for q in twice["questions"]) == sorted(q["text"] for q in once["questions"])


def test_w1114_b_control_a_level_shower_and_its_valve_are_one_fitting():
    """F-007's shape: a level shower counted on two nodes (valve, level shower) is one waste and one cold point."""
    ents = ENTRIES + [_e("e18", "sanitary.level_shower_nr")]
    ks = dict(KS, entries=ents)
    h = _house(wrong_a=False, wrong_b=False)
    h["quantities"].append(_q("e10", 9, "gf", "SHOWER ROOM", 1, ["P001:room/SHOWER ROOM"], "level shower") | {
        "id": "e18.q1", "entry": "e18", "node": "sanitary.level_shower_nr"})
    h["results"].append(_res("e18"))
    from extract.measurement.carry import implied_findings
    assert [e for e, _ in implied_findings(ks, NODES, h) if e in ("e15", "e16")] == []


# ---------- the svc call's send-back (house_calls.measure_entries, fake model) ----------

class Replay:
    def __init__(self, *answers):
        self.texts, self.turns = [json.dumps(a) for a in answers], []

    def ask(self, prompt):
        self.turns.append(prompt)
        return T.Reply(self.texts.pop(0), 0.0, 0.0, "s1", prompt)

    def fix(self, reply, message):
        self.turns.append(message)
        return T.Reply(self.texts.pop(0), 0.0, 0.0, "s1", reply.prompt)


SVC = ("e10", "e11", "e12", "e13", "e14", "e15", "e16", "e17")
SHEETS = {"P001": {"dimensions": [{"id": "d1", "mm": 5}]}, "P002": {"dimensions": [{"id": "d1", "mm": 5}]}}


def _svc_answer(h):
    out = {"results": [], "assumptions": h["assumptions"]}
    for r in h["results"]:
        if r["entry"] not in SVC:
            continue
        qs = [{k: q[k] for k in ("building", "storey", "room", "expr", "basis")} | {"refs": [x.split(":")[0]
                                                                                          for x in q["refs"]]}
              for q in h["quantities"] if q["entry"] == r["entry"]]
        out["results"].append({"entry": r["entry"], "outcome": r["outcome"], "question": r["question"],
                               "quantities": qs})
    return out


def _svc_run(*answers):
    ks = {**KS, "entries": [e for e in ENTRIES if e["id"] in SVC]}
    entries = {e["id"]: e for e in ks["entries"]}
    views = {i: H8.entry_view(e, NODES[e["node"]]) for i, e in entries.items()}
    hj = HC.HouseJob(ks, NODES, DIC["enums"], entries, views, "HEAD", "FRAME", "ENTRIES", SHEETS, {}, "", [])
    m = Replay(*answers)
    HC.measure_entries(m, hj, "svc", list(views.values()), [], {})
    return m


def test_w1114_b_the_svc_call_is_sent_back_once_naming_the_short_counts():
    """Fails on main f9ce1fe: no send-back; the short answer is taken at the first turn."""
    wrong = _svc_answer(_house(wrong_a=False))
    right = _svc_answer(_house(wrong_a=False, wrong_b=False))
    m = _svc_run(wrong, right)
    assert len(m.turns) == 2 and "W1.114 e11 " in m.turns[1] and "EN-SUITE 1" in m.turns[1]
    m = _svc_run(wrong, wrong, wrong)
    assert len(m.turns) == 2                     # once, never twice: the code question is house8's
    m = _svc_run(right)
    assert len(m.turns) == 1                     # control: quiet
