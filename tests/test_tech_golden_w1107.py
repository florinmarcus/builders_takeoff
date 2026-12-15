"""Technical golden set, W1.107 (ADR 0066; causes.md K44): wall finishes and ceilings against code's own geometry.

Golden bug (W1.103 noise run, W1.106 diagnosis; F-012, numbers only): the same inputs gave plasterboard finish 228
against 720 m2 (answer 758: one run took the inner face of the external walls only) and ceiling paint 565 against
429 (answer 422: one run took the roof storey's whole outline, eaves voids in). The lining check fired only as a
question after the house; no check held the ceilings to the rooms; the communal check pushed the right run the wrong
way on the roof storey.

Bench house T-W1107 (invented, no firm data, no model): gf and ff, ff a room in a pitched roof (slope / plan 1.25).
  gf: wall runs WR-P001 lining face 60 m, height 2.5 (150 m2); printed rooms on P001 50 m2 (4 rooms)
  ff: wall runs WR-P002 lining face 40 m, height 2.4 (96 m2); printed rooms on P002 40 m2 (4 rooms)
  code rooms: WR-P001/r1 LOUNGE perimeter 18 m; RS-P002-R01 BEDROOM 1 perimeter 14.2 m
Checks: A finishes >= 0.6 x face x height per storey and coat family; B ceilings 0.9 to 1.15 x rooms (ff up to
x 1.25), paint = board within 5%; F a room code sized is never measured on an assumed size.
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

pytestmark = [pytest.mark.techgolden]

DIC = json.loads(K.DICTIONARY.read_text(encoding="utf-8"))
NODES = K.dict_nodes(DIC)


def ent(i, node):
    return {"id": i, "node": node, "group": NODES[node]["element"], "outcome": "listed", "unit": "m2",
            "buildings": ["B1"], "storeys": ["gf", "ff"]}


KS = {"job": "T-W1107", "buildings": [{"id": "B1"}], "questions": [], "entries": [
    ent("e1", "wall_finish.plasterboard_finish"), ent("e2", "wall_finish.paint_paint"),
    ent("e3", "ceiling.plasterboard_board"), ent("e4", "ceiling.paint_paint")]}

FRAME = [
    {"id": "FR1", "kind": "outline_inside", "building": "B1", "part": None, "storey": "gf", "expr": "60", "refs": ["P001:d1"]},
    {"id": "FR2", "kind": "height", "building": "B1", "part": None, "storey": "gf", "expr": "2.5", "refs": ["P003:d1"]},
    {"id": "FR3", "kind": "outline_inside", "building": "B1", "part": None, "storey": "ff", "expr": "70", "refs": ["P002:d1"]},
    {"id": "FR4", "kind": "height", "building": "B1", "part": None, "storey": "ff", "expr": "2.4", "refs": ["P003:d1"]},
    {"id": "FR5", "kind": "roof_part", "building": "B1", "part": "main", "storey": "roof", "roof": "pitched",
     "expr": "60", "slope": 75.0, "refs": ["P004:d1"]}]
H8.compute_frame(FRAME)

ROOMS_GF = [("LOUNGE", 20.0), ("KITCHEN", 18.0), ("HALL", 8.0), ("WC", 4.0)]
ROOMS_FF = [("BEDROOM 1", 12.0), ("BEDROOM 2", 16.0), ("BATH", 6.0), ("LANDING", 6.0)]
FACTS = {"P001": {"rooms": [{"name": n, "area_m2": a} for n, a in ROOMS_GF]},
         "P002": {"rooms": [{"name": n, "area_m2": a} for n, a in ROOMS_FF]}}
WR = {"WR-P001": {"basis": "vector", "storey": "gf", "lining_face_m": 60.0, "internal_wall_run_m": 10.0},
      "WR-P002": {"basis": "vector", "storey": "ff", "lining_face_m": 40.0, "internal_wall_run_m": 6.0}}
ROOMS = {"WR-P001/r1": {"id": "WR-P001/r1", "area_m2": 20.0, "perimeter_m": 18.0, "words": ["LOUNGE", "Area:", "20m²"]},
         "RS-P002-R01": {"id": "RS-P002-R01", "name": "BEDROOM 1", "area_m2": 12.0, "perimeter_m": 14.2}}
GROUNDS = WR | ROOMS | H8.frame_grounds(FRAME)


def q(storey, room, expr, basis, refs):
    return {"building": "B1", "storey": storey, "room": room, "expr": expr, "refs": refs, "basis": basis}


def walls(entry, gf, ff):
    return {"entry": entry, "outcome": "measured", "quantities": gf + ff}


# the right run: every room, perimeter x height less openings; code rooms cited
GF_ROOMS = [q("gf", "LOUNGE", "18*{FR2}-2", "scaled (WR): perimeter x height less the door", ["WR-P001/r1", "FR2"]),
            q("gf", "KITCHEN", "16*{FR2}", "perimeter from the printed chains x height", ["WR-P001", "FR2"]),
            q("gf", "HALL", "12*{FR2}", "perimeter from the printed chains x height", ["WR-P001", "FR2"]),
            q("gf", "WC", "8*{FR2}", "perimeter from the printed chains x height", ["WR-P001", "FR2"])]
FF_ROOMS = [q("ff", "BEDROOM 1", "14.2*{FR4}", "scaled room size: perimeter x height", ["RS-P002-R01", "FR4"]),
            q("ff", "BEDROOM 2", "16*{FR4}", "perimeter from the printed chains x height", ["WR-P002", "FR4"]),
            q("ff", "BATH", "10*{FR4}", "perimeter from the printed chains x height", ["WR-P002", "FR4"]),
            q("ff", "LANDING", "10*{FR4}", "perimeter from the printed chains x height", ["WR-P002", "FR4"])]
# the wrong run (F-012 r1's shape): the inner face of the external walls only; one room on an assumed size
GF_OUTER = [q("gf", "external walls", "24*{FR2}", "inner face of the external walls x height", ["WR-P001", "FR2"])]
FF_OUTER = [q("ff", "BEDROOM 1", "16*{FR4}", "perimeter assumed 16 m x height", ["WR-P002", "FR4"]),
            q("ff", "external walls", "5*{FR4}", "inner face of the external walls x height", ["WR-P002", "FR4"])]


def ceilings(entry, gf, ff):
    return {"entry": entry, "outcome": "measured", "quantities": [
        q("gf", "all rooms", gf, "printed room areas summed", ["WR-P001", "FR1"]),
        q("ff", "all rooms", ff, "rooms, sloping parts x slope", ["WR-P002", "FR3"])]}


GOOD = {"results": [walls("e1", GF_ROOMS, FF_ROOMS), walls("e2", GF_ROOMS, FF_ROOMS),
                    ceilings("e3", "50", "46"), ceilings("e4", "50", "46")]}
BAD = {"results": [walls("e1", GF_OUTER, FF_OUTER), walls("e2", GF_OUTER, FF_OUTER),
                   ceilings("e3", "50", "{FR3}"), ceilings("e4", "50", "{FR3}")]}     # ff: the whole outline
PAINT_OFF = copy.deepcopy(GOOD)
PAINT_OFF["results"][3] = ceilings("e4", "50", "40")                                  # paint 40 against board 46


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


def job(facts=FACTS, ks=KS):
    entries = {e["id"]: e for e in ks["entries"]}
    views = {i: H8.entry_view(e, NODES[e["node"]]) for i, e in entries.items()}
    return HC.HouseJob(ks, NODES, DIC["enums"], entries, views, "HEAD", "FRAME", "ENTRIES", facts, GROUNDS, "", [])


def run(*answers, facts=FACTS, ks=KS):
    m, hj = Replay(*answers), job(facts, ks)
    ans = HC.measure_entries(m, hj, "int", list(hj.views.values()), FRAME, H8.frame_values(FRAME))
    return m, ans


def house_of(ans, ks=KS):
    entries = {e["id"]: e for e in ks["entries"]}
    res, qs, tg, cl, qq = H8.take_entries(ans, "int", NODES, entries, H8.frame_values(FRAME))
    return {"frame": FRAME, "wall_runs": WR, "room_areas": {"gf": {"sheet": "P001", "area_m2": 50.0, "rooms": 4},
                                                            "ff": {"sheet": "P002", "area_m2": 40.0, "rooms": 4}},
            "room_grounds": ROOMS, "results": res, "quantities": qs, "tags": tg, "changelog": cl, "questions": qq}


def code_questions(ans, ks=KS):
    h = house_of(ans, ks)
    H8.settle(ks, NODES, h)
    return [x for x in h["questions"] if x.get("by") == "code"]


def total(ans, entry, storey):
    return sum(x["value"] for x in house_of(ans)["quantities"] if x["entry"] == entry and x["storey"] == storey)


def test_w1107_bench_numbers():
    assert total(GOOD, "e1", "gf") == pytest.approx(133.0) and total(GOOD, "e1", "ff") == pytest.approx(120.48)
    assert total(BAD, "e1", "gf") == pytest.approx(60.0) and total(BAD, "e1", "ff") == pytest.approx(50.4)
    assert total(BAD, "e3", "ff") == pytest.approx(70.0)


# ---------------------------------------------------------------- A. wall finishes against the lining faces
def test_w1107_a_finishes_short_of_the_lining_faces_are_sent_back_in_the_int_call_and_the_fix_stands():
    """Fails on main: the lining check was only a question after the house; the call was never sent back."""
    m, ans = run(BAD, GOOD)
    assert len(m.turns) == 2
    back = m.turns[1]
    assert "wall finishes on gf (base: e1) come to 60.0 m2" in back and "150.0 m2" in back
    assert "wall finishes on ff (base: e1) come to 50.4 m2" in back and "96.0 m2" in back
    assert "wall finishes on gf (paint: e2)" in back
    assert ans == GOOD


def test_w1107_a_still_short_after_the_send_back_is_a_code_question_never_a_refusal():
    m, ans = run(BAD, BAD, BAD)
    assert len(m.turns) == 2                                        # ask + one send-back, never twice
    assert total(ans, "e1", "gf") == pytest.approx(60.0)            # the answer stands: code adds no number (rule 4)
    qs = [x["text"] for x in code_questions(ans) if x["kind"] == "wall_runs"]
    assert any("wall finishes on gf (base: e1)" in t for t in qs) and any("on ff (base: e1)" in t for t in qs)
    assert not [p for p in validate_house(KS, house_of(ans), NODES, DIC["enums"]) if "W1.107" in p]


# ---------------------------------------------------------------- B. ceilings against the printed room areas
def test_w1107_b_a_roof_storey_ceiling_taken_as_its_outline_is_sent_back():
    """ff ceilings 70 m2 (the outline, eaves in) against rooms 40 m2 x slope 1.25 x 1.15 = 57.5 at most."""
    m, _ = run(BAD, GOOD)
    back = m.turns[1]
    assert "ceilings on ff (board: e3) come to 70.0 m2" in back and "36.0 to 57.5 m2" in back
    assert "ceilings on ff (paint: e4)" in back
    assert "ceilings on gf" not in back                             # gf 50 m2 = the rooms


def test_w1107_b_ceiling_paint_off_the_board_is_sent_back():
    m, ans = run(PAINT_OFF, GOOD)
    assert len(m.turns) == 2
    assert "ceiling paint on ff (e4) is 40.0 m2, the ceiling board (e3) 46.0 m2" in m.turns[1]
    assert "wall finishes" not in m.turns[1] and "ceilings on" not in m.turns[1]


def test_w1107_b_communal_check_on_the_roof_storey_uses_the_room_areas():
    """Fails on main: ff ceilings 46 m2 under 0.75 x the outline 70 m2 asked "communal areas left out?", pushing
    the right answer (the rooms, 40 m2 plan) toward the wrong one (the outline)."""
    assert not [x for x in code_questions(GOOD) if x["kind"] == "communal"]
    lost = copy.deepcopy(GOOD)
    lost["results"][2] = ceilings("e3", "50", "20")                 # half the room in the roof left out: still asked
    lost["results"][3] = ceilings("e4", "50", "20")
    assert any("printed room areas on P002" in x["text"] for x in code_questions(lost) if x["kind"] == "communal")


def test_w1107_b_two_buildings_are_not_checked_against_one_sheet_of_rooms():
    two = copy.deepcopy(KS)
    two["buildings"] = [{"id": "B1"}, {"id": "B2"}]
    m, _ = run(PAINT_OFF, ks=two)
    assert len(m.turns) == 1


# ---------------------------------------------------------------- F. room perimeters from code
def test_w1107_f_an_assumed_perimeter_where_code_sized_the_room_is_sent_back():
    m, _ = run(BAD, GOOD)
    back = m.turns[1]
    assert "e1 (wall_finish.plasterboard_finish) BEDROOM 1 on ff: its size is assumed" in back
    assert "RS-P002-R01 perimeter 14.20 m" in back and "open side follows the wall runs" in back


def test_w1107_f_an_assumed_room_code_never_sized_is_left_alone():
    """F names only what code has: a room with no code room keeps its question to the model's basis."""
    from extract.measurement import finishes as FN
    qs = [q("ff", "BATH", "10*{FR4}", "perimeter assumed 10 m", ["WR-P002", "FR4"]) | {"entry": "e1"}]
    assert FN.perimeter_findings(KS, NODES, qs, GROUNDS, WR) == []


# ---------------------------------------------------------------- controls
def test_w1107_control_the_right_run_is_quiet_no_send_back_no_question():
    m, ans = run(GOOD)
    assert len(m.turns) == 1
    assert not [x for x in code_questions(ans) if x["kind"] in ("finishes", "communal", "wall_runs")]


def test_w1107_control_no_printed_rooms_and_no_vector_runs_checks_nothing():
    """F-007's shape: a picture plan (no lining face) and no printed room areas: A and B are silent."""
    from extract.measurement import finishes as FN
    h = house_of(BAD)
    assert FN.lining_findings(KS, NODES, h["quantities"], FRAME, {"WR-P002:gf": {"storey": "gf"}}) == []
    assert FN.ceiling_findings(KS, NODES, h["quantities"], FRAME, {}) == []
    assert FN.printed_room_areas({}, WR) == {}
