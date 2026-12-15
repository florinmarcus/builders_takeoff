"""Technical golden set, W1.101 (ADR 0066; causes.md K36): picture wall runs keyed by storey.

Golden bug (W1.94 and W1.94b, F-007 house, both runs; numbers only): a sheet with no CAD layers gives one wall run
per plan, keyed WR-<ref>:<storey> (WR-P002:gf, WR-P002:ff). The grounding check split every ref at ':' and read
WR-P002:ff as the sheet WR-P002, so the right key was sent back as "cites unknown sheet WR-P002". The internal walls
call took 2 fix turns (the most) and its walls ended citing no wall run at all.

Bench house T-W1101 (invented, no firm data): one sheet T02 with no CAD layers, two plans on it, gf and ff.
  WR-T02:gf: internal runs 100 stud 12 m; WR-T02:ff: 100 stud 9 m. Heights 2.5 and 2.4 m.
The entries answers are written here by hand and replayed by a fake model.
"""
import json

import pytest

from extract import house as H
from extract import house8 as H8
from extract import house_calls as HC
from extract import keyset as K
from extract import tasks as T

pytestmark = [pytest.mark.techgolden]

DIC = json.loads(K.DICTIONARY.read_text(encoding="utf-8"))
NODES = K.dict_nodes(DIC)

KS = {"job": "T-W1101", "buildings": [{"id": "B1"}], "questions": [], "entries": [
    {"id": "e1", "node": "int_wall.stud_partition", "group": "2.7.1", "outcome": "listed", "unit": "m2",
     "buildings": ["B1"], "storeys": ["gf", "ff"], "type": {"value": "100 stud"}}]}

FRAME = [
    {"id": "FR1", "kind": "height", "building": "B1", "part": None, "storey": "gf", "expr": "2.5", "refs": ["T03:d1"]},
    {"id": "FR2", "kind": "height", "building": "B1", "part": None, "storey": "ff", "expr": "2.4", "refs": ["T03:d1"]}]
H8.compute_frame(FRAME)

WR = {"WR-T02:gf": {"basis": "picture", "storey": "gf", "internal_wall_run_m": 12.0,
                    "internal_runs_m_by_class": {"up to 110": 12.0}},
      "WR-T02:ff": {"basis": "picture", "storey": "ff", "internal_wall_run_m": 9.0,
                    "internal_runs_m_by_class": {"up to 110": 9.0}}}
GROUNDS = WR | H8.frame_grounds(FRAME)


def answer(gf_ref, ff_ref):
    return {"results": [{"entry": "e1", "outcome": "measured", "quantities": [
        {"building": "B1", "storey": "gf", "expr": "12*{FR1}", "basis": "scaled (WR): stud runs x height",
         "refs": [gf_ref]},
        {"building": "B1", "storey": "ff", "expr": "9*{FR2}", "basis": "scaled (WR): stud runs x height",
         "refs": [ff_ref]}]}]}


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


def run(*answers):
    entries = {e["id"]: e for e in KS["entries"]}
    views = {i: H8.entry_view(e, NODES[e["node"]]) for i, e in entries.items()}
    hj = HC.HouseJob(KS, NODES, DIC["enums"], entries, views, "HEAD", "FRAME", "ENTRIES", {}, GROUNDS, "", [])
    m = Replay(*answers)
    ans = HC.measure_entries(m, hj, "int", list(hj.views.values()), FRAME, H8.frame_values(FRAME))
    return m, ans


def ground(*refs):
    return H.check({"quantities": [{"id": f"q{i}", "expr": "2", "refs": [r]} for i, r in enumerate(refs)]},
                   {"T03": {}}, GROUNDS)["problems"]


# ---------------------------------------------------------------- 1. the bug: the right key refused
def test_w1101_a_storey_key_grounds():
    """Old code: ['q0: cites unknown sheet WR-T02', 'q1: cites unknown sheet WR-T02']."""
    assert ground("WR-T02:gf", "WR-T02:ff") == []


def test_w1101_the_right_keys_pass_first_time_with_no_fix_turn():
    """Old code: sent back (cites unknown sheet WR-T02), then a ModelAnswerError after the fix turns."""
    m, ans = run(answer("WR-T02:gf", "WR-T02:ff"))
    assert len(m.turns) == 1
    assert ans["results"][0]["quantities"][0]["refs"] == ["WR-T02:gf"]


# ---------------------------------------------------------------- 2. a bare WR-<ref>: resolved by the storey
def test_w1101_a_bare_ref_resolves_to_the_quantitys_storey_key():
    qs = [{"storey": "gf", "refs": ["WR-T02", "FR1"]}, {"storey": "ff", "refs": ["WR-T02"]}]
    assert H8.storey_wall_refs(qs, GROUNDS) == 2
    assert [q["refs"] for q in qs] == [["WR-T02:gf", "FR1"], ["WR-T02:ff"]]


def test_w1101_a_bare_ref_in_the_call_passes_with_no_fix_turn():
    m, _ = run(answer("WR-T02", "WR-T02"))
    assert len(m.turns) == 1


def test_w1101_a_bare_ref_on_a_storey_with_no_key_is_sent_back_naming_the_keys():
    qs = [{"storey": "sf", "refs": ["WR-T02"]}]
    assert H8.storey_wall_refs(qs, GROUNDS) == 0
    assert qs[0]["refs"] == ["WR-T02"]
    assert ground("WR-T02") == ["q0: cites WR-T02, which is no key: WR-T02 is keyed by storey; cite the one for this "
                                "quantity's storey, exactly as written: WR-T02:ff, WR-T02:gf"]


def test_w1101_a_wrong_storey_key_is_sent_back_naming_the_keys_and_the_fix_stands():
    m, ans = run(answer("WR-T02:gf", "WR-T02:sf"), answer("WR-T02:gf", "WR-T02:ff"))
    assert len(m.turns) == 2
    assert "WR-T02:ff, WR-T02:gf" in m.turns[1]
    assert ans["results"][0]["quantities"][1]["refs"] == ["WR-T02:ff"]


# ---------------------------------------------------------------- 3. controls: other refs as before
def test_w1101_control_vector_runs_rooms_and_page_refs_unchanged():
    g = {"WR-T09": {"storey": "gf"}, "WR-T09/r3": {"perimeter_m": 14.2}, "SYM-T05": {"totals": {}}}
    probs = H.check({"quantities": [
        {"id": "a", "expr": "2", "refs": ["WR-T09"]}, {"id": "b", "expr": "2", "refs": ["WR-T09/r3"]},
        {"id": "c", "expr": "2", "refs": ["SYM-T05:sockets"]}, {"id": "d", "expr": "2", "refs": ["T03:d9"]},
        {"id": "e", "expr": "2", "refs": ["T99:d1"]}, {"id": "f", "expr": "2", "refs": ["WR-T77"]}]},
        {"T03": {"dimensions": [{"id": "d1"}]}}, g)["problems"]
    assert probs == ["d: T03 has no dimension d9", "e: cites unknown sheet T99", "f: cites unknown sheet WR-T77"]
    qs = [{"storey": "gf", "refs": ["WR-T09"]}]
    assert H8.storey_wall_refs(qs, g) == 0 and qs[0]["refs"] == ["WR-T09"]
