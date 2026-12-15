"""Technical golden set, T-L3S (W1.55, ADR 0066, ADR 0077): the services counts of a box house against its scan.

Golden bug (F-007 deep dive, key set v3, 15 Dec; numbers only): the house counted 4 wet rooms where the room list
shows 5 (5.1.1, 5.1.2, 5.6.1 at 4 against 5), and counted other switch kinds into the switch entry (5.8.3: 37
against 29). T-L3S holds 5 wet rooms (kitchen, utility, WC; bathroom, en-suite) and a lighting legend of three
switch kinds; the svc call's answers are written by hand in the house v15 form (tests/fixtures/tech-golden/l3s),
replayed by a fake model: no model, no firm data.
"""
import json
from pathlib import Path

import pytest

from extract import house8 as H8
from extract import house_calls as HC
from extract import keyset as K
from extract import tasks as T
from extract.measurement import validate_house
from extract.measurement.services import services_findings

pytestmark = [pytest.mark.techgolden, pytest.mark.tech_l3]

FIX = Path(__file__).parent / "fixtures" / "tech-golden" / "l3s"


def load(name):
    return json.loads((FIX / name).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def case():
    dic = json.loads(K.DICTIONARY.read_text(encoding="utf-8"))
    return {"ks": load("keyset.json"), "grounds": load("grounds.json"), "answers": load("answers.json"),
            "nodes": K.dict_nodes(dic), "enums": dic["enums"]}


def house_of(c, ans):
    entries = {e["id"]: e for e in c["ks"]["entries"]}
    res, qs, tg, cl, qq = H8.take_entries(ans, "svc", c["nodes"], entries, {})
    return {"results": res, "quantities": qs, "tags": tg, "changelog": cl, "questions": qq}


class Replay:
    """The stored answers in turn, as the svc call's model; records each turn's message."""

    def __init__(self, *texts):
        self.texts, self.turns, self.store = list(texts), [], None

    def ask(self, prompt):
        self.turns.append(prompt)
        return T.Reply(self.texts.pop(0), 0.0, 0.0, "s1", prompt)

    def fix(self, reply, message):
        self.turns.append(message)
        return T.Reply(self.texts.pop(0), 0.0, 0.0, "s1", reply.prompt)


def job(c):
    ks = c["ks"]
    entries = {e["id"]: e for e in ks["entries"]}
    views = {i: H8.entry_view(e, c["nodes"][e["node"]]) for i, e in entries.items()}
    return HC.HouseJob(ks, c["nodes"], c["enums"], entries, views, "HEAD", "FRAME", "ENTRIES", {}, c["grounds"], "",
                       [])


def test_l3s_old_house_rules_pass_the_missed_wet_room_and_the_merged_switches_silently(case):
    """The bug as the old code saw it: the 'missed' house is valid; the new check finds both, with the room and
    both numbers."""
    house = house_of(case, case["answers"]["missed"])
    assert validate_house(case["ks"], house, case["nodes"], case["enums"]) == []
    f = services_findings(case["ks"], house, case["nodes"], case["grounds"])
    assert [x.entry for x in f] == [None, "e4", "e4"]
    assert "'en suite'" in f[0].text and "shows 1" in f[0].text and "name 0" in f[0].text
    assert "counts 12" in f[1].text and "finds 8" in f[1].text and "'2 gang switch'" in f[2].text


def test_l3s_the_svc_call_is_sent_back_and_its_fix_stands(case):
    m = Replay(json.dumps(case["answers"]["missed"]), json.dumps(case["answers"]["fixed"]))
    ans = HC.measure_entries(m, job(case), "svc", list(job(case).views.values()), [], {})
    assert len(m.turns) == 2 and "'en suite'" in m.turns[1] and "counts 12" in m.turns[1]
    assert services_findings(case["ks"], house_of(case, ans), case["nodes"], case["grounds"]) == []


def test_l3s_still_wrong_after_the_fixes_is_a_question_not_a_refusal(case):
    """Never a count added by code (rule 4), never a refused house: the call returns after its 2 fixes, and the
    build's code questions carry each finding (kind count) while the house stays valid."""
    missed = json.dumps(case["answers"]["missed"])
    m = Replay(missed, missed, missed)
    ans = HC.measure_entries(m, job(case), "svc", list(job(case).views.values()), [], {})
    assert len(m.turns) == 3
    house = house_of(case, ans)
    before = [q["value"] for q in house["quantities"]]
    qs = H8.services_questions(case["ks"], house, case["nodes"], case["grounds"])
    assert [(q["entry"], q["kind"], q["by"]) for q in qs] == [(None, "count", H8.SERVICES_BY),
                                                             ("e4", "count", H8.SERVICES_BY),
                                                             ("e4", "count", H8.SERVICES_BY)]
    house["questions"] += qs
    assert [q["value"] for q in house["quantities"]] == before
    assert validate_house(case["ks"], house, case["nodes"], case["enums"]) == []


def test_l3s_resettle_asks_again_with_the_scan_and_keeps_the_old_questions_without_it(case):
    from extract.measurement import SheetFacts
    dic = json.loads(K.DICTIONARY.read_text(encoding="utf-8"))
    house = house_of(case, case["answers"]["missed"])
    house["questions"] += H8.services_questions(case["ks"], house, case["nodes"], case["grounds"])
    kept = H8.resettle(json.loads(json.dumps(house)), case["ks"], dic)
    assert sum(q.get("by") == H8.SERVICES_BY for q in kept["questions"]) == 3
    fixed = house_of(case, case["answers"]["fixed"]) | {"questions": house["questions"]}
    again = H8.resettle(fixed, case["ks"], dic, SheetFacts({}, case["grounds"]))
    assert [q for q in again["questions"] if q.get("by") == H8.SERVICES_BY] == []
