"""W2.7: the take-off loop (ADR 0018) with a fake claude command. The draft is the made-up example."""
import json
import stat
import subprocess
import sys
from pathlib import Path

import pytest

import takeoff.loop_w27 as loop

ROOT = Path(__file__).resolve().parents[1]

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
print(json.dumps({{"type": "result", "result": text, "modelUsage": {{"fake-model": {{}}}}, "total_cost_usd": 0.25}}))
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
    real_run = subprocess.run

    def run(args, *a, **k):            # Windows runs no #! script (P117): start the fake through python itself
        if args and args[0] == str(exe):
            args = [sys.executable, *args]
        return real_run(args, *a, **k)
    monkeypatch.setattr(loop.subprocess, "run", run)

    def go(drafter, reviewer, **kw):
        plan.write_text(json.dumps({"drafter": drafter, "reviewer": reviewer}))
        log = loop.run(job, claude=loop.Claude(str(exe)), say=lambda s: None, **kw)
        return log, json.loads(plan.read_text())["calls"], job
    return go


def _draft(job):
    return json.loads((job / "review.v1.json").read_text())


def test_ship_stops_early(fake):
    log, calls, job = fake(["example"], [SHIP])
    assert log["outcome"] == "ship" and len(log["round_log"]) == 1
    assert [c["role"] for c in calls] == ["drafter", "reviewer"]
    saved = json.loads((job / "loop.log.json").read_text())
    assert saved["round_log"][0]["reviewer"]["model"] == "fake-model"
    assert saved["round_log"][0]["checks"]["source"]["share"] is None          # the stub claims nothing
    assert (saved["rounds"], saved["verdict"], saved["cost_usd"]) == (1, "ship", 0.5)   # the evals runner's contract
    assert isinstance(saved["seconds"], float)
    assert "started" in saved and "finished" in saved and saved["round_log"][0]["drafter"]["seconds"] >= 0


def test_three_rounds_then_open_questions(fake):
    log, calls, job = fake(["example", "example", "example"], [FIX_FIRST] * 3)
    assert len(log["round_log"]) == 3 and [c["role"] for c in calls].count("reviewer") == 3
    assert log["outcome"].startswith("questions: 1 unresolved")
    draft = _draft(job)
    assert loop.validate(draft) == []
    q = draft["questions"][-1]
    assert q["line_ref"] == "5.1" and q["section"] == "external_walls" and q["answers"] == []
    assert "gable" in q["text"] and "D2 p1" in q["text"]
    assert log["questions_added"] == [q]


def test_never_more_than_three_rounds(fake):
    log, calls, _ = fake(["example"] * 5, [FIX_FIRST] * 5, rounds=3)
    assert len(log["round_log"]) == 3 and len([c for c in calls if c["role"] == "drafter"]) == 3


def test_fix_then_ship_logs_the_change(fake):
    log, calls, job = fake(["example", "fixed"], [FIX_FIRST, SHIP])
    assert log["outcome"] == "ship" and len(log["round_log"]) == 2
    change = [c for c in log["round_log"][1]["changes"] if c.get("field") == "quantity"]
    assert change and change[0]["ref"] == "5.1" and change[0]["now"] - change[0]["was"] == pytest.approx(6.5)
    assert log["round_log"][1]["fixes"][0]["action"] == "fixed"
    fix_prompt = calls[2]["args"][calls[2]["args"].index("-p") + 1]
    assert "gable" in fix_prompt and "Never take a quantity from a finding" in fix_prompt


@pytest.mark.parametrize("bad", ["not json at all", '{"verdict": "maybe"}', '{"verdict": "ship", "findings": "x"}',
                                 json.dumps({"verdict": "ship", "findings": [FINDING]}),
                                 json.dumps({"verdict": "ship", "findings": [{"ref": "5.1", "problem": "  "}]})])
def test_bad_reviewer_answer_fails_closed(fake, bad):
    log, _, _ = fake(["example", "example"], [bad, SHIP])
    first = log["round_log"][0]
    assert first["verdict"] == "fix_first" and "counted as fix_first" in first["reviewer"]["note"]
    assert log["outcome"] == "ship" and len(log["round_log"]) == 2


@pytest.mark.parametrize("bad,placeholder", [
    ('{"verdict": "fix_first", "findings": []}', "without naming a problem"),
    (json.dumps({"verdict": "fix_first", "findings": [{"ref": "5.1", "problem": "  "}]}), "without naming a problem"),
    ("not json at all", "not valid JSON"),
    ('{"verdict": "maybe"}', "is not ship or fix_first"),
])
def test_an_unnamed_objection_still_ends_as_a_question(fake, bad, placeholder):
    log, _, job = fake(["example"] * 3, [bad] * 3)
    assert log["outcome"] == "questions: 1 unresolved finding(s) after 3 round(s)"
    texts = [q["text"] for q in _draft(job)["questions"]]
    assert any(placeholder in t and "by hand" in t for t in texts)
    assert log["round_log"][0]["reviewer"]["note"]


