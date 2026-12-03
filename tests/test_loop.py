"""The take-off loop (W2.7, ADR 0018) with a fake claude: no model, no cost.

The fake reads a scenario (one entry per call, in order) and records each call (role, folder, files, flags).
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from takeoff import loop
from takeoff.review import validate

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "rear-extension" / "review.v1.json"

FAKE = r'''
import json, os, shutil, sys
from pathlib import Path
scen = Path(os.environ["FAKE_CLAUDE_SCENARIO"])
data = json.loads(scen.read_text())
n = data.get("next", 0)
data["next"] = n + 1
scen.write_text(json.dumps(data))
spec = data["calls"][n] if n < len(data["calls"]) else {"role": "none"}
role = "drafter" if "--plugin-dir" in sys.argv else "reviewer"
here = Path.cwd()
with open(data["record"], "a") as rec:
    rec.write(json.dumps({"role": role, "want": spec["role"], "cwd": str(here), "files": sorted(os.listdir(here)),
                          "argv": sys.argv[1:], "findings": json.loads((here / "loop.findings.json").read_text())
                          if (here / "loop.findings.json").exists() else None}) + "\n")
if spec["role"] != role:
    print(json.dumps({"is_error": True, "subtype": "wrong role", "total_cost_usd": 0}))
    sys.exit(3)
if role == "drafter":
    act = spec.get("write", "good")
    f = here / "review.v1.json"
    if act == "good" and not f.exists():
        shutil.copy(data["example"], f)
    elif act == "bad_json":
        f.write_text("{not json")
    elif act == "invalid":
        doc = json.loads(Path(data["example"]).read_text())
        doc["sections"] = doc["sections"][:3]
        f.write_text(json.dumps(doc))
    elif act == "delete":
        f.unlink()
    elif act == "mutate":
        doc = json.loads((f if f.exists() else Path(data["example"])).read_text())
        for s in doc["sections"]:
            for ln in s["lines"]:
                if ln["ref"] == spec["ref"]:
                    ln["quantity"] = spec["quantity"]
                    if "how" in spec:
                        ln["source"]["how_measured"] = spec["how"]
        f.write_text(json.dumps(doc))
    if "fixes" in spec:
        (here / "loop.fixes.json").write_text(json.dumps(spec["fixes"]))
    print(json.dumps({"result": "done", "total_cost_usd": spec.get("cost", 0.10),
                      "modelUsage": {"fake-model": {}}}))
else:
    print(json.dumps({"result": spec.get("reply", ""), "total_cost_usd": spec.get("cost", 0.05),
                      "modelUsage": {"fake-model": {}}}))
    sys.exit(spec.get("exit", 0))
'''

SHIP = json.dumps({"verdict": "ship", "findings": []})


def finding(where="5.1", what="The wall length on the plan is 9.0 m, not 8.0 m.", drawing="D1", page=1):
    return {"where": where, "kind": "misread", "what": what,
            "evidence": {"drawing": drawing, "page": page, "note": "dimension 9000"}}


def fix_first(*fs):
    return json.dumps({"verdict": "fix_first", "findings": list(fs) or [finding()]})


@pytest.fixture
def setup(tmp_path, monkeypatch):
    """(job folder, run(calls, **kw) -> (log, records))."""
    job = tmp_path / "F-001" / "loop"
    job.mkdir(parents=True)
    (job / "EX-101.pdf").write_bytes(b"%PDF-1.4 not a real drawing")
    fake = tmp_path / "fake_claude.py"
    fake.write_text(FAKE)
    scen, rec = tmp_path / "scenario.json", tmp_path / "calls.jsonl"
    monkeypatch.setenv("FAKE_CLAUDE_SCENARIO", str(scen))
    nrm = tmp_path / "nrm"                                   # a stand-in for the NRM 1 extraction (ADR 0021)
    nrm.mkdir()
    for f in loop.METHOD_FILES:
        (nrm / f).write_text("stand-in")
    monkeypatch.setenv("BT_NRM_DIR", str(nrm))

    def go(calls, **kw):
        scen.write_text(json.dumps({"calls": calls, "record": str(rec), "example": str(EXAMPLE)}))
        rec.write_text("")
        log = loop.run(job, claude=[sys.executable, str(fake)], **kw)
        records = [json.loads(x) for x in rec.read_text().splitlines()]
        assert all(r["role"] == r["want"] for r in records), records
        return log, records
    go.fake, go.scen, go.rec = fake, scen, rec
    return job, go


def saved(job: Path) -> dict:
    return json.loads((job / "review.v1.json").read_text(encoding="utf-8"))


def test_ship_in_round_one_stops_early(setup):
    job, go = setup
    log, calls = go([{"role": "drafter"}, {"role": "reviewer", "reply": SHIP}])
    assert [c["role"] for c in calls] == ["drafter", "reviewer"]
    assert (log["rounds"], log["verdict"], log["stopped"], log["ok"]) == (1, "ship", "ship", True)
    assert log["cost_usd"] == pytest.approx(0.15) and log["questions_added"] == []
    assert not validate(saved(job)) and (job / "review.md").exists() and (job / "review.csv").exists()
    on_disk = json.loads((job / "loop.log.json").read_text())
    assert {"rounds", "verdict", "cost_usd", "seconds"} <= set(on_disk)
    assert on_disk["round_log"][0]["drafter"]["model"] == ["fake-model"]


def test_rounds_stop_at_three_and_open_findings_become_questions(setup):
    job, go = setup
    before = len(json.loads(EXAMPLE.read_text())["questions"])
    calls = [{"role": "drafter"}, {"role": "reviewer", "reply": fix_first()}] + \
        [{"role": "drafter", "write": "keep"}, {"role": "reviewer", "reply": fix_first()}] * 2 + \
        [{"role": "drafter"}, {"role": "reviewer", "reply": SHIP}]          # a 4th round must never run
    log, rec = go(calls)
    assert len(rec) == 6 and log["rounds"] == 3
    assert (log["verdict"], log["stopped"], log["ok"]) == ("fix_first", "max_rounds", True)
    doc = saved(job)
    assert len(doc["questions"]) == before + 1 and log["questions_added"] == ["Q7"]
    q = doc["questions"][-1]
    assert q["line_ref"] == "5.1" and q["section"] == "external_walls" and "D1 page 1" in q["text"]
    assert not validate(doc)
    assert json.loads(EXAMPLE.read_text())["sections"] == doc["sections"]       # no quantity changed


def test_the_reviewer_sees_only_drawings_and_the_draft(setup):
    job, go = setup
    _, rec = go([{"role": "drafter"}, {"role": "reviewer", "reply": SHIP}])
    rv = rec[1]
    assert rv["files"] == ["EX-101.pdf", "method", "review.v1.json"] and Path(rv["cwd"]) != job
    assert "method/nrm1-v2-index.tsv" in rv["argv"][-1] and "method/nrm1-v2-index.tsv" in rec[0]["argv"][-1]
    assert "method/nrm1-map.v1.json" in rv["argv"][-1] and "method/nrm1-map.v1.json" in rec[0]["argv"][-1]
    assert "method/nrm1-rules.v1.json" in rv["argv"][-1] and "method/nrm1-rules.v1.json" in rec[0]["argv"][-1]
    assert "method" in rec[0]["files"] and sorted(p.name for p in (job / "method").iterdir()) ==         sorted(loop.METHOD_FILES + (loop.METHOD_MAP.name, loop.METHOD_RULES.name))
    assert "Write,Edit,NotebookEdit,WebFetch,WebSearch" in rv["argv"] and "--strict-mcp-config" in rv["argv"]
    assert "--plugin-dir" not in rv["argv"]
    dr = rec[0]["argv"]
    assert "--strict-mcp-config" in dr and "WebFetch,WebSearch" in dr and Path(rec[0]["cwd"]) == job


def test_spec_pdfs_reach_the_reviewer(setup):
    """ADR 0024: specifications are PDFs in the job folder too; the reviewer gets them beside the drawings."""
    job, go = setup
    (job / "SPEC-01.pdf").write_bytes(b"%PDF-1.4 not a real specification")
    _, rec = go([{"role": "drafter"}, {"role": "reviewer", "reply": SHIP}])
    assert rec[1]["files"] == ["EX-101.pdf", "SPEC-01.pdf", "method", "review.v1.json"]
    assert "specifications are the PDF files" in rec[1]["argv"][-1]
    assert "specifications are the PDF files" in rec[0]["argv"][-1]


def test_reviewer_v3_checks_the_spec():
    """ADR 0024: rubric v3 adds kind spec; v2 is kept. A spec finding cites the spec and becomes a question."""
    assert loop.REVIEWER_RUBRIC == "reviewer.v3.md" and (loop.PROMPTS / "reviewer.v2.md").exists()
    rubric = loop.reviewer_prompt()
    assert "`spec`" in rubric and "Not as specified" in rubric and "Not measured to the method" in rubric
    assert "kind `spec`" in loop.fixer_prompt("F-001", 2, 3)
    r = loop.parse_reviewer(json.dumps({"verdict": "fix_first", "findings": [
        {"where": "5.1", "kind": "spec", "what": "The spec asks for 140 mm block.",
         "evidence": {"spec": "S1", "page": 3, "note": "clause F10/120"}}]}), 1)
    assert r["note"] == "" and r["findings"][0]["kind"] == "spec" and r["findings"][0]["evidence"]["spec"] == "S1"
    doc = json.loads(EXAMPLE.read_text())
    [qid] = loop.findings_to_questions(doc, r["findings"], "reviewer round 1")
    assert "(see S1 page 3)" in doc["questions"][-1]["text"] and qid == doc["questions"][-1]["id"]


def test_bad_reviewer_json_fails_closed(setup):
    job, go = setup
    log, rec = go([{"role": "drafter"}, {"role": "reviewer", "reply": "Looks fine to me!"},
                   {"role": "drafter", "write": "keep"}, {"role": "reviewer", "reply": SHIP}])
    r1 = log["round_log"][0]["reviewer"]
    assert r1["verdict"] == "fix_first" and "no JSON" in r1["note"]
    assert log["rounds"] == 2 and log["verdict"] == "ship"


@pytest.mark.parametrize("text, note", [
    ('{"verdict": "maybe", "findings": []}', "no verdict"),
    ('{"verdict": "ship", "findings": [{"where": "1.1", "what": "x", "evidence": {"drawing": "D1", "page": 1}}]}',
     "ship with findings"),
    ('{"verdict": "fix_first", "findings": "lots"}', "not a list"),
    ("```json\n{\"verdict\": \"fix_first\", oops}\n```", "not valid JSON"),
])
def test_parse_reviewer_fails_closed(text, note):
    r = loop.parse_reviewer(text, 1)
    assert r["verdict"] == "fix_first" and note in r["note"]


def test_parse_reviewer_keeps_findings_and_flags_missing_evidence():
    r = loop.parse_reviewer("Here:\n```json\n" + json.dumps({"verdict": "fix_first", "findings": [
        finding(), {"where": "roof", "what": "No fascia line.", "evidence": {}}, {"where": "1.1"}]}) + "\n```", 2)
    assert [f["id"] for f in r["findings"]] == ["R2.1", "R2.2"]
    assert "cites no drawing and page" in r["note"] and "no 'what'" in r["note"]


def test_a_reviewer_failure_counts_as_fix_first(setup):
    job, go = setup
    log, _ = go([{"role": "drafter"}, {"role": "reviewer", "reply": "", "exit": 1}], max_rounds=1)
    assert log["round_log"][0]["reviewer"]["note"].startswith("the reviewer failed")
    assert log["verdict"] == "fix_first" and log["ok"] and log["questions_added"] == []


def test_findings_never_become_quantities_without_a_source(setup):
    """A fix that changes a quantity but cites the reviewer, or shows no new working, fails the guard: the reviewer
    is skipped that round, and in the end the last draft that passed is kept, with the finding as a question."""
    job, go = setup
    log, rec = go([
        {"role": "drafter"}, {"role": "reviewer", "reply": fix_first()},
        {"role": "drafter", "write": "mutate", "ref": "5.1", "quantity": 28.0, "how": "as the reviewer said"},
        {"role": "drafter", "write": "mutate", "ref": "5.1", "quantity": 28.0,
         "how": "11.60 x 2.70 = 31.32, less openings 5.04 + 1.26 = 25.02"},       # old working, new quantity
    ])
    assert [c["role"] for c in rec] == ["drafter", "reviewer", "drafter", "drafter"]
    p2, p3 = log["round_log"][1]["problems"], log["round_log"][2]["problems"]
    assert any("a finding is not a source" in p for p in p2)
    assert any("how measured did not" in p for p in p3)
    assert rec[3]["findings"]["findings"][0]["kind"] == "check"           # the drafter is told why
    doc = saved(job)
    line = next(ln for s in doc["sections"] for ln in s["lines"] if ln["ref"] == "5.1")
    assert line["quantity"] == 25.02 and log["restored_round"] == 1
    assert log["questions_added"] == ["Q7"] and log["ok"]


def test_a_sourced_fix_is_kept_and_logged_with_why(setup):
    job, go = setup
    log, rec = go([
        {"role": "drafter"}, {"role": "reviewer", "reply": fix_first()},
        {"role": "drafter", "write": "mutate", "ref": "5.1", "quantity": 27.72,
         "how": "12.60 x 2.70 = 34.02, less openings 5.04 + 1.26 = 27.72",
         "fixes": [{"finding": "R1.1", "action": "fixed", "refs": ["5.1"], "why": "D1 p1 shows 9000"}]},
        {"role": "reviewer", "reply": SHIP}])
    assert rec[2]["findings"]["findings"][0]["id"] == "R1.1"                # the drafter got the finding
    assert not (job / "loop.findings.json").exists() and not (job / "loop.fixes.json").exists()
    ch = log["round_log"][1]["changes"]
    assert {"ref": "5.1", "field": "quantity", "was": 25.02, "now": 27.72, "why": "R1.1: D1 p1 shows 9000"} in ch
    assert log["round_log"][1]["fixes"][0]["action"] == "fixed"
    assert log["verdict"] == "ship" and log["rounds"] == 2


def test_check_problems_go_back_to_the_drafter_without_a_reviewer(setup):
    job, go = setup
    log, rec = go([{"role": "drafter", "write": "invalid"}, {"role": "drafter", "write": "bad_json"},
                   {"role": "drafter", "write": "delete"}])
    assert [c["role"] for c in rec] == ["drafter"] * 3
    assert not log["ok"] and log["why"] and log["verdict"] == "fix_first"
    assert "sections" in " ".join(log["round_log"][0]["problems"])


def test_drafter_writes_nothing(setup):
    job, go = setup
    log, rec = go([{"role": "drafter", "write": "none"}])
    assert len(rec) == 1 and log["stopped"] == "drafter_failed" and not log["ok"]
    assert (job / "loop.log.json").exists() and not (job / "review.v1.json").exists()


def test_a_lost_file_is_put_back_for_the_next_fix(setup):
    job, go = setup
    log, rec = go([{"role": "drafter"}, {"role": "reviewer", "reply": fix_first()},
                   {"role": "drafter", "write": "delete"}, {"role": "drafter", "write": "keep"},
                   {"role": "reviewer", "reply": SHIP}])
    assert "review.v1.json" in rec[3]["files"] and log["verdict"] == "ship" and log["ok"]


def test_single_pass_runs_no_reviewer(setup):
    job, go = setup
    log, rec = go([{"role": "drafter"}, {"role": "reviewer", "reply": SHIP}], single=True)
    assert [c["role"] for c in rec] == ["drafter"]
    assert (log["rounds"], log["verdict"], log["stopped"], log["single_pass"]) == (1, "ship", "single_pass", True)
    assert log["reviewer_rubric"] is None and log["round_log"][0]["drafter"]["budget_usd"] == 3.0


def test_budget_is_split_and_stops_cleanly(setup):
    job, go = setup
    calls = [{"role": "drafter", "cost": 0.45}, {"role": "reviewer", "reply": fix_first(), "cost": 0.1},
             {"role": "drafter", "write": "keep", "cost": 0.4}, {"role": "reviewer", "reply": fix_first()}]
    log, rec = go(calls, budget_usd=1.0)
    first = log["round_log"][0]["drafter"]["budget_usd"]
    assert first == pytest.approx(1.0 * 3 / 9, abs=0.01)                    # draft 3 of 3+1+1.5+1+1.5+1
    assert log["stopped"] == "budget" and log["cost_usd"] <= 1.0
    assert log["questions_added"] and log["ok"]                            # open findings still become questions


def test_folder_rules(tmp_path):
    with pytest.raises(loop.LoopError, match="no drawing PDFs"):
        loop.run(tmp_path, claude=["x"])
    (tmp_path / "a.pdf").write_bytes(b"%PDF")
    (tmp_path / "review.v1.json").write_text("{}")
    with pytest.raises(loop.LoopError, match="already has review.v1.json"):
        loop.run(tmp_path, claude=["x"])


def test_section_of():
    doc = json.loads(EXAMPLE.read_text())
    assert loop.section_of("5.1", doc) == ("external_walls", "5.1")
    assert loop.section_of("roof", doc) == ("roof", None)
    assert loop.section_of("7", doc) == ("roof", None)
    assert loop.section_of("7.99", doc) == ("roof", None)
    assert loop.section_of("somewhere", doc) == ("provisional_exclusions", None)


def test_command_line_matches_the_eval_runner(setup):
    """The runner's contract: python -m takeoff.loop JOB [--single-pass] --max-budget-usd X, cwd the repo root."""
    from evals import run as runner
    job, go = setup
    go.scen.write_text(json.dumps({"calls": [{"role": "drafter"}], "record": str(go.rec), "example": str(EXAMPLE)}))
    cmd = runner.loop_command(runner.DEFAULT_LOOP, job, True, 2.0) + ["--claude", str(go.fake)]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "1 round(s), verdict ship" in r.stdout
    assert runner.loop_available(runner.DEFAULT_LOOP)
    log = json.loads((job / "loop.log.json").read_text())
    assert log["single_pass"] and log["budget_usd"] == 2.0


