"""The take-off loop: drafter, plain-code checks, independent reviewer, up to 3 rounds (W2.7, ADR 0018).

  python -m takeoff.loop JOB_DIR [--single-pass] [--max-budget-usd N] [--rounds 3] [--model M] [--claude claude]

JOB_FOLDER holds the job's drawings. The drafter (claude -p, draft-takeoff skill) writes review.v1.json there. Each
round: plain-code checks (the review check, then the source check), then a fresh headless reviewer with
reviewer.v1.md, which sees the drawings and the draft only and answers JSON: verdict ship or fix_first, with
findings. On fix_first the drafter fixes from the findings. It stops at ship, or after the last round turns every
unresolved finding into an open question. Everything goes in JOB_FOLDER/loop.log.json.

Writes JOB_DIR/review.v1.json and JOB_DIR/loop.log.json, whose top level holds "rounds" (int), "verdict" ("ship" or
"fix_first"), "cost_usd" and "seconds" (the evals runner reads these). Exit 0 when finished (ship, or the last round
with questions); non-zero on failure.

Runs on a laptop with Claude Code, from a checkout of this repo (it uses plugin/), on the firm's or Florin's plan;
plain code here, no model on any server (rule 5). Not part of the public API: ADR 0013's no-files, no-processes rule
is for takeoff.api, and this module is not in the plugin's copies of the core.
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

from .review import SECTION_IDS, validate

HERE = Path(__file__).resolve().parent
REPO = HERE.parent

PROMPTS = HERE / "prompts"
REVIEWER = PROMPTS / "reviewer-w27.v1.md"
DRAFTER_FIX = PROMPTS / "drafter-fix.v1.md"
PLUGIN = REPO / "plugin"
DRAFT = "review.v1.json"
LOG = "loop.log.json"
FIXES = "loop.fixes.json"
VERDICTS = ("ship", "fix_first")
FIELDS = ("description", "quantity", "unit", "how_measured", "basis", "drawing", "page")
NO_WEB = "WebFetch,WebSearch"
QUANTITY_BASES = {"dimensioned", "scaled", "counted"}         # bases that need a drawing, page and source


# ---------------------------------------------------------------- the source check (W1.16), or its stub

def _stub_source_check(review: dict, job_dir) -> dict:
    """Same shape as evals.source_check.check_review (W1.16). Checks nothing; never claims a figure was found."""
    lines = [{"ref": ln["ref"], "drawing": ln["source"].get("drawing"), "page": ln["source"].get("page"),
              "also": ln["source"].get("also", []), "items": [], "status": "unchecked",
              "why": "stub: W1.16's source check is not installed"}
             for sec in review["sections"] for ln in sec["lines"]]
    return {"lines": lines, "cited": 0, "found": 0, "not_found": 0, "no_text": 0, "no_figure": 0, "not_cited": 0,
            "share": None, "stub": True}


SOURCE_COUNTS = ("cited", "found", "not_found", "no_text", "no_figure", "not_cited", "share")


def source_findings(src: dict) -> list[dict]:
    """Each line the source check could not confirm, naming the exact figures or labels missing from the page."""
    out = []
    for ln in src.get("lines", []):
        if ln.get("status") != "not_found":
            continue
        missing = [str(it.get("item")) for it in ln.get("items", []) if it.get("found") is False]
        where = ", ".join(f"{c.get('drawing')} p{c.get('page')}" for c in [ln] + list(ln.get("also") or [])
                          if c.get("drawing"))
        what = f"{', '.join(missing)} not found" if missing else "cited items not found"
        out.append({"source": "source check", "ref": ln.get("ref"),
                    "problem": f"{what} on the cited page(s) {where}: correct the figure or the citation, "
                               "or make it a question",
                    "evidence": {"drawing": ln.get("drawing"), "page": ln.get("page")}})
    return out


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

    def run(self, prompt: str, job_dir: Path, role: str, budget_usd: float | None = None) -> dict:
        args = [self.command, "-p", prompt, "--output-format", "json", "--no-session-persistence"]
        if self.model:
            args += ["--model", self.model]
        if budget_usd is not None:
            args += ["--max-budget-usd", f"{max(budget_usd, 0.01):.2f}"]
        # No MCP servers (a laptop may have Gmail or Drive connectors) and no web: the job folder holds firm
        # drawings, and nothing from it may leave through a connector or a fetch.
        args += ["--strict-mcp-config"]
        if role == "drafter":
            args += ["--plugin-dir", str(PLUGIN), "--add-dir", str(PLUGIN), "--permission-mode", "acceptEdits",
                     "--allowedTools", "Read,Write,Edit,Glob,Grep,Bash(python *),Bash(python3 *)",
                     "--disallowedTools", NO_WEB]
        else:                                                         # the reviewer only reads
            args += ["--allowedTools", "Read,Glob,Grep", "--disallowedTools", f"Write,Edit,Bash,{NO_WEB}"]
        start = time.monotonic()
        try:
            out = subprocess.run(args, cwd=job_dir, capture_output=True, text=True, timeout=self.timeout)
            code, stdout, stderr = out.returncode, out.stdout, out.stderr
        except (OSError, subprocess.TimeoutExpired) as e:
            code, stdout, stderr = -1, "", str(e)
        seconds = round(time.monotonic() - start, 1)
        text, model, cost = stdout, self.model or "default", 0.0
        try:
            res = json.loads(stdout)
            text = res.get("result", "") if isinstance(res, dict) else stdout
            used = res.get("modelUsage") if isinstance(res, dict) else None
            if isinstance(used, dict) and used:
                model = ", ".join(sorted(used))
            if isinstance(res, dict) and isinstance(res.get("total_cost_usd"), (int, float)):
                cost = float(res["total_cost_usd"])
        except (json.JSONDecodeError, TypeError):
            pass
        return {"text": text or "", "seconds": seconds, "model": model, "exit": code, "cost_usd": cost,
                "stderr": stderr[-500:]}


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
        check_sources=None, max_budget_usd: float | None = None, say=print) -> dict:
    job_dir = Path(job_dir).resolve()
    claude = claude or Claude()
    check_sources = check_sources or source_checker()
    rounds = 1 if single_pass else rounds
    started = time.monotonic()
    spent = [0.0]
    log = {"job": job_dir.name, "started": _now(), "single_pass": single_pass, "max_rounds": rounds,
           "max_budget_usd": max_budget_usd, "reviewer_rubric": REVIEWER.name, "drafter_fix_rubric": DRAFTER_FIX.name,
           "source_check": "stub" if check_sources is _stub_source_check else "evals.source_check",
           "rounds": 0, "verdict": "fix_first", "cost_usd": 0.0, "seconds": 0.0,
           "outcome": None, "stopped": None, "questions_added": [], "round_log": []}

    def call(prompt: str, role: str) -> dict:
        left = None if max_budget_usd is None else max_budget_usd - spent[0]
        r = claude.run(prompt, job_dir, role, budget_usd=left)
        spent[0] += r.get("cost_usd", 0.0)
        return r

    def out_of_budget() -> bool:
        return max_budget_usd is not None and spent[0] >= max_budget_usd

    last_good, last_good_round, good_findings = None, None, []
    findings, problems = [], []
    for n in range(1, rounds + 1):
        if out_of_budget():
            log["stopped"] = "budget"
            break
        rec = {"round": n}
        say(f"Round {n}: drafter")
        prompt = drafter_prompt(job_dir) if n == 1 else fix_prompt(job_dir, findings, problems)
        rec["drafter"] = _strip(call(prompt, "drafter"))
        draft, problems = load_draft(job_dir)
        if draft is not None:
            # Baseline: the last draft that passed the checks, never a failed one (a repeated bad line stays bad).
            problems = validate(draft) or unsourced_changes(last_good, draft)
            rec["changes"] = changes(last_good, draft)
            rec["fixes"] = _read_fixes(job_dir)
        rec["checks"] = {"problems": problems}
        src_found = []
        if not problems:
            src = check_sources(draft, job_dir)
            src_found = source_findings(src)
            rec["checks"]["source"] = {k: src.get(k) for k in SOURCE_COUNTS}
            rec["checks"]["source"]["not_found_refs"] = [f["ref"] for f in src_found]
            last_good, last_good_round, good_findings = copy.deepcopy(draft), n, src_found
            shutil.copyfile(job_dir / DRAFT, job_dir / f"loop.round{n}.json")
        if problems:
            findings = good_findings + [{"source": "plain-code check", "problem": p} for p in problems]
            rec["verdict"] = "fix_first"
            say(f"  checks: {len(problems)} problem(s)")
        elif single_pass:
            rec["reviewer"] = "skipped: single pass"
            rec["verdict"] = "fix_first" if src_found else "ship"      # ship here means: passed the plain code
        elif out_of_budget():
            log["stopped"] = "budget"
            good_findings = src_found + [{"source": "loop", "problem": "the budget ran out before the reviewer read "
                                                                       "this draft; check it by hand"}]
            rec["verdict"] = "fix_first"
        else:
            say(f"Round {n}: reviewer")
            r = call(reviewer_prompt(job_dir, draft), "reviewer")
            verdict, review_findings, note = parse_review(r["text"])
            rec["reviewer"] = {**_strip(r), "verdict": verdict, "findings": review_findings, "note": note}
            findings = review_findings + src_found
            rec["verdict"] = "fix_first" if src_found else verdict
            good_findings = findings
            say(f"  reviewer: {verdict}, {len(review_findings)} finding(s)")
        log["round_log"].append(rec)
        if rec["verdict"] == "ship":
            log["outcome"] = "ship"
            break
        if log["stopped"]:
            break

    if log["outcome"] != "ship":
        if last_good is None:
            log["outcome"] = "failed: no draft passed the plain-code checks"
        else:
            last_round = log["round_log"][-1]["round"] if log["round_log"] else 0
            broken = last_good_round != last_round                    # the last round broke the draft: go back
            if broken:
                log["restored_round"] = last_good_round
            # Findings on the last good draft, plus the plain-code problems that stopped the last fix.
            unresolved = good_findings + ([{"problem": f"a fix was tried but failed the checks: {p}"}
                                           for p in problems] if broken else [])
            added = add_questions(last_good, unresolved)
            leftover = validate(last_good)
            if leftover:
                log["outcome"] = "failed: questions could not be added cleanly"
                log["problems"] = leftover
            else:
                (job_dir / DRAFT).write_text(json.dumps(last_good, indent=1) + "\n")
                log["questions_added"] = added
                why = "the budget ran out" if log["stopped"] == "budget" else f"{last_round} round(s)"
                log["outcome"] = f"questions: {len(added)} unresolved finding(s) after {why}"
    log["rounds"] = len(log["round_log"])
    log["verdict"] = "ship" if log["outcome"] == "ship" else "fix_first"
    log["cost_usd"] = round(spent[0], 4)
    log["seconds"] = round(time.monotonic() - started, 1)
    log["finished"] = _now()
    (job_dir / LOG).write_text(json.dumps(log, indent=1) + "\n")
    say(f"Outcome: {log['outcome']}. Cost ${log['cost_usd']:.2f}, {log['seconds']:.0f} s. Log: {job_dir / LOG}")
    return log


def finished(log: dict) -> bool:
    return log["outcome"] == "ship" or str(log["outcome"]).startswith("questions")


def _strip(r: dict) -> dict:
    return {k: r[k] for k in ("seconds", "model", "exit", "cost_usd") if k in r}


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
    p = argparse.ArgumentParser(prog="python -m takeoff.loop", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("job_dir")
    p.add_argument("--rounds", type=int, default=3)
    p.add_argument("--single-pass", action="store_true", help="drafter and checks once, no reviewer (for the evals)")
    p.add_argument("--max-budget-usd", type=float, help="stop starting new calls once this much is spent")
    p.add_argument("--model")
    p.add_argument("--claude", default="claude", help="the claude command (a test passes a fake)")
    args = p.parse_args(argv)
    if not 1 <= args.rounds <= 3:
        p.error("--rounds is 1 to 3 (ADR 0018)")
    if args.max_budget_usd is not None and args.max_budget_usd <= 0:
        p.error("--max-budget-usd must be more than 0")
    if not Path(args.job_dir).is_dir():
        p.error(f"no folder {args.job_dir}")
    if not PLUGIN.is_dir():
        p.error(f"no plugin folder at {PLUGIN}: run from a checkout of the builders-takeoff repo")
    log = run(Path(args.job_dir), args.rounds, args.single_pass, Claude(args.claude, args.model),
              max_budget_usd=args.max_budget_usd)
    return 0 if finished(log) else 1


if __name__ == "__main__":
    sys.exit(main())