def test_a_finding_never_becomes_an_unsourced_quantity(fake):
    log, _, job = fake(["example", "unsourced", "unsourced"], [FIX_FIRST])
    assert [r["verdict"] for r in log["round_log"]] == ["fix_first", "fix_first", "fix_first"]
    assert any("5.9" in p for p in log["round_log"][1]["checks"]["problems"])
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
    assert [r["verdict"] for r in log["round_log"]] == ["fix_first", "fix_first", "fix_first"]
    assert any("5.9" in p for p in log["round_log"][2]["checks"]["problems"])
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
    assert log["outcome"] == "ship" and log["verdict"] == "ship" and [c["role"] for c in calls] == ["drafter"]
    assert log["max_rounds"] == 1 and log["single_pass"] is True and log["rounds"] == 1
    assert log["round_log"][0]["reviewer"] == "skipped: single pass"


def test_budget_stops_the_loop_and_leaves_questions(fake):
    log, calls, job = fake(["example"] * 3, [FIX_FIRST] * 3, max_budget_usd=0.6)
    assert [c["role"] for c in calls] == ["drafter", "reviewer", "drafter"]          # 0.25 each: 0.75 > 0.6
    assert log["stopped"] == "budget" and log["verdict"] == "fix_first" and log["cost_usd"] == 0.75
    assert log["outcome"].startswith("questions") and "budget" in log["outcome"]
    assert any("budget ran out" in q["text"] for q in _draft(job)["questions"])
    budgets = [c["args"][c["args"].index("--max-budget-usd") + 1] for c in calls]
    assert budgets == ["0.60", "0.35", "0.10"]                                       # what is left, per call


def test_the_evals_runner_contract(fake):
    log, _, job = fake(["example"] * 3, [FIX_FIRST] * 3)
    saved = json.loads((job / "loop.log.json").read_text())
    assert saved["rounds"] == 3 and saved["verdict"] == "fix_first" and saved["cost_usd"] == 1.5
    assert isinstance(saved["rounds"], int) and isinstance(saved["cost_usd"], float)
    assert loop.finished(saved)                                                       # exit 0: round 3 with questions


def test_python_m_takeoff_loop_runs():
    out = subprocess.run([sys.executable, "-m", "takeoff.loop", "--help"], capture_output=True, text=True, cwd=ROOT)
    assert out.returncode == 0 and "--max-budget-usd" in out.stdout and "--single-pass" in out.stdout


def test_no_draft_at_all_fails(fake):
    log, _, job = fake(["nothing", "bad_json", "nothing"], [])
    assert log["outcome"].startswith("failed") and not (job / "review.v1.json").read_text().startswith("{\n")


def test_source_check_not_found_blocks_ship(fake, tmp_path):
    def check(review, job_dir):                                     # W1.16's final shape (e41e520)
        return {"lines": [{"ref": "5.1", "drawing": "D1", "page": 1, "also": [{"drawing": "D2", "page": 1}],
                           "items": [{"item": "4.00", "kind": "figure", "found": True},
                                     {"item": "2.45", "kind": "figure", "found": False}],
                           "status": "not_found", "why": "1 of 2 cited items on the cited pages"}],
                "cited": 1, "found": 0, "not_found": 1, "no_text": 0, "no_figure": 0, "not_cited": 0, "share": 0.0}
    log, calls, _ = fake(["example", "example"], [SHIP, SHIP], rounds=2, check_sources=check)
    assert log["round_log"][0]["verdict"] == "fix_first"
    assert log["round_log"][0]["checks"]["source"]["not_found_refs"] == ["5.1"]
    assert log["round_log"][0]["checks"]["source"]["share"] == 0.0
    fix = calls[2]["args"][calls[2]["args"].index("-p") + 1]
    assert "2.45 not found on the cited page(s) D1 p1, D2 p1" in fix and "4.00 not found" not in fix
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


def test_no_mcp_servers_and_no_web_for_either_call(fake):
    """The job folder holds firm drawings: no connector (Gmail, Drive) and no web fetch may be reachable."""
    _, calls, _ = fake(["example"], [SHIP])
    for c in calls:
        args = c["args"]
        assert "--strict-mcp-config" in args and "--mcp-config" not in args
        blocked = args[args.index("--disallowedTools") + 1].split(",")
        assert {"WebFetch", "WebSearch"} <= set(blocked), c["role"]
        allowed = args[args.index("--allowedTools") + 1]
        assert "Web" not in allowed and "mcp__" not in allowed
    reviewer = calls[1]["args"]
    assert set(reviewer[reviewer.index("--disallowedTools") + 1].split(",")) >= {"Write", "Edit", "Bash"}


def test_stub_source_check_never_claims_found():
    out = loop._stub_source_check(json.loads(EXAMPLE.read_text()), ROOT)
    assert out["found"] == 0 and out["share"] is None
    assert {ln["status"] for ln in out["lines"]} == {"unchecked"}
    assert set(out) >= set(loop.SOURCE_COUNTS) | {"lines"}                    # W1.16's keys


def test_cli_refuses_more_than_three_rounds(tmp_path):
    with pytest.raises(SystemExit):
        loop.main([str(tmp_path), "--rounds", "4"])


def test_prompts_are_versioned_files():
    assert loop.REVIEWER.name == "reviewer-w27.v1.md" and loop.DRAFTER_FIX.name == "drafter-fix.v1.md"
    for p in (loop.REVIEWER, loop.DRAFTER_FIX):
        text = p.read_text()
        assert "No prices" in text or "no prices" in text.lower()
        assert "not a source" in text
