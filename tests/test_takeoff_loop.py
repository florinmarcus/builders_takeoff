"""W2.7: the take-off loop (ADR 0018) with a fake claude command. The draft is the made-up example."""
import importlib.util
import json
import os
import stat
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("takeoff_loop", ROOT / "tools" / "takeoff_loop.py")
loop = importlib.util.module_from_spec(spec)
spec.loader.exec_module(loop)

EXAMPLE = ROOT / "examples" / "rear-extension" / "review.v1.json"
SHIP = json.dumps({"verdict": "ship", "findings": []})
FINDING = {"ref": "5.1", "section": "external_walls", "problem": "Wall area misses the gable on the side elevation",
           "evidence": {"drawing": "D2", "page": 1}}
FIX_FIRST = json.dumps({"verdict": "fix_first", "findings": [FINDING]})

FAKE = r'''#!{python}
"""A fake claude: answers from a plan file, one step per call, by role. Writes the draft like a drafter would."""
import json, os, shutil, sys
args = sys.argv[1:]
prompt = args[args.index("-p") + 1]
role = "reviewer" if prompt.startswith("ROLE: reviewer") else "drafter"
plan_path = os.environ["FAKE_CLAUDE_PLAN"]
plan = json.load(open(plan_path))
calls = plan.setdefault("calls", [])
calls.append({{"role": role, "args": args}})
step = plan[role].pop(0)
json.dump(plan, open(plan_path, "w"))
text = ""
if role == "reviewer":
    text = step
else:
    draft = json.load(open({example!r}))
    if step == "nothing":
        pass
    elif step == "bad_json":
        open("review.v1.json", "w").write("{{not json")
    else:
        if step == "unsourced":       # takes a quantity straight from the finding, with no drawing
            draft["sections"][4]["lines"].append({{"ref": "5.9", "description": "Gable wall (from the reviewer)",
                "quantity": 6.5, "unit": "m2", "origin": "step1", "added_in_version": 1, "changes": [],
                "source": {{"how_measured": "reviewer said so", "basis": "dimensioned"}}}})
        if step == "fixed":           # a proper fix: cites a drawing and a page
            draft["sections"][4]["lines"][0]["quantity"] += 6.5
            draft["sections"][4]["lines"][0]["source"]["how_measured"] += " + gable 6.5 (D2 p1)"
        json.dump(draft, open("review.v1.json", "w"))
        json.dump([{{"finding": "gable", "ref": "5.1", "action": step, "why": "test"}}], open("loop.fixes.json", "w"))
print(json.dumps({{"type": "result", "result": text, "modelUsage": {{"fake-model": {{}}}}}}))
'''


@pytest.fixture
def fake(tmp_path, monkeypatch):
    exe = tmp_path / "bin" / "claude"
    exe.parent.mkdir()
    exe.write_text(FAKE.format(python=sys.executable, example=str(EXAMPLE)))
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    job = tmp_path / "job"
    job.mkdir()
    plan = tmp_path / "plan.json"
    monkeypatch.setenv("FAKE_CLAUDE_PLAN", str(plan))

    def go(drafter, reviewer, **kw):
        plan.write_text(json.dumps({"drafter": drafter, "reviewer": reviewer}))
        log = loop.run(job, claude=loop.Claude(str(exe)), say=lambda s: None, **kw)
        return log, json.loads(plan.read_text())["calls"], job
    return go


def _draft(job):
    return json.loads((job / "review.v1.json").read_text())


def test_ship_stops_early(fake):
    log, calls, job = fake(["example"], [SHIP])
    assert log["outcome"] == "ship" and len(log["rounds"]) == 1
    assert [c["role"] for c in calls] == ["drafter", "reviewer"]
    saved = json.loads((job / "loop.log.json").read_text())
    assert saved["rounds"][0]["reviewer"]["model"] == "fake-model"
    assert saved["rounds"][0]["checks"]["source"]["share_found"] is None    # the stub claims nothing
    assert "started" in saved and "finished" in saved and saved["rounds"][0]["drafter"]["seconds"] >= 0


