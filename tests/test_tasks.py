"""ADR 0064: a model task is a function; a failed check is fixed in the task's own session, at most twice, then
ModelAnswerError. Fakes only: no model, no firm's text."""
import json
import subprocess

import pytest

from extract import llm
from extract import tasks as T
from extract.keyset_calls import KeySetJob, find_buildings


class FakeModel:
    """Answers in turn; records every turn and the session it was in."""

    def __init__(self, answers, store=None):
        self.answers, self.turns, self.store, self.n = list(answers), [], store, 0

    def ask(self, prompt):
        self.n += 1
        sid = f"s{self.n}"
        self.turns.append(("ask", sid, prompt))
        return T.Reply(self.answers.pop(0), 0.0, 0.0, sid, prompt)

    def fix(self, reply, message):
        self.turns.append(("fix", reply.session, message))
        return T.Reply(self.answers.pop(0), 0.0, 0.0, reply.session, reply.prompt)


def parse(obj):
    return obj, ([] if isinstance(obj.get("n"), int) else ["`n` must be a whole number"])


def check(v):
    return [] if v["n"] > 0 else [f"n is {v['n']}: it must be above 0"]


def test_a_good_answer_is_one_turn():
    m = FakeModel(['{"n": 3}'])
    assert T.run_task(m, "t", "P", parse, check) == {"n": 3}
    assert [k for k, _, _ in m.turns] == ["ask"]


def test_a_failed_check_is_fixed_in_the_same_session_with_the_errors():
    m = FakeModel(['{"n": 0}', 'prose {"n": "x"}', '{"n": 2}'])
    assert T.run_task(m, "t", "P", parse, check) == {"n": 2}
    kinds = [(k, s) for k, s, _ in m.turns]
    assert kinds == [("ask", "s1"), ("fix", "s1"), ("fix", "s1")]             # one session, never a new one
    assert m.turns[1][2].startswith(T.FIX_HEAD) and "n is 0: it must be above 0" in m.turns[1][2]
    assert "`n` must be a whole number" in m.turns[2][2]


def test_still_wrong_after_two_fixes_raises_with_the_errors():
    m = FakeModel(['{"n": 0}', '{"n": -1}', '{"n": -2}', '{"n": 5}'])
    with pytest.raises(T.ModelAnswerError) as e:
        T.run_task(m, "F-900 key set: sheets1a", "P", parse, check)
    assert e.value.task == "F-900 key set: sheets1a" and e.value.errors == ["n is -2: it must be above 0"]
    assert len(m.turns) == 3                                                   # ask + 2 fixes, no fourth turn


def test_no_answer_raises_at_once():
    m = FakeModel([""])
    with pytest.raises(T.ModelAnswerError, match="no answer came"):
        T.run_task(m, "t", "P", parse, check)


def test_the_store_keeps_only_the_final_answer_and_a_hit_asks_nothing():
    rec = {}
    m = FakeModel(['{"n": 0}', '{"n": 4}'], store=T.ShaStore(rec))
    assert T.run_task(m, "t", "P", parse, check) == {"n": 4}
    assert rec == {T.ShaStore.key("P"): '{"n": 4}'}                           # the fix turn is not kept
    again = FakeModel([], store=T.ShaStore(rec))
    assert T.run_task(again, "t", "P", parse, check) == {"n": 4} and again.turns == []


def test_a_plain_call_stand_in_fixes_with_one_new_call_carrying_the_errors():
    seen = []

    def call(p):
        seen.append(p)
        return ('{"n": 0}' if len(seen) == 1 else '{"n": 1}'), 0.0, 0.0
    assert T.run_task(call, "t", "FIRST", parse, check) == {"n": 1}
    assert seen[1].startswith("FIRST\n\n" + T.FIX_STATELESS) and '"n": 0' in seen[1]


def test_claude_model_keeps_the_session_and_resumes_it_for_a_fix(monkeypatch):
    runs = []

    def run(cmd, prompt, timeout):
        runs.append((cmd, prompt))
        return subprocess.CompletedProcess(cmd, 0, json.dumps({"result": '{"n": 1}', "session_id": "abc",
                                                                "total_cost_usd": 0.1}), "")
    monkeypatch.setattr(llm.shutil, "which", lambda _: "claude")
    monkeypatch.setattr(llm.slots, "run", run)
    m = llm.claude_model("opus", 1.0, 10)
    r = m.ask("P")
    assert r.session == "abc" and "--no-session-persistence" not in runs[0][0]
    m.fix(r, "fix this")
    assert runs[1][0][-2:] == ["--resume", "abc"] and runs[1][1] == "fix this"


def test_a_typed_function_asks_again_for_an_empty_building_list(tmp_path):
    from tests.test_keyset import DIC, _scan
    from extract import keyset as K
    kj = KeySetJob(K.keyset_inputs(_scan(tmp_path)), DIC, "F-900", K.PROMPT, "fake")
    m = FakeModel(['{"buildings": []}', '{"buildings": [{"id": "B1"}, {"id": "site"}]}'])
    assert [b["id"] for b in find_buildings(m, kj)] == ["B1", "site"]
    assert "`buildings` is empty" in m.turns[1][2]
    assert [c["attempt"] for c in kj.log] == [0, 1] and {c["call"] for c in kj.log} == {"buildings"}


def test_soft_doubts_ride_the_fix_turns_but_never_fail_the_task():
    """W1.55: a doubt (soft) is sent back like an error; fixed, the task ends there; still there after the last fix,
    the answer is returned (the caller asks a question), never ModelAnswerError. A doubt is not looked at while
    an error stands."""
    def doubt(v):
        return [] if v["n"] % 2 == 0 else [f"n is {v['n']}: odd, count again"]
    m = FakeModel(['{"n": 3}', '{"n": 4}'])
    assert T.run_task(m, "t", "P", parse, check, soft=doubt) == {"n": 4}
    assert "n is 3: odd, count again" in m.turns[1][2]
    m = FakeModel(['{"n": 3}', '{"n": 5}', '{"n": 7}', '{"n": 8}'])
    assert T.run_task(m, "t", "P", parse, check, soft=doubt) == {"n": 7}
    assert len(m.turns) == 3
    m = FakeModel(['{"n": 0}', '{"n": 0}', '{"n": 0}'])
    with pytest.raises(T.ModelAnswerError) as e:
        T.run_task(m, "t", "P", parse, check, soft=doubt)
    assert e.value.errors == ["n is 0: it must be above 0"]


def test_a_stored_answer_with_doubts_only_is_a_hit():
    """A stored answer (a replay) is judged by its errors only: a doubt never makes a replay ask the model again."""
    store = T.ShaStore({})
    store.put("P", '{"n": 3}')
    m = FakeModel([], store=store)
    assert T.run_task(m, "t", "P", parse, check, soft=lambda v: ["odd"]) == {"n": 3} and m.turns == []


def test_a_reply_with_no_json_is_fixed_not_a_crash():
    """W1.62 (prompt bench, env call live): a reply with no JSON object made `judge` return two values where three
    are unpacked: the task crashed with ValueError instead of asking for a fix."""
    m = FakeModel(["I will measure the entries now.", '{"n": 2}'])
    assert T.run_task(m, "t", "P", parse, check) == {"n": 2}
    assert [k for k, _, _ in m.turns] == ["ask", "fix"] and "no JSON object" in m.turns[1][2]
