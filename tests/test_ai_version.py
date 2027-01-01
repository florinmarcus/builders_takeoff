"""W1.481: the reading of a floor asks one full version of the AI, and says which one answered (design: architecture/design/model-calls.md, "One version")."""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from bim.reader.floor import ask as a

ROOT = Path(__file__).resolve().parents[1]
FAMILY = re.compile(r"[\"'](?:opus|sonnet|haiku|fable)[\"']")
OTHER = "claude-made-up"


def test_no_step_holds_a_family_name_and_all_take_the_one_constant():
    files = [p for p in (*(ROOT / "bim").rglob("*.py"), *(p for of in ("w1228", "w1232", "w1268", "w1272", "w1332", "w1451") for p in (ROOT / "proto" / of).glob("*.py")))]
    assert [str(p.relative_to(ROOT)) for p in files if FAMILY.search(p.read_text(encoding="utf-8"))] == []
    takes = [p for p in files if 'add_argument("--model"' in p.read_text(encoding="utf-8")]
    assert len(takes) == 10 and [p.name for p in takes if 'type=exact, default=AI)' not in p.read_text(encoding="utf-8")] == ["run.py"]
    assert 'add_argument("--model", type=exact, ' in (ROOT / "proto/w1451/run.py").read_text(encoding="utf-8")                              # with none given, each step asks its own: the one constant
    assert a.exact(a.AI) == a.AI and sum(a.AI in p.read_text(encoding="utf-8") for p in files) == 1


def test_one_file_of_the_product_starts_the_ai_and_all_that_ask_through_it_ask_the_one_version():
    """A new caller fails here until somebody says how it asks. The scorers, the review and two old prototypes start it by themselves, and are none of the product.
    `evals/keep.py` asks nothing of its own: it writes each question of a run down and hands it over as it came, with the version that the run asks for.
    `evals/replay.py` asks nobody: it puts a stand-in of that name in its place, which gives the saved answers.
    `evals/two_runs.py` starts nothing: it reads in a kept run's record which version of the program answered."""
    code = {p.relative_to(ROOT).as_posix(): p.read_text(encoding="utf-8") for of in ("ai", "bim", "evals", "proto", "takeoff", "tools") for p in (ROOT / of).rglob("*.py")}
    assert {p for p, s in code.items() if re.search(r"""["']claude(?:\.exe|\.cmd)?["']""", s)} == {
        "bim/reader/floor/ask.py", "ai/llm.py", "evals/judge.py", "evals/run.py", "evals/keep.py", "evals/replay.py", "evals/two_runs.py", "tools/review.py", "proto/w1254/list_widths.py", "proto/w1294/match.py"}
    ask = {p for p, s in code.items() if re.search(r"^from bim\.reader\.floor(?:\.ask)? import .*\bask\b", s, re.MULTILINE)}
    assert {"bim/run/ask_job.py", "proto/w1232/doors.py", "proto/w1332/heights.py"} <= ask
    assert {p for p in ask if not re.search(r"^from bim\.reader\.floor\.ask import .*\bAI\b", code[p], re.MULTILINE)} == {"proto/w1232/near_look.py"}          # part of doors.py, which hands it its own


@pytest.mark.parametrize("name", ["opus", "sonnet", "claude", "claude-opus", ""])
def test_a_family_name_given_by_hand_is_refused_with_the_reason(name):
    with pytest.raises(argparse.ArgumentTypeError, match="no full version"):
        a.exact(name)
    r = subprocess.run([sys.executable, str(ROOT / "proto/w1232/trace_walls.py"), "nowhere", "--model", name], capture_output=True, text=True, check=False)
    assert r.returncode and "no full version" in r.stderr.splitlines()[-1]


def answers(monkeypatch, *versions):
    """The call, with made-up answers by these versions in turn; None: it names none."""
    left = list(versions)

    def run(cmd, **_):
        v = left.pop(0)
        return subprocess.CompletedProcess(cmd, 0, json.dumps({"result": '{"ok": 1}', **({"modelUsage": {x: {} for x in v.split("+")}} if v else {})}), "")
    monkeypatch.setattr(a.subprocess, "run", run)
    return left


def test_the_record_holds_the_version_asked_for_and_the_one_that_answered(tmp_path, monkeypatch):
    answers(monkeypatch, a.AI, a.AI)
    (tmp_path / "steps.json").write_text("{}")
    (tmp_path / "run" / "again").mkdir(parents=True)
    a.ask(tmp_path / "run", "p", a.AI, "trace", lambda _: None)
    a.ask(tmp_path / "run" / "again", "p", a.AI, "look", lambda _: None)
    assert json.loads((tmp_path / "ai.json").read_text()) == {"asked_for": a.AI, "answered_by": {"run/trace": a.AI, "run/again/look": a.AI}}


def test_a_run_stopped_while_it_writes_the_record_leaves_the_old_one_whole(tmp_path, monkeypatch):
    answers(monkeypatch, a.AI, a.AI)
    a.ask(tmp_path, "p", a.AI, "trace", lambda _: None)
    was = (tmp_path / "ai.json").read_text()

    def stopped(self, words, **_):
        with self.open("w") as f:
            f.write(words[:9])
        raise KeyboardInterrupt
    with monkeypatch.context() as m, pytest.raises(KeyboardInterrupt):
        m.setattr(Path, "write_text", stopped)
        a._record(tmp_path, tmp_path / "names", a.AI, [a.AI])
    assert (tmp_path / "ai.json").read_text() == was