def test_three_rounds_then_open_questions(fake):
    log, calls, job = fake(["example", "example", "example"], [FIX_FIRST] * 3)
    assert len(log["rounds"]) == 3 and [c["role"] for c in calls].count("reviewer") == 3
    assert log["outcome"].startswith("questions: 1 unresolved")
    draft = _draft(job)
    assert loop.validate(draft) == []
    q = draft["questions"][-1]
    assert q["line_ref"] == "5.1" and q["section"] == "external_walls" and q["answers"] == []
    assert "gable" in q["text"] and "D2 p1" in q["text"]
    assert log["questions_added"] == [q]


def test_never_more_than_three_rounds(fake):
    log, calls, _ = fake(["example"] * 5, [FIX_FIRST] * 5, rounds=3)
    assert len(log["rounds"]) == 3 and len([c for c in calls if c["role"] == "drafter"]) == 3


def test_fix_then_ship_logs_the_change(fake):
    log, calls, job = fake(["example", "fixed"], [FIX_FIRST, SHIP])
    assert log["outcome"] == "ship" and len(log["rounds"]) == 2
    change = [c for c in log["rounds"][1]["changes"] if c.get("field") == "quantity"]
    assert change and change[0]["ref"] == "5.1" and change[0]["now"] - change[0]["was"] == pytest.approx(6.5)
    assert log["rounds"][1]["fixes"][0]["action"] == "fixed"
    fix_prompt = calls[2]["args"][calls[2]["args"].index("-p") + 1]
    assert "gable" in fix_prompt and "Never take a quantity from a finding" in fix_prompt


@pytest.mark.parametrize("bad", ["not json at all", '{"verdict": "maybe"}', '{"verdict": "ship", "findings": "x"}',
                                 json.dumps({"verdict": "ship", "findings": [FINDING]}),
                                 json.dumps({"verdict": "ship", "findings": [{"ref": "5.1", "problem": "  "}]})])
def test_bad_reviewer_answer_fails_closed(fake, bad):
    log, _, _ = fake(["example", "example"], [bad, SHIP])
    first = log["rounds"][0]
    assert first["verdict"] == "fix_first" and "counted as fix_first" in first["reviewer"]["note"]
    assert log["outcome"] == "ship" and len(log["rounds"]) == 2


@pytest.mark.parametrize("bad,placeholder", [
    ('{"verdict": "fix_first", "findings": []}', "without naming a problem"),
    (json.dumps({"verdict": "fix_first", "findings": [{"ref": "5.1", "problem": "  "}]}), "without naming a problem"),
    ("not json at all", "not valid JSON"),
    ('{"verdict": "maybe"}', "is not ship or fix_first"),
])
def test_an_unnamed_objection_still_ends_as_a_question(fake, bad, placeholder):
    log, _, job = fake(["example"] * 3, [bad] * 3)
    assert log["outcome"] == "questions: 1 unresolved finding(s) after 3 rounds"
    texts = [q["text"] for q in _draft(job)["questions"]]
    assert any(placeholder in t and "by hand" in t for t in texts)
    assert log["rounds"][0]["reviewer"]["note"]


def test_a_finding_never_becomes_an_unsourced_quantity(fake):
    log, _, job = fake(["example", "unsourced", "unsourced"], [FIX_FIRST])
    assert [r["verdict"] for r in log["rounds"]] == ["fix_first", "fix_first", "fix_first"]
    assert any("5.9" in p for p in log["rounds"][1]["checks"]["problems"])
    draft = _draft(job)
    refs = [ln["ref"] for sec in draft["sections"] for ln in sec["lines"]]
    assert "5.9" not in refs                                        # the last good draft is kept
    assert log["restored_round"] == 1
    texts = [q["text"] for q in log["questions_added"]]
    assert any("gable" in t for t in texts) and any("failed the checks" in t for t in texts)
    assert loop.validate(draft) == []