def test_prompts_are_versioned_files():
    for name in (loop.REVIEWER_RUBRIC, loop.FIXER_PROMPT):
        assert (loop.PROMPTS / name).exists() and re.search(r"\.v\d+\.md$", name)
    assert "Not measured to the method" in loop.reviewer_prompt() and "`method`" in loop.reviewer_prompt()
    rubric = loop.reviewer_prompt()
    assert '"verdict"' in rubric and "never edit" in rubric.lower() and "not a source" in rubric
    assert "A finding is not a source" in loop.fixer_prompt("F-001", 2, 3)
    assert loop.FIXER_PROMPT == "fixer.v3.md" and (loop.PROMPTS / "fixer.v2.md").exists()
    assert "Keep the working right" in loop.fixer_prompt("F-001", 2, 3)

def test_no_extraction_runs_on_the_cards(setup, tmp_path, monkeypatch):
    """The rule cards ship in the plugin (ADR 0025): without the NRM 1 extraction the loop runs on the cards alone."""
    job, go = setup
    monkeypatch.setenv("BT_NRM_DIR", str(tmp_path / "nowhere"))
    log, rec = go([{"role": "drafter"}, {"role": "reviewer", "reply": SHIP}])
    assert (job / "review.v1.json").exists() and "no extraction" in log["method"]
    assert sorted(p.name for p in (job / "method").iterdir()) == sorted((loop.METHOD_MAP.name, loop.METHOD_RULES.name))
    assert "method" in rec[1]["files"]


