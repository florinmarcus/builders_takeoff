"""Line check bench (W1.57, ADR 0079): synthetic lines with a known class, the recorded live answers replayed.
No model, no firm data. Re-record: python -m evals.drawn_bench --prompt ... --live --record tests/fixtures/..."""
import json
from pathlib import Path

import pytest

from evals import drawn_bench as B
from evals import judge as J

FIX = Path(__file__).parent / "fixtures" / "drawn-bench"
PROMPTS = Path(B.__file__).with_name("prompts")


def replay(version: str):
    head = (PROMPTS / f"drawn_tag.{version}.md").read_text(encoding="utf-8")
    call = B.replay_call(json.loads((FIX / f"{version}.json").read_text(encoding="utf-8")))
    return B.run(head, call, B.load())


def test_the_bench_is_big_enough_and_has_each_class():
    lines = [ln for j in B.load() for ln in j["lines"]]
    assert len(lines) >= 20 and len({ln["ref"] for ln in lines}) == len(lines)
    assert {ln["expected"] for ln in lines} == set(B.CLASSES)
    assert all(B.pages(j) for j in B.load())                        # the T-L2 scan is found in the tech golden


def test_v2_keeps_every_implied_line_and_drops_every_not_shown_line():
    rows = replay("v2")
    v = B.verdict(rows)
    assert v["pass"] and not v["not_shown_kept"] and not v["implied_removed"]
    t = B.confusion(rows)
    assert t["not_shown"]["not_shown"] == sum(t["not_shown"].values())
    assert all(r["got"] for r in rows)


def test_v1_loses_implied_lines_the_rule_keeps():
    v = B.verdict(replay("v1"))
    assert not v["pass"] and len(v["implied_removed"]) > 1 and not v["not_shown_kept"]


def test_a_prompt_with_no_record_is_refused_not_guessed():
    call = B.replay_call({})
    with pytest.raises(J.JudgeError):
        call("anything")


def test_table_lists_every_miss():
    rows = [{"job": "T", "ref": "X1", "line": "a", "expected": "implied", "got": "not_shown", "page": None,
             "what": None},
            {"job": "T", "ref": "X2", "line": "b", "expected": "not_shown", "got": "not_shown", "page": None,
             "what": None}]
    out = B.table(rows)
    assert "T X1: expected implied, got not_shown" in out and "X2" not in out.split("Misses:")[1].split("Pass")[0]
    assert B.verdict(rows)["pass"]                                   # one implied removed is allowed
