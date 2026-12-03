"""The take-off loop: drafter, plain-code checks, independent reviewer, up to 3 rounds (W2.7, ADR 0018).

  python tools/takeoff_loop.py JOB_FOLDER [--rounds 3] [--single-pass] [--model M] [--claude claude]

JOB_FOLDER holds the job's drawings. The drafter (claude -p, draft-takeoff skill) writes review.v1.json there. Each
round: plain-code checks (the review check, then the source check), then a fresh headless reviewer with
reviewer.v1.md, which sees the drawings and the draft only and answers JSON: verdict ship or fix_first, with
findings. On fix_first the drafter fixes from the findings. It stops at ship, or after the last round turns every
unresolved finding into an open question. Everything goes in JOB_FOLDER/loop.log.json.

Runs on a laptop with Claude Code, on the firm's or Florin's plan; plain code here, no model on any server (rule 5).
Kept in tools/, not takeoff/: it starts processes, and the takeoff core stays a host-free library (ADR 0013).
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO))

from takeoff.review import SECTION_IDS, validate  # noqa: E402

PROMPTS = HERE / "prompts"
REVIEWER = PROMPTS / "reviewer.v1.md"
DRAFTER_FIX = PROMPTS / "drafter-fix.v1.md"
PLUGIN = REPO / "plugin"
DRAFT = "review.v1.json"
LOG = "loop.log.json"
FIXES = "loop.fixes.json"
VERDICTS = ("ship", "fix_first")
FIELDS = ("description", "quantity", "unit", "how_measured", "basis", "drawing", "page")
QUANTITY_BASES = {"dimensioned", "scaled", "counted"}         # bases that need a drawing, page and source


# ---------------------------------------------------------------- the source check (W1.16), or its stub

def _stub_source_check(review: dict, job_dir) -> dict:
    """Same shape as evals.source_check.check_review (W1.16). Checks nothing; never claims a figure was found."""
    lines = [{"ref": ln["ref"], "status": "unchecked", "figures": [], "labels": [], "found_items": [],
              "why": "stub: W1.16's source check is not installed"}
             for sec in review["sections"] for ln in sec["lines"]]
    counts = {"found": 0, "not found": 0, "no text": 0, "no figure": 0, "unchecked": len(lines)}
    return {"lines": lines, "counts": counts, "n": 0, "share_found": None, "stub": True}


def source_checker():
    try:
        from evals.source_check import check_review                # W1.16 (tester), when it lands
        return check_review
    except ImportError:
        return _stub_source_check


# ---------------------------------------------------------------- running claude

class Claude:
    """Runs `claude -p` and returns (text, seconds, model). A test passes a fake command."""

    def __init__(self, command: str = "claude", model: str | None = None, timeout: int = 3600):
        self.command, self.model, self.timeout = command, model, timeout

    def run(self, prompt: str, job_dir: Path, role: str) -> dict:
        args = [self.command, "-p", prompt, "--output-format", "json", "--no-session-persistence"]
        if self.model:
            args += ["--model", self.model]
        if role == "drafter":
            args += ["--plugin-dir", str(PLUGIN), "--add-dir", str(PLUGIN), "--permission-mode", "acceptEdits",
                     "--allowedTools", "Read,Write,Edit,Glob,Grep,Bash(python *),Bash(python3 *)"]
        else:                                                         # the reviewer only reads
            args += ["--allowedTools", "Read,Glob,Grep", "--disallowedTools", "Write,Edit,Bash"]
        start = time.monotonic()
        try:
            out = subprocess.run(args, cwd=job_dir, capture_output=True, text=True, timeout=self.timeout)
            code, stdout, stderr = out.returncode, out.stdout, out.stderr
        except (OSError, subprocess.TimeoutExpired) as e:
            code, stdout, stderr = -1, "", str(e)
        seconds = round(time.monotonic() - start, 1)
        text, model = stdout, self.model or "default"
        try:
            res = json.loads(stdout)
            text = res.get("result", "") if isinstance(res, dict) else stdout
            used = res.get("modelUsage") if isinstance(res, dict) else None
            if isinstance(used, dict) and used:
                model = ", ".join(sorted(used))
        except (json.JSONDecodeError, TypeError):
            pass
        return {"text": text or "", "seconds": seconds, "model": model, "exit": code, "stderr": stderr[-500:]}


# ---------------------------------------------------------------- prompts

def drafter_prompt(job_dir: Path) -> str:
    return ("ROLE: drafter\n"
            f"Use the draft-takeoff skill to draft a take-off from the drawings in {job_dir}. "
            f"Write {DRAFT} in that folder and run the skill's check until it prints ok. "
            "No prices. Never invent a quantity: every quantity cites a drawing and a page, or is a question.")


def fix_prompt(job_dir: Path, findings: list[dict], problems: list[str]) -> str:
    rubric = DRAFTER_FIX.read_text()
    return (f"ROLE: drafter (fix round)\n{rubric}\n\nJob folder: {job_dir}\n"
            f"Plain-code problems:\n{json.dumps(problems, indent=1)}\n"
            f"Reviewer findings:\n{json.dumps(findings, indent=1)}\n")


def reviewer_prompt(job_dir: Path, draft: dict) -> str:
    drawings = [f"{d['id']}: {d['file']} ({d['pages']} pages)" for d in draft["header"]["drawings"]]
    return (f"ROLE: reviewer\n{REVIEWER.read_text()}\n\nJob folder: {job_dir}\nDrawings:\n" + "\n".join(drawings)
            + f"\n\nThe draft ({DRAFT}):\n{json.dumps(draft)}\n")


# ---------------------------------------------------------------- reading the reviewer, fail closed

def parse_review(text: str) -> tuple[str, list[dict], str | None]:
    """(verdict, findings, note). Anything but a clean verdict counts as fix_first, with a note saying why.

    A fix_first always carries at least one finding, so an objection with no named problem (or an answer we could
    not read) still ends as an open question after the last round, never as a quiet ship."""
    verdict, findings, note = _parse_review(text)
    if verdict == "fix_first" and not findings:
        unread = note is not None and "counted as fix_first" in note       # the answer itself could not be used
        problem = note if unread else "reviewer said fix_first without naming a problem"
        findings = [{"source": "reviewer", "problem": f"{problem}. Check the draft by hand."}]
        note = note if unread else f"{problem}; a placeholder finding was added"
    return verdict, findings, note


def _parse_review(text: str) -> tuple[str, list[dict], str | None]:
    obj = _first_json_object(text)
    if obj is None:
        return "fix_first", [], "reviewer output was not valid JSON; counted as fix_first"
    verdict = obj.get("verdict")
    findings = obj.get("findings", [])
    if verdict not in VERDICTS:
        return "fix_first", [], f"reviewer verdict {verdict!r} is not ship or fix_first; counted as fix_first"
    if not isinstance(findings, list) or not all(isinstance(f, dict) for f in findings):
        return "fix_first", [], "reviewer findings are not a list of objects; counted as fix_first"
    clean = [f for f in findings if str(f.get("problem", "")).strip()]
    if verdict == "ship" and findings:                         # checked before blank findings are dropped
        return "fix_first", clean, "reviewer said ship but listed findings; counted as fix_first"
    note = None if len(clean) == len(findings) else "findings with no problem text were dropped"
    return verdict, clean, note


def _first_json_object(text: str):
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    candidates = [fence.group(1)] if fence else []
    start = text.find("{")
    if start >= 0:
        candidates.append(text[start:text.rfind("}") + 1])
    for c in candidates:
        try:
            obj = json.loads(c)
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            continue
    return None


# ---------------------------------------------------------------- plain-code checks

def load_draft(job_dir: Path) -> tuple[dict | None, list[str]]:
    p = job_dir / DRAFT
    if not p.is_file():
        return None, [f"{DRAFT} was not written"]
    try:
        return json.loads(p.read_text()), []
    except json.JSONDecodeError as e:
        return None, [f"{DRAFT} is not valid JSON ({e})"]


def unsourced_changes(before: dict | None, after: dict) -> list[str]:
    """A finding is never a source: a new or changed quantity must cite a drawing and page, or be a guess with a
    question (ADR 0018 decision 5). Checked here as well as in validate, so it holds whatever the schema says."""
    old = {ln["ref"]: ln for sec in (before or {}).get("sections", []) for ln in sec["lines"]}
    asked = {q.get("line_ref") for q in after.get("questions", [])}
    out = []
    for sec in after["sections"]:
        for ln in sec["lines"]:
            prev = old.get(ln["ref"])
            if prev is not None and prev["quantity"] == ln["quantity"] and prev["source"] == ln["source"]:
                continue
            src, basis = ln["source"], ln["source"].get("basis")
            if basis in QUANTITY_BASES and not ("drawing" in src and "page" in src and src.get("how_measured")):
                out.append(f"line {ln['ref']}: quantity {ln['quantity']} has no drawing, page and how measured")
            elif basis == "assumed" and ln["ref"] not in asked:
                out.append(f"line {ln['ref']}: a guess needs a question on that line")
            elif basis not in QUANTITY_BASES | {"assumed", "provisional"}:
                out.append(f"line {ln['ref']}: basis {basis!r} is not allowed in step 1")
    return out


def changes(before: dict | None, after: dict) -> list[dict]:
    def flat(doc):
        out = {}
        for sec in (doc or {}).get("sections", []):
            for ln in sec["lines"]:
                f = {k: ln.get(k) for k in ("description", "quantity", "unit")}
                f.update({k: ln["source"].get(k) for k in ("how_measured", "basis", "drawing", "page")})
                out[ln["ref"]] = f
        return out
    a, b = flat(before), flat(after)
    out = [{"ref": r, "change": "added", "now": b[r]} for r in b if r not in a]
    out += [{"ref": r, "change": "removed", "was": a[r]} for r in a if r not in b]
    for r in a.keys() & b.keys():
        out += [{"ref": r, "field": k, "was": a[r][k], "now": b[r][k]} for k in FIELDS if a[r][k] != b[r][k]]
    out += [{"question": q["id"], "change": "added", "text": q["text"]}
            for q in after.get("questions", []) if q["id"] not in {x["id"] for x in (before or {}).get("questions", [])}]
    return sorted(out, key=lambda c: (str(c.get("ref", "")), str(c.get("field", ""))))


# ---------------------------------------------------------------- unresolved findings become questions

def add_questions(draft: dict, findings: list[dict]) -> list[dict]:
    doc_refs = {ln["ref"]: sec["id"] for sec in draft["sections"] for ln in sec["lines"]}
    used = {q["id"] for q in draft["questions"]}
    n = 1 + max([int(m.group(1)) for q in used if (m := re.fullmatch(r"Q(\d+)", q))] or [0])
    added = []
    for f in findings:
        ref = str(f.get("ref") or "")
        section = doc_refs.get(ref) or (f.get("section") if f.get("section") in SECTION_IDS else None)
        ev = f.get("evidence") or {}
        where = f" (reviewer's evidence: {ev.get('drawing')} p{ev.get('page')})" if isinstance(ev, dict) and \
            ev.get("drawing") else ""
        q = {"id": f"Q{n}", "section": section or "provisional_exclusions",
             "text": f"Reviewer, not resolved in the loop: {str(f['problem']).strip()}{where}. Please check.",
             "asked_in_version": 1, "answers": []}
        if ref in doc_refs:
            q["line_ref"] = ref
        draft["questions"].append(q)
        added.append(q)
        n += 1
    return added


# ---------------------------------------------------------------- the loop

def run(job_dir: Path, rounds: int = 3, single_pass: bool = False, claude: Claude | None = None,
        check_sources=None, say=print) -> dict:
    job_dir = Path(job_dir).resolve()
    claude = claude or Claude()
    check_sources = check_sources or source_checker()
    rounds = 1 if single_pass else rounds
    log = {"job": job_dir.name, "started": _now(), "single_pass": single_pass, "max_rounds": rounds,
           "reviewer_rubric": REVIEWER.name, "drafter_fix_rubric": DRAFTER_FIX.name,
           "source_check": "stub" if check_sources is _stub_source_check else "evals.source_check",
           "rounds": [], "outcome": None, "questions_added": []}
    last_good, last_good_round, good_findings = None, None, []
    findings, problems = [], []
    for n in range(1, rounds + 1):
        rec = {"round": n}
        say(f"Round {n}: drafter")
        prompt = drafter_prompt(job_dir) if n == 1 else fix_prompt(job_dir, findings, problems)
        rec["drafter"] = _strip(claude.run(prompt, job_dir, "drafter"))
        draft, problems = load_draft(job_dir)
        if draft is not None:
            # Baseline: the last draft that passed the checks, never a failed one (a repeated bad line stays bad).
            problems = validate(draft) or unsourced_changes(last_good, draft)
            rec["changes"] = changes(last_good, draft)
            rec["fixes"] = _read_fixes(job_dir)
        rec["checks"] = {"problems": problems}
        if not problems:
            src = check_sources(draft, job_dir)
            rec["checks"]["source"] = {"counts": src.get("counts"), "n": src.get("n"),
                                       "share_found": src.get("share_found"),
                                       "not_found_refs": [ln["ref"] for ln in src.get("lines", [])
                                                          if ln.get("status") == "not found"]}
            last_good, last_good_round, good_findings = copy.deepcopy(draft), n, []
            shutil.copyfile(job_dir / DRAFT, job_dir / f"loop.round{n}.json")
        if problems:
            findings = good_findings + [{"source": "plain-code check", "problem": p} for p in problems]
            rec["verdict"] = "fix_first"
            say(f"  checks: {len(problems)} problem(s)")
        elif single_pass:
            rec["verdict"] = "single_pass"
        else:
            say(f"Round {n}: reviewer")
            r = claude.run(reviewer_prompt(job_dir, draft), job_dir, "reviewer")
            verdict, findings, note = parse_review(r["text"])
            rec["reviewer"] = {**_strip(r), "verdict": verdict, "findings": findings, "note": note}
            src_missing = rec["checks"]["source"]["not_found_refs"]
            findings = findings + [{"source": "source check", "ref": ref,
                                    "problem": "the cited figure was not found on the cited page"}
                                   for ref in src_missing]
            rec["verdict"] = "fix_first" if src_missing else verdict
            good_findings = findings
            say(f"  reviewer: {verdict}, {len(rec['reviewer']['findings'])} finding(s)")
        log["rounds"].append(rec)
        if rec["verdict"] in ("ship", "single_pass"):
            log["outcome"] = rec["verdict"]
            break
    else:
        if last_good is None:
            log["outcome"] = "failed: no draft passed the plain-code checks"
        else:
            if last_good_round != rounds:                             # the last round broke the draft: go back
                log["restored_round"] = last_good_round
            # The reviewer's findings on the last good draft, plus the plain-code problems that stopped the fix.
            unresolved = good_findings + ([{"problem": f"a fix was tried but failed the checks: {p}"}
                                           for p in problems] if last_good_round != rounds else [])
            added = add_questions(last_good, unresolved)
            leftover = validate(last_good)
            if leftover:
                log["outcome"] = "failed: questions could not be added cleanly"
                log["problems"] = leftover
            else:
                (job_dir / DRAFT).write_text(json.dumps(last_good, indent=1) + "\n")
                log["questions_added"] = added
                log["outcome"] = f"questions: {len(added)} unresolved finding(s) after {rounds} rounds"
    log["finished"] = _now()
    (job_dir / LOG).write_text(json.dumps(log, indent=1) + "\n")
    say(f"Outcome: {log['outcome']}. Log: {job_dir / LOG}")
    return log


def _strip(r: dict) -> dict:
    return {k: r[k] for k in ("seconds", "model", "exit") if k in r}


def _read_fixes(job_dir: Path):
    p = job_dir / FIXES
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text())
    except json.JSONDecodeError:
        return "loop.fixes.json was not valid JSON"


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="takeoff_loop.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("job_dir")
    p.add_argument("--rounds", type=int, default=3)
    p.add_argument("--single-pass", action="store_true", help="drafter and checks once, no reviewer (for the evals)")
    p.add_argument("--model")
    p.add_argument("--claude", default="claude", help="the claude command (a test passes a fake)")
    args = p.parse_args(argv)
    if not 1 <= args.rounds <= 3:
        p.error("--rounds is 1 to 3 (ADR 0018)")
    if not Path(args.job_dir).is_dir():
        p.error(f"no folder {args.job_dir}")
    log = run(Path(args.job_dir), args.rounds, args.single_pass, Claude(args.claude, args.model))
    return 0 if log["outcome"] in ("ship", "single_pass") or log["outcome"].startswith("questions") else 1


if __name__ == "__main__":
    sys.exit(main())