def test_no_cards_no_run(setup, tmp_path, monkeypatch):
    """Every step measures to the method (ADR 0021, ADR 0025): without the rule cards the loop refuses to start."""
    job, go = setup
    monkeypatch.setattr(loop, "METHOD_RULES", tmp_path / "nowhere" / "nrm1-rules.v1.json")
    with pytest.raises(loop.LoopError, match="the method is missing"):
        go([{"role": "drafter"}])
    assert not (job / "review.v1.json").exists()


def test_a_wrong_nrm_folder_is_an_error(tmp_path):
    with pytest.raises(loop.LoopError, match="is not there"):
        loop.find_method(tmp_path)


BAD_SUM = "12.60 x 2.70 = 31.32, less openings 5.04 + 1.26 = 28.00"          # 12.60 x 2.70 is 34.02, not 31.32
GOOD_SUM = "12.60 x 2.70 = 34.02, less openings 5.04 + 1.26 = 27.72"


def line_of(doc: dict, ref: str) -> dict:
    return next(ln for s in doc["sections"] for ln in s["lines"] if ln["ref"] == ref)


def test_a_fix_that_breaks_a_sum_is_caught_and_sent_back(setup):
    """P85: a fix that changes a figure but not the results after it fails the sums check: no reviewer that round,
    the drafter gets a check finding on that line, and the shares are logged."""
    job, go = setup
    log, rec = go([
        {"role": "drafter"}, {"role": "reviewer", "reply": fix_first()},
        {"role": "drafter", "write": "mutate", "ref": "5.1", "quantity": 28.0, "how": BAD_SUM},
        {"role": "drafter", "write": "mutate", "ref": "5.1", "quantity": 27.72, "how": GOOD_SUM},
        {"role": "reviewer", "reply": SHIP}])
    assert [c["role"] for c in rec] == ["drafter", "reviewer", "drafter", "drafter", "reviewer"]
    r2 = log["round_log"][1]
    assert r2["problems"] == [] and r2["reviewer"] is None and [m["ref"] for m in r2["sums"]["misses"]] == ["5.1"]
    sent = rec[3]["findings"]["findings"]
    assert sent[0]["kind"] == "check" and sent[0]["where"] == "5.1" and "does not give the quantity" in sent[0]["what"]
    assert log["round_log"][0]["sums"]["asked"] == 1          # the example's 2.2 is off, but already asked
    assert (log["sums_share_first"], r2["sums"]["share"], log["sums_share_last"]) == (0.875, 0.75, 0.875)
    assert log["verdict"] == "ship" and log["fixer_prompt"] == "fixer.v3.md"
    assert line_of(saved(job), "5.1")["quantity"] == 27.72 and log["sums_restored"] == []