def test_a_repeated_unsourced_line_stays_refused(fake, monkeypatch):
    """Even if the schema check missed it, the baseline is the last good draft: repeating a bad line in round 3
    does not make it look unchanged."""
    monkeypatch.setattr(loop, "validate", lambda draft: [])
    log, calls, job = fake(["example", "unsourced", "unsourced"], [FIX_FIRST])
    assert [r["verdict"] for r in log["rounds"]] == ["fix_first", "fix_first", "fix_first"]
    assert any("5.9" in p for p in log["rounds"][2]["checks"]["problems"])
    assert [c["role"] for c in calls].count("reviewer") == 1
    refs = [ln["ref"] for sec in _draft(job)["sections"] for ln in sec["lines"]]
    assert "5.9" not in refs and log["restored_round"] == 1


def test_ship_with_only_blank_findings_is_fix_first():
    verdict, findings, note = loop.parse_review(json.dumps({"verdict": "ship", "findings": [{"problem": " "}]}))
    assert verdict == "fix_first" and "ship but listed findings" in note
    assert findings and "by hand" in findings[0]["problem"]


def test_unsourced_changes_unit():
    before = json.loads(EXAMPLE.read_text())
    after = json.loads(EXAMPLE.read_text())
    assert loop.unsourced_changes(before, after) == []
    after["sections"][4]["lines"][0]["quantity"] = 99
    del after["sections"][4]["lines"][0]["source"]["page"]
    after["sections"][6]["lines"][0]["source"]["basis"] = "builder"
    probs = loop.unsourced_changes(before, after)
    assert any("5.1" in p and "no drawing" in p for p in probs)
    assert any("basis 'builder'" in p for p in probs)


def test_single_pass(fake):
    log, calls, _ = fake(["example"], [], single_pass=True)
    assert log["outcome"] == "single_pass" and [c["role"] for c in calls] == ["drafter"]
    assert log["max_rounds"] == 1 and log["single_pass"] is True


def test_no_draft_at_all_fails(fake):
    log, _, job = fake(["nothing", "bad_json", "nothing"], [])
    assert log["outcome"].startswith("failed") and not (job / "review.v1.json").read_text().startswith("{\n")


def test_source_check_not_found_blocks_ship(fake, tmp_path):
    def check(review, job_dir):                                     # W1.16's shape
        return {"lines": [{"ref": "5.1", "status": "not found", "figures": ["4.00"], "labels": [], "found_items": []}],
                "counts": {"found": 0, "not found": 1, "no text": 0, "no figure": 0}, "n": 1, "share_found": 0.0}
    log, _, _ = fake(["example", "example"], [SHIP, SHIP], rounds=2, check_sources=check)
    assert log["rounds"][0]["verdict"] == "fix_first"
    assert log["rounds"][0]["checks"]["source"]["not_found_refs"] == ["5.1"]
    assert log["outcome"].startswith("questions")


def test_reviewer_can_only_read(fake):
    _, calls, _ = fake(["example"], [SHIP])
    drafter, reviewer = calls[0]["args"], calls[1]["args"]
    assert "--plugin-dir" in drafter and "acceptEdits" in drafter
    allowed = reviewer[reviewer.index("--allowedTools") + 1]
    assert allowed == "Read,Glob,Grep" and "Write" in reviewer[reviewer.index("--disallowedTools") + 1]
    prompt = reviewer[reviewer.index("-p") + 1]
    assert prompt.startswith("ROLE: reviewer") and "reviewer" in loop.REVIEWER.name
    assert "loop.fixes" not in prompt                                # no drafter reasoning goes to the reviewer


def test_stub_source_check_never_claims_found():
    out = loop._stub_source_check(json.loads(EXAMPLE.read_text()), ROOT)
    assert out["counts"]["found"] == 0 and out["n"] == 0 and out["share_found"] is None
    assert {ln["status"] for ln in out["lines"]} == {"unchecked"}
    assert set(out) >= {"lines", "counts", "n", "share_found"}                # W1.16's keys


def test_cli_refuses_more_than_three_rounds(tmp_path):
    with pytest.raises(SystemExit):
        loop.main([str(tmp_path), "--rounds", "4"])


def test_prompts_are_versioned_files():
    assert loop.REVIEWER.name == "reviewer.v1.md" and loop.DRAFTER_FIX.name == "drafter-fix.v1.md"
    for p in (loop.REVIEWER, loop.DRAFTER_FIX):
        text = p.read_text()
        assert "No prices" in text or "no prices" in text.lower()
        assert "not a source" in text