@pytest.mark.parametrize(("by", "why"), [(OTHER, OTHER), (f"{a.AI}+{OTHER}", OTHER), (None, "does not say which version")])
def test_an_answer_by_another_version_or_by_none_named_is_refused_and_nothing_is_recorded(tmp_path, monkeypatch, by, why):
    answers(monkeypatch, by, by)
    with pytest.raises(SystemExit) as e:
        a.ask(tmp_path, "p", a.AI, "trace", lambda _: None)
    assert why in str(e.value) and a.AI in str(e.value) and not (tmp_path / "ai.json").exists() and not (tmp_path / "trace.json").exists()
    answers(monkeypatch, a.AI)                                                   # and it goes on once the right one answers
    assert a.ask(tmp_path, "p", a.AI, "trace", lambda _: None) == {"ok": 1}


@pytest.mark.parametrize("recorded", [True, False])
def test_a_reading_begun_by_one_version_does_not_go_on_by_another(tmp_path, monkeypatch, recorded):
    left = answers(monkeypatch, OTHER, a.AI)
    a.ask(tmp_path, "p", OTHER, "trace", lambda _: None)
    if not recorded:                                                             # a reading begun before there was a record: its raw answers say it
        (tmp_path / "ai.json").unlink()
    with pytest.raises(SystemExit, match="begun by claude-made-up") as e:
        a.ask(tmp_path, "p", a.AI, "names", lambda _: None)
    assert a.AI in str(e.value) and len(left) == 1                               # nothing was asked


def test_a_drawn_floor_has_its_record_and_another_version_stops_it_and_the_draft_says_why(tmp_path):
    pytest.importorskip("pymupdf")
    from tests.run_house import Job, asked
    (tmp_path / "a").mkdir()
    job = Job(tmp_path / "a")
    job.go()
    job.sheets()
    job.go()
    record, = (json.loads(p.read_text()) for p in job.run.rglob("ai.json"))
    assert record["asked_for"] == a.AI and set(record["answered_by"].values()) == {a.AI} and {"run/trace", "run/name_words", "run/doors/words"} <= set(record["answered_by"])
    assert len(record["answered_by"]) == len(asked(job.ai))                       # every question that was asked
    (tmp_path / "b").mkdir()
    job = Job(tmp_path / "b")
    said = job.ai / "said.json"
    said.write_text(json.dumps({**json.loads(said.read_text()), "version": OTHER}))
    job.go()
    job.sheets()
    out = job.go("--no-answer")
    told = " ".join(json.loads(x)["why"] for p in job.run.rglob("status.jsonl") for x in p.read_text().splitlines() if json.loads(x).get("why"))
    assert f"answered by {OTHER}, and {a.AI} was asked for" in told and "Traceback" not in out


def test_a_floor_half_read_before_there_was_a_record_goes_on_and_by_another_version_only_stops_with_its_reason(tmp_path):
    pytest.importorskip("pymupdf")
    from tests.run_house import Job
    job, name = Job(tmp_path), "Ground floor"
    said = job.ai / "said.json"
    was = json.loads(said.read_text())
    said.write_text(json.dumps({**was, "fails": {name: ["doors"]}}))
    job.go()
    job.sheets()
    job.go()
    for p in job.run.rglob("ai.json"):                        # as a run of yesterday left it
        p.unlink()
    said.write_text(json.dumps(was))
    calls = len(job.asked)
    told = job.go("--read-again", name, "--model", "claude-made-0")
    (log,) = job.run.rglob("steps.json")
    assert f"begun by {a.AI}, and claude-made-0 is asked for now" in told + (job.run / "status.jsonl").read_text() and len(job.asked) == calls
    done = json.loads(log.read_text())["done"]
    job.go("--read-again", name)
    got = json.loads(log.read_text())
    assert got["failed"] == "" and got["done"][:len(done)] == done and len(got["done"]) > len(done)                  # nothing read is read again
    record, = (json.loads(p.read_text()) for p in job.run.rglob("ai.json"))
    assert record["asked_for"] == a.AI and "run/doors/words" in record["answered_by"]


def test_what_the_job_is_answered_by_another_version_offers_nothing_and_says_why(tmp_path):
    from tests.test_run_job import SAYS, drawn, first
    job = drawn(tmp_path, SAYS["new"])
    said = job.ai / "said.json"
    said.write_text(json.dumps({**json.loads(said.read_text()), "version": OTHER}))
    got = first(job)
    assert got["found"]["kind"] is None and got["says"] == ["put right"] and f"answered by {OTHER}, and {a.AI} was asked for" in job.said
    raws = [json.loads(p.read_text()) for p in (job.run / "job").glob("*/look_*_raw.json")]
    assert len(raws) == 2 and all(x["by"]["model"] == a.AI and [y["answered_by"] for y in x["answers"]] == [[OTHER], [OTHER]] for x in raws)


@pytest.mark.parametrize("answered", [True, False])
def test_what_the_job_is_kept_under_a_family_name_stands_once_a_person_answered_and_is_asked_afresh_before(tmp_path, answered):
    """Such an answer does not say which version gave it. A person's own is never asked for twice."""
    from tests.test_run_job import SAYS, drawn, first
    job = drawn(tmp_path, SAYS["new"])
    was = first(job)
    for p in (job.run / "job").glob("*/look_*.json"):
        x = json.loads(p.read_text())
        p.write_text(json.dumps({**x, "by": {**x["by"], "model": "a family name"}}))
    if answered:
        job.what_job(says="yes")
        job.go()
        assert job.code == 0 and len(job.asked) == 2 and (job.run / "gate1").exists()
    else:
        assert first(job) == was and len(job.asked) == 4