def test_a_sum_still_wrong_at_the_end_is_put_back(setup):
    """The last round still has a wrong sum: that line comes back from the last round where its sums were right."""
    job, go = setup
    log, rec = go([
        {"role": "drafter", "write": "mutate", "ref": "5.1", "quantity": 27.72, "how": GOOD_SUM},
        {"role": "reviewer", "reply": fix_first()},
        {"role": "drafter", "write": "mutate", "ref": "5.1", "quantity": 28.0, "how": BAD_SUM},
    ], max_rounds=2)
    assert len(rec) == 3 and log["verdict"] == "fix_first" and log["ok"]
    line = line_of(saved(job), "5.1")
    assert (line["quantity"], line["source"]["how_measured"]) == (27.72, GOOD_SUM)
    assert log["sums_restored"] == [{"ref": "5.1", "round": 1}] and log["sums_questions"] == []
    assert log["restored_round"] is None and log["questions_added"] == ["Q7"]     # the reviewer's open finding


def test_a_wrong_sum_with_no_right_round_becomes_a_question(setup):
    """No round had the line right: its quantity stays, and a question on the line tells the estimator."""
    job, go = setup
    log, rec = go([{"role": "drafter", "write": "mutate", "ref": "5.1", "quantity": 28.0, "how": BAD_SUM}],
                  single=True)
    assert log["verdict"] == "fix_first" and log["ok"] and log["sums_questions"] == ["Q7"]
    doc = saved(job)
    q = doc["questions"][-1]
    assert q["line_ref"] == "5.1" and "does not give the quantity 28.0" in q["text"] and "sums check" in q["text"]
    assert line_of(doc, "5.1")["quantity"] == 28.0 and log["questions_added"] == ["Q7"] and not validate(doc)
