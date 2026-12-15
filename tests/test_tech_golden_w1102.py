"""Technical golden set, T-W1102 (W1.102, ADR 0066, ADR 0079): the fittings of a counted en-suite room set.
Invented box, answers written by hand in the house v15 form, replayed by a fake model: no model, no firm data.

Golden bug (W1.94b, F-012, numbers and NRM codes only): the house counted a sanitary room set (5.1, item) in each of
4 first floor en-suites, then counted no WC pan, basin, basin tap or shower in them and asked per room instead
(WC 6 -> 2, shower valve 6 -> 2, basin and basin tap 6 -> a question). The wet room check was settled by the
question, so nothing sent it back. An en-suite the plans draw and the house counts plainly holds its fittings
(implied, ADR 0079): a question alone does not settle it.

Box: two storeys. GF hall, WC, kitchen; FF bedrooms 1 and 2, en-suites 1 and 2 (door schedule rows, a spec item
"En-suite bathrooms to every bedroom"). Key set: WC pan, basin, basin tap, shower valve, room set. Known: 2 en-suites,
each 1 WC pan, 1 basin, 1 basin tap, 1 shower valve; the GF WC 1 WC pan.

Expected: a soft doubt per fitting kind, sent back as a fix turn naming the rooms; a fix that counts them per room is
quiet; still left after the fixes, a count question by code; never a count set by the check.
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


def entry(i, node, storeys, unit="nr"):
    return {"id": i, "node": node, "group": "5.1.1", "outcome": "listed", "unit": unit, "buildings": ["B1"],
            "storeys": storeys}


def qty(storey, expr, refs, basis, room=None):
    return {"building": "B1", "storey": storey, "expr": expr, "refs": refs, "basis": basis} | (
        {"room": room} if room else {})


def answer(*results, asked=(), questions=()):
    return {"results": [{"entry": i, "outcome": "measured", "quantities": list(qs)} for i, qs in results]
            + [{"entry": i, "outcome": "question", "question": q} for i, q in asked],
            "assumptions": [], "questions": list(questions)}


KS = {"job": "T-W1102", "buildings": [{"id": "B1"}], "entries": [
    entry("w", "sanitary.wc_nr", ["all"]), entry("b", "sanitary.basin_nr", ["all"]),
    entry("t", "sanitary.basin_tap_nr", ["all"]), entry("v", "sanitary.shower_valve_nr", ["all"]),
    entry("r", "sanitary.room_set_item", ["all"], "item")]}
GROUNDS = {"RS-P001": {"basis": "scaled", "rooms": [
    {"id": "RS-P001/r1", "name": "HALL", "area_m2": 6.0, "perimeter_m": 10.0},
    {"id": "RS-P001/r2", "name": "WC", "area_m2": 2.72, "perimeter_m": 6.6},
    {"id": "RS-P001/r3", "name": "KITCHEN", "area_m2": 16.0, "perimeter_m": 16.0}], "sum": {"not_sized": []}},
    "RS-P002": {"basis": "scaled", "rooms": [
        {"id": "RS-P002/r1", "name": "BEDROOM 1", "area_m2": 14.0, "perimeter_m": 15.0},
        {"id": "RS-P002/r2", "name": "BEDROOM 2", "area_m2": 12.0, "perimeter_m": 14.0},
        {"id": "RS-P002/r3", "name": "EN-SUITE 1", "area_m2": 4.0, "perimeter_m": 8.0},
        {"id": "RS-P002/r4", "name": "EN-SUITE 2", "area_m2": 4.0, "perimeter_m": 8.0}], "sum": {"not_sized": []}}}
SETS = ("r", [qty("ff", "1", ["RS-P002"], "en-suite to bedroom 1", "EN-SUITE 1"),
              qty("ff", "1", ["RS-P002"], "en-suite to bedroom 2", "EN-SUITE 2")])
ASKED = [(e, "How many are drawn in each of: gf WC, KITCHEN; ff EN-SUITE 1, EN-SUITE 2?") for e in ("b", "t", "v")]
MISSED = answer(SETS, ("w", [qty("gf", "1", ["RS-P001"], "WC pan in the WC", "WC")]), asked=ASKED)


def per_suite(i, what):
    return (i, [qty("ff", "1", ["RS-P002"], f"{what}, implied by the room set, EN-SUITE 1",
                    "EN-SUITE 1"),
                qty("ff", "1", ["RS-P002"], f"{what}, implied by the room set, EN-SUITE 2",
                    "EN-SUITE 2")])


FIXED = answer(SETS, ("w", [qty("gf", "1", ["RS-P001"], "WC pan in the WC", "WC")] + per_suite("w", "WC")[1]),
               per_suite("b", "basin"), per_suite("t", "basin tap"), per_suite("v", "shower valve"),
               questions=[{"q": "gf WC and KITCHEN: is a basin or sink drawn?", "refs": ["RS-P001"]}])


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


def unfitted(ks, house, d):
    """The room set findings only (by their words, so the controls run on main too)."""
    return [f for f in services_findings(ks, house, d["nodes"], GROUNDS) if "room set" in f.text]


def job(ks, grounds, d):
    entries = {e["id"]: e for e in ks["entries"]}
    views = {i: H8.entry_view(e, d["nodes"][e["node"]]) for i, e in entries.items()}
    return HC.HouseJob(ks, d["nodes"], d["enums"], entries, views, "HEAD", "FRAME", "ENTRIES", {}, grounds, "", [])


def test_w1102_en_suites_with_a_room_set_and_no_fittings_are_found_per_kind(dic):
    house = house_of(KS, dic["nodes"], MISSED)
    assert validate_house(KS, house, dic["nodes"], dic["enums"]) == []          # the old rules pass it silently
    f = services_findings(KS, house, dic["nodes"], GROUNDS)
    assert sorted(x.entry for x in f) == ["b", "t", "v", "w"]                    # on main: [] (the question settled it)
    for x in f:
        assert "'EN-SUITE 1'" in x.text and "'EN-SUITE 2'" in x.text and "ADR 0079" in x.text
        assert "'WC'" not in x.text                                               # the GF WC has no room set


def test_w1102_the_fix_turn_carries_the_rooms_and_its_fix_stands(dic):
    hj = job(KS, GROUNDS, dic)
    m = Replay(MISSED, FIXED)
    ans = HC.measure_entries(m, hj, "svc", list(hj.views.values()), [], {})
    assert len(m.turns) == 2 and "a sanitary room set is counted in 2 room(s)" in m.turns[1]
    house = house_of(KS, dic["nodes"], ans)
    assert services_findings(KS, house, dic["nodes"], GROUNDS) == []
    got = {i: sum(q["value"] for q in house["quantities"] if q["entry"] == i) for i in "wbtv"}
    assert got == {"w": 3, "b": 2, "t": 2, "v": 2}


def test_w1102_still_left_after_the_fixes_is_a_question_never_a_count(dic):
    hj = job(KS, GROUNDS, dic)
    m = Replay(MISSED, MISSED, MISSED)
    ans = HC.measure_entries(m, hj, "svc", list(hj.views.values()), [], {})
    assert len(m.turns) == 3
    house = house_of(KS, dic["nodes"], ans)
    before = [q["value"] for q in house["quantities"]]
    qs = H8.services_questions(KS, house, dic["nodes"], GROUNDS)
    assert sorted(q["entry"] for q in qs) == ["b", "t", "v", "w"]
    assert all(q["kind"] == "count" and q["by"] == H8.SERVICES_BY for q in qs)
    house["questions"] += qs
    assert [q["value"] for q in house["quantities"]] == before                    # never a count by code
    assert validate_house(KS, house, dic["nodes"], dic["enums"]) == []


def test_w1102_control_a_bath_or_a_zero_with_its_reason_answers_the_room(dic):
    ans = answer(SETS, per_suite("w", "WC"), per_suite("b", "basin"), per_suite("t", "basin tap"),
                 ("v", [qty("ff", "0", ["RS-P002"], "no shower drawn: a bath", "EN-SUITE 1")]))
    ks = {**KS, "entries": KS["entries"] + [entry("a", "sanitary.bath_nr", ["ff"])]}
    ans["results"].append({"entry": "a", "outcome": "measured", "quantities": [
        qty("ff", "1", ["RS-P002"], "bath drawn", "EN-SUITE 1"),
        qty("ff", "1", ["RS-P002"], "bath drawn", "EN-SUITE 2")]})
    assert unfitted(ks, house_of(ks, dic["nodes"], ans), dic) == []


def test_w1102_control_a_kind_the_key_set_does_not_list_or_storey_it_does_not_cover_is_not_asked(dic):
    ks = {**KS, "entries": [e for e in KS["entries"] if e["id"] != "t"]}
    ks["entries"] = [e | ({"storeys": ["gf"]} if e["id"] == "v" else {}) for e in ks["entries"]]
    ans = answer(SETS, per_suite("w", "WC"), per_suite("b", "basin"))
    assert unfitted(ks, house_of(ks, dic["nodes"], ans), dic) == []


def test_w1102_control_no_room_set_counted_leaves_the_check_quiet(dic):
    ans = answer(("w", [qty("gf", "1", ["RS-P001"], "WC pan in the WC", "WC")]), asked=ASKED)
    assert unfitted(KS, house_of(KS, dic["nodes"], ans), dic) == []
