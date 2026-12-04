"""The take-off loop: drafter, plain-code checks, independent reviewer, up to 3 rounds (W2.7, ADR 0018).

    python -m takeoff.loop JOB_DIR [--single-pass] [--max-budget-usd X] [--max-rounds N] [--timeout S]
                                   [--model M] [--claude PATH] [--job-id ID]

Run from the repo root, on a laptop with Claude Code (AGENTS.md rule 5: no model on any server; this file is plain
code that starts `claude -p`). JOB_DIR holds only the job's PDFs: drawings and any specifications (ADR 0024).
It leaves there:

    review.v1.json, review.md, review.csv   the draft (step 1), for the estimator to check
    loop.log.json                           rounds, verdict, cost_usd, seconds, and per round: findings, changes
                                            (was, now, why), check problems, source-check share, model, times

Each round: the drafter writes or fixes the draft; plain code checks it (the review check, the "a finding is not a
source" guard, the source check); if the checks pass, a fresh reviewer gets the job's PDFs (drawings and specs) and
the draft only (copies in a temp folder) and returns ship or fix_first with findings. Ship stops. After the last round, or when the budget
or time runs out, the reviewer's open findings become open questions in v1. --single-pass: the drafter and the
checks once, no reviewer (the evals compare the two). Design: architecture/design/takeoff-loop.md.

Standard library only (ADR 0006). The source check is the evals one (evals/source_check.py), imported when used; so is
the sums check (evals/score.py check_sum): a line whose working does not give its quantity goes back to the drafter,
blocks ship, and at the end is put back from a round where its sums were right, or becomes a question (P85).
Exit 0: a valid review.v1.json is there. 1: none (the log says why). 2: bad arguments or folder.
"""
from __future__ import annotations

import argparse
import copy
import datetime as dt
import json
import re
import shutil
import subprocess
import sys
import os
import tempfile
import time
from pathlib import Path

from .review import NO_DRAWING_BASES, SECTION_IDS, validate
from .views import to_csv, to_markdown, to_xlsx

PROMPTS = Path(__file__).with_name("prompts")
REVIEWER_RUBRIC = "reviewer.v3.md"   # v3: also checks descriptions against the specs (ADR 0024)
FIXER_PROMPT = "fixer.v3.md"            # v2: a changed figure means the whole working again (P85); v3: spec findings
MAX_ROUNDS = 3
MIN_CALL_USD = 0.05                     # below this, a call is not worth starting: stop cleanly
MIN_CALL_SECONDS = 30
WEIGHTS = {"draft": 3.0, "review": 1.0, "fix": 1.5}   # how the money left is shared between the calls to come
FIELDS = ("description", "quantity", "unit", "how_measured", "basis")
FINDING_AS_SOURCE = re.compile(r"\b(review(er)?|findings?)\b", re.I)
LOG_SCHEMA = "loop.log.v1"


class LoopError(Exception):
    """The folder or arguments cannot be used. The message says why, in plain English."""


# ---------------------------------------------------------------- the method (rule cards, ADR 0025; extraction optional)

METHOD_FILES = ("nrm1-v2.md", "nrm1-v2-index.tsv")    # the private extraction and its index (optional); never the PDF
METHOD_DIR = "method"                                  # where drafter and reviewer find the method, in their own folder
SKILL_METHOD = Path(__file__).resolve().parents[1] / "plugin" / "skills" / "draft-takeoff" / "method"
METHOD_MAP = SKILL_METHOD / "nrm1-map.v1.json"         # our map, in git (P71): section -> NRM codes and line ranges
METHOD_RULES = SKILL_METHOD / "nrm1-rules.v1.json"     # our rule cards, in git (P98): the method in our own words
METHOD_NOTE = ("\n\nMeasurement method: NRM 1 (RICS). The primary source is method/nrm1-rules.v1.json: one rule card "
               "per NRM element code, in our own words (unit, what to measure and how, what is deducted, included, "
               "excluded and where it goes instead, how to split). method/nrm1-map.v1.json gives each of our 15 "
               "sections its codes. Before each section, read the cards for its codes and measure to them. Optional, "
               "for a deeper check only if it is there: the full text method/nrm1-v2.md (read only a card's lines, "
               "with offset and limit) and its index method/nrm1-v2-index.tsv. Never read or extract the PDF. Give "
               "each line its nrm1_code, and say the rule in how measured in your own words with the NRM section "
               "number. No card fits: ask a question, do not guess. Never copy NRM text: it is RICS copyright. "
               "Level of detail: walk the skill's detail/items.v1.json, one line per item kind shown.")


def find_method(given: str | Path | None = None) -> Path | None:
    """The folder holding the optional NRM 1 extraction: --nrm, else BT_NRM_DIR, else resources/nrm in a parent
    folder; None when it is not on this machine (the rule cards are enough, ADR 0025). A folder given with --nrm
    that lacks the files is an error."""
    if given:
        if all((Path(given) / f).is_file() for f in METHOD_FILES):
            return Path(given)
        raise LoopError(f"--nrm {given}: the NRM 1 extraction (" + ", ".join(METHOD_FILES) + ") is not there")
    cands = [Path(os.environ["BT_NRM_DIR"])] if os.environ.get("BT_NRM_DIR") else \
        [q / "resources" / "nrm" for q in Path(__file__).resolve().parents]
    for c in cands:
        if all((c / f).is_file() for f in METHOD_FILES):
            return c
    return None


def check_cards() -> None:
    """No cards, no run: every step measures to the method (ADR 0021, ADR 0025)."""
    missing = [p.name for p in (METHOD_RULES, METHOD_MAP) if not p.is_file()]
    if missing:
        raise LoopError("the method is missing: the rule cards (" + ", ".join(missing) + ") are not in the plugin")


def put_method(src: Path | None, folder: Path) -> None:
    """Copy our cards and map (always) and the extraction (when there is one) into folder/method."""
    check_cards()
    (folder / METHOD_DIR).mkdir(exist_ok=True)
    for p in (METHOD_RULES, METHOD_MAP):
        shutil.copy2(p, folder / METHOD_DIR / p.name)
    for f in METHOD_FILES if src else ():
        shutil.copy2(src / f, folder / METHOD_DIR / f)


# ---------------------------------------------------------------- calling claude

def claude_exe(given: str | None = None) -> list[str]:
    """The claude command: --claude PATH (a .py file runs with this Python), else claude on the PATH."""
    if given:
        return [sys.executable, given] if given.endswith(".py") else [given]
    exe = shutil.which("claude")
    if not exe:
        raise LoopError("claude CLI not found: install Claude Code, or give --claude PATH")
    return [exe]


def drafter_command(claude: list[str], job_id: str, budget: float, model: str | None,
                    prompt: str | None = None) -> list[str]:
    """The same call as the evals' single pass (evals/run.py draft_command), with our claude, an optional model and
    an optional prompt (the fix round). Plugin dir, no web, no connectors."""
    from evals.run import draft_command
    cmd = claude + draft_command(job_id, budget)[1:]
    if prompt is not None:
        cmd[-1] = prompt
    cmd[-1] += METHOD_NOTE
    return cmd[:-1] + (["--model", model] if model else []) + cmd[-1:]


def reviewer_command(claude: list[str], budget: float, model: str | None, prompt: str) -> list[str]:
    """A fresh headless Claude that reads but cannot write: no plugin, no web, no connectors."""
    return claude + ["-p", "--permission-mode", "default",
                     "--allowedTools", "Read,Glob,Grep,Bash(python:*),Bash(python3:*),Bash(pdftotext:*)",
                     "--disallowedTools", "Write,Edit,NotebookEdit,WebFetch,WebSearch", "--strict-mcp-config",
                     "--output-format", "json", "--max-budget-usd", f"{budget:.2f}", "--no-session-persistence"] \
        + (["--model", model] if model else []) + [prompt]


def call(cmd: list[str], cwd: Path, timeout: float) -> dict:
    """One headless call. {'ok', 'exit', 'why', 'cost_usd', 'seconds', 'text', 'model'}. Never raises."""
    t0 = time.monotonic()
    out = {"ok": False, "exit": None, "why": "", "cost_usd": 0.0, "seconds": 0.0, "text": "", "model": []}
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=max(timeout, 1), stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        out["why"] = f"timed out after {int(timeout)} s"
    except OSError as e:
        out["why"] = f"could not start: {type(e).__name__}"
    else:
        out["exit"] = r.returncode
        try:
            res = json.loads(r.stdout)
        except (json.JSONDecodeError, TypeError):
            res = {}
        if isinstance(res, dict):
            try:
                out["cost_usd"] = float(res.get("total_cost_usd") or 0.0)
            except (TypeError, ValueError):
                pass
            out["text"] = res["result"] if isinstance(res.get("result"), str) else ""
            if isinstance(res.get("modelUsage"), dict):
                out["model"] = sorted(res["modelUsage"])
            if res.get("is_error"):
                out["why"] = "claude said it failed: " + str(res.get("subtype") or "error")
        if r.returncode != 0 and not out["why"]:
            out["why"] = f"claude exit {r.returncode}"
        out["ok"] = not out["why"]
    out["seconds"] = round(time.monotonic() - t0, 1)
    return out


# ---------------------------------------------------------------- the budget and the clock

class Budget:
    """Shares the money left across the calls still to come, by WEIGHTS; money a call does not use rolls on."""

    def __init__(self, usd: float, deadline: float):
        self.usd, self.spent, self.deadline = usd, 0.0, deadline

    def left(self) -> float:
        return max(self.usd - self.spent, 0.0)

    def seconds_left(self) -> float:
        return self.deadline - time.monotonic()

    def share(self, kind: str, to_come: list[str]) -> float:
        return self.left() * WEIGHTS[kind] / (WEIGHTS[kind] + sum(WEIGHTS[k] for k in to_come))

    def why_not(self, kind: str, to_come: list[str]) -> str | None:
        """Why a call cannot start now ('budget' or 'time'), or None."""
        if self.share(kind, to_come) < MIN_CALL_USD:
            return "budget"
        if self.seconds_left() < MIN_CALL_SECONDS:
            return "time"
        return None


def to_come(kind: str, rnd: int, max_rounds: int, single: bool) -> list[str]:
    """The calls after this one if every round goes the distance (for the budget split)."""
    if single:
        return []
    return (["review"] if kind in ("draft", "fix") else []) + ["fix", "review"] * (max_rounds - rnd)


# ---------------------------------------------------------------- reading the draft

def read_draft(job: Path) -> tuple[dict | None, list[str]]:
    """(the draft or None, its problems by the review check)."""
    p = job / "review.v1.json"
    if not p.exists():
        return None, ["no review.v1.json"]
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        return None, [f"review.v1.json is not valid JSON ({type(e).__name__})"]
    problems = validate(doc)
    if not problems and doc.get("version") != 1:
        problems = ["the loop writes version 1 (step 1)"]
    return doc, problems


def lines_by_ref(doc: dict | None) -> dict[str, dict]:
    if not isinstance(doc, dict):
        return {}
    return {ln["ref"]: ln for s in doc.get("sections", []) for ln in s.get("lines", [])
            if isinstance(ln, dict) and "ref" in ln}


def _field(line: dict, f: str):
    return line.get("source", {}).get(f) if f in ("how_measured", "basis") else line.get(f)


def _ref_key(ref: str) -> tuple:
    try:
        return tuple(int(x) for x in ref.split("."))
    except ValueError:
        return (999, ref)


def changes(old: dict | None, new: dict | None, whys: dict[str, str]) -> list[dict]:
    """What the drafter changed between two drafts, line by line: ref, field, was, now, why (from the drafter's
    loop.fixes.json, else 'not given')."""
    a, b = lines_by_ref(old), lines_by_ref(new)
    out = []
    for ref in sorted(set(a) | set(b), key=_ref_key):
        why = whys.get(ref, "not given")
        if ref not in a:
            out.append({"ref": ref, "field": "added", "was": None, "now": b[ref].get("quantity"), "why": why})
        elif ref not in b:
            out.append({"ref": ref, "field": "removed", "was": a[ref].get("quantity"), "now": None, "why": why})
        else:
            out += [{"ref": ref, "field": f, "was": _field(a[ref], f), "now": _field(b[ref], f), "why": why}
                    for f in FIELDS if _field(a[ref], f) != _field(b[ref], f)]
    return out


def source_guard(base: dict | None, new: dict) -> list[str]:
    """A reviewer finding is not a source (ADR 0018 decision 5). For each line added, or with a new quantity, since
    the last draft that passed every check: it must not cite the review as its source, and a new quantity needs
    new working. (The review check already makes every measured line cite a drawing and page, and every guess
    carry a question.)"""
    old, out = lines_by_ref(base), []
    for ref, ln in sorted(lines_by_ref(new).items(), key=lambda kv: _ref_key(kv[0])):
        before = old.get(ref)
        if before is not None and before.get("quantity") == ln.get("quantity"):
            continue
        how = str(_field(ln, "how_measured") or "")
        if FINDING_AS_SOURCE.search(how):
            out.append(f"line {ref}: how measured cites the review; a finding is not a source, cite the drawing")
        if before is not None and _field(before, "how_measured") == how and \
                _field(ln, "basis") not in NO_DRAWING_BASES:
            out.append(f"line {ref}: quantity changed from {before.get('quantity')} to {ln.get('quantity')} but "
                       "how measured did not; show the new working from the drawing")
    return out


def source_check(doc: dict, job: Path) -> dict:
    """The evals source check (open the cited page, find the cited figure), cut to what the loop needs."""
    from evals import source_check as sc
    r = sc.check_review(doc, job)
    misses = [{"ref": ln["ref"], "drawing": ln["drawing"], "page": ln["page"], "why": ln.get("why", ""),
               "not_found": [i["item"] for i in ln["items"] if i["found"] is False]}
              for ln in r["lines"] if ln["status"] == "not_found"]
    return {"share": r["share"], "cited": r["cited"], "found": r["found"], "not_found": r["not_found"],
            "no_text": r["no_text"], "misses": misses}


def sums_check(doc: dict) -> dict:
    """The evals sums check on every line: each "= r" in how measured agrees with the sum before it, and the last
    result with the quantity (within 1%). share = right / (right + wrong), as the evals count it. misses: the wrong
    lines that block ship; a wrong line that already has a question on it is counted (asked) but does not block, the
    estimator checks it anyway (P86)."""
    from evals.score import check_sum
    asked = {q.get("line_ref") for q in doc.get("questions", []) if isinstance(q, dict)}
    right, wrong, misses = 0, 0, []
    for ref, ln in sorted(lines_by_ref(doc).items(), key=lambda kv: _ref_key(kv[0])):
        q = ln.get("quantity")
        if not isinstance(q, (int, float)) or isinstance(q, bool):
            continue
        ok = check_sum(str(_field(ln, "how_measured") or ""), float(q))
        if ok is None:
            continue
        right += ok is True
        if ok is False:
            wrong += 1
            if ref not in asked:
                misses.append({"ref": ref, "quantity": q, "unit": ln.get("unit"),
                               "how_measured": _field(ln, "how_measured")})
    return {"share": round(right / (right + wrong), 4) if right + wrong else None, "checked": right + wrong,
            "right": right, "wrong": wrong, "asked": wrong - len(misses), "misses": misses}


def sum_right(line: dict | None) -> bool:
    """A line version whose working does not contradict its quantity (a right sum, or no sum to read)."""
    from evals.score import check_sum
    if not isinstance(line, dict) or not isinstance(line.get("quantity"), (int, float)):
        return False
    return check_sum(str(_field(line, "how_measured") or ""), float(line["quantity"])) is not False


def repair_sums(doc: dict, drafts: list[tuple[int, dict]]) -> tuple[list[dict], list[str]]:
    """Fail closed on wrong sums in the final draft. Each blocking line is put back from the latest earlier draft
    (one that passed every check) where its sums were right; if none, or if the result fails the review check, it
    becomes a question. Quantities are never made up. Returns (restored [{ref, round}], questions added)."""
    misses = sums_check(doc)["misses"]
    if not misses:
        return [], []
    before = copy.deepcopy(doc)
    restored, left = [], []
    for m in misses:
        old = next(((r, lines_by_ref(d)[m["ref"]]) for r, d in reversed(drafts)
                    if m["ref"] in lines_by_ref(d) and sum_right(lines_by_ref(d)[m["ref"]])), None)
        if old is None:
            left.append(m)
            continue
        for s in doc["sections"]:
            s["lines"] = [copy.deepcopy(old[1]) if ln.get("ref") == m["ref"] else ln for ln in s["lines"]]
        restored.append({"ref": m["ref"], "round": old[0]})
    if restored and validate(doc):           # a put-back line broke the file: undo, ask about every line instead
        doc.clear()
        doc.update(before)
        restored, left = [], misses
    findings = [{"where": m["ref"], "what": f"the working in how measured does not give the quantity "
                                           f"{m['quantity']} {m['unit'] or ''}".rstrip() + " (the sums do not agree)",
                 "evidence": {"drawing": "", "page": None}} for m in left]
    return restored, findings_to_questions(doc, findings, "sums check") if findings else []


# ---------------------------------------------------------------- the reviewer's reply

def parse_reviewer(text: str, rnd: int) -> dict:
    """The reviewer's JSON, checked. Bad JSON or a bad shape fails closed: fix_first, with a note."""
    def closed(note: str) -> dict:
        return {"verdict": "fix_first", "findings": [], "note": note + "; counted as fix first"}
    s = (text or "").strip()
    i, j = s.find("{"), s.rfind("}")
    if i < 0 or j < i:
        return closed("the reviewer's reply had no JSON")
    try:
        data = json.loads(s[i:j + 1])
    except json.JSONDecodeError:
        return closed("the reviewer's reply was not valid JSON")
    if not isinstance(data, dict) or data.get("verdict") not in ("ship", "fix_first") or \
            not isinstance(data.get("findings", []), list):
        return closed("the reviewer's JSON had no verdict ship or fix_first, or findings were not a list")
    findings, notes = [], []
    for f in data.get("findings", []):
        if not isinstance(f, dict) or not str(f.get("what", "")).strip():
            notes.append("a finding with no 'what' was dropped")
            continue
        ev = f.get("evidence") if isinstance(f.get("evidence"), dict) else {}
        page = ev.get("page") if isinstance(ev.get("page"), int) and not isinstance(ev.get("page"), bool) else None
        if not (ev.get("drawing") or ev.get("spec")) or page is None:
            notes.append(f"finding {len(findings) + 1} cites no drawing and page")
        evidence = {"drawing": str(ev.get("drawing") or ""), "page": page, "note": str(ev.get("note") or "")}
        if ev.get("spec"):                                 # a spec finding cites the specification (ADR 0024)
            evidence["spec"] = str(ev["spec"])
        findings.append({"id": f"R{rnd}.{len(findings) + 1}", "where": str(f.get("where", "")).strip(),
                         "kind": str(f.get("kind", "other")), "what": str(f["what"]).strip(),
                         "evidence": evidence})
    verdict = data["verdict"]
    if verdict == "ship" and findings:
        verdict = "fix_first"
        notes.append("ship with findings is not ship; counted as fix first")
    if verdict == "fix_first" and not findings:
        notes.append("fix first with no findings")
    return {"verdict": verdict, "findings": findings, "note": "; ".join(notes)}


# ---------------------------------------------------------------- prompts

def prompt_file(name: str) -> str:
    return (PROMPTS / name).read_text(encoding="utf-8")


def reviewer_prompt() -> str:
    return prompt_file(REVIEWER_RUBRIC) + ("\n\nThe drawings and any specifications are the PDF files in the current "
                                           "folder. The draft is review.v1.json in the current folder." + METHOD_NOTE.split(" Give each")[0] +
                                           " Reply with the JSON only.")


def fixer_prompt(job_id: str, rnd: int, max_rounds: int) -> str:
    return prompt_file(FIXER_PROMPT) + (f"\n\nJob {job_id}. This is round {rnd} of {max_rounds}. The findings are "
                                        "in loop.findings.json in the current folder. The drawings and any "
                                        "specifications are the PDF files there.")


# ---------------------------------------------------------------- open questions and the files

def section_of(where: str, doc: dict) -> tuple[str, str | None]:
    """(section id, line ref or None) for a finding's 'where': a line ref, a section id or number; else the last
    section (provisional sums, exclusions and assumptions)."""
    refs = {ln["ref"]: s["id"] for s in doc["sections"] for ln in s["lines"]}
    w = where.strip()
    if w in refs:
        return refs[w], w
    if w in SECTION_IDS:
        return w, None
    m = re.match(r"^(\d{1,2})(\.\d+)?$", w)
    if m and 1 <= int(m.group(1)) <= len(SECTION_IDS):
        return SECTION_IDS[int(m.group(1)) - 1], None
    return SECTION_IDS[-1], None


def findings_to_questions(doc: dict, findings: list[dict], why: str) -> list[str]:
    """Each open reviewer finding becomes a question in v1 for the estimator. Quantities are never touched."""
    ids = [int(q["id"][1:]) for q in doc["questions"] if re.fullmatch(r"Q\d+", str(q.get("id", "")))]
    nxt, added = max(ids, default=0) + 1, []
    for f in findings:
        sec, ref = section_of(f["where"], doc)
        ev = f["evidence"]
        doc_id = ev["drawing"] or ev.get("spec", "")                 # a spec finding cites S1 (ADR 0024)
        cite = (f" (see {doc_id}" + (f" page {ev['page']}" if ev["page"] else "") + ")") if doc_id else ""
        q = {"id": f"Q{nxt}", "section": sec,
             "text": f"Open after the draft check ({why}): {f['what']}{cite}. Please check.",
             "asked_in_version": 1, "answers": []}
        if ref:
            q["line_ref"] = ref
        doc["questions"].append(q)
        added.append(q["id"])
        nxt += 1
    return added


def write_draft(job: Path, doc: dict) -> None:
    (job / "review.v1.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (job / "review.md").write_text(to_markdown(doc), encoding="utf-8")
    (job / "review.csv").write_text(to_csv(doc), encoding="utf-8")
    (job / "review.xlsx").write_bytes(to_xlsx(doc))                    # the estimator's workbook (ADR 0023)


def _pop_json(path: Path):
    """Read and remove a helper file the drafter wrote; None if absent or not JSON."""
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None
    finally:
        path.unlink(missing_ok=True)


def _whys(fixes) -> dict[str, str]:
    """ref -> why, from loop.fixes.json: [{"finding", "action", "refs", "why"}]."""
    out: dict[str, str] = {}
    for f in fixes if isinstance(fixes, list) else []:
        if isinstance(f, dict) and isinstance(f.get("refs"), list):
            for ref in f["refs"]:
                out[str(ref)] = f"{f.get('finding', '')}: {f.get('why', '')}".strip(": ")
    return out


# ---------------------------------------------------------------- the loop

def review(job: Path, claude: list[str], budget: float, model: str | None, timeout: float, rnd: int,
           method: Path | None = None) -> dict:
    """The reviewer, in a temp folder holding only copies of the job's PDFs (drawings and specifications, ADR 0024),
    the draft and the method."""
    with tempfile.TemporaryDirectory(prefix="bt-reviewer-") as tmp:
        for p in sorted(job.glob("*.pdf")) + [job / "review.v1.json"]:
            shutil.copy2(p, Path(tmp) / p.name)
        put_method(method if method is not None else find_method(), Path(tmp))
        res = call(reviewer_command(claude, budget, model, reviewer_prompt()), Path(tmp), timeout)
    verdict = parse_reviewer(res["text"], rnd) if res["ok"] else \
        {"verdict": "fix_first", "findings": [], "note": f"the reviewer failed ({res['why']}); counted as fix first"}
    return {**verdict, "cost_usd": round(res["cost_usd"], 4), "seconds": res["seconds"], "model": res["model"],
            "budget_usd": round(budget, 2), "_cost": res["cost_usd"]}


def _code_findings(rnd: int, problems: list[str], source: dict | None, sums: dict | None = None) -> list[dict]:
    out = [{"id": f"C{rnd}.{n}", "where": "", "kind": "check", "what": p,
            "evidence": {"drawing": "", "page": None, "note": ""}} for n, p in enumerate(problems, start=1)]
    for n, m in enumerate((sums or {}).get("misses", []), start=1):
        out.append({"id": f"A{rnd}.{n}", "where": m["ref"], "kind": "check",
                    "what": f"line {m['ref']}: the working does not give the quantity {m['quantity']}: each '= r' in "
                            "how measured must equal the sum before it, and the last result the quantity (within "
                            "1%). Redo the whole working from the drawing", "evidence": {
                                "drawing": "", "page": None, "note": str(m["how_measured"] or "")}})
    for n, m in enumerate((source or {}).get("misses", []), start=1):
        out.append({"id": f"S{rnd}.{n}", "where": m["ref"], "kind": "source_check",
                    "what": f"line {m['ref']}: the cited items {m['not_found']} were not found on {m['drawing']} "
                            f"page {m['page']}", "evidence": {"drawing": m["drawing"], "page": m["page"],
                                                              "note": m["why"]}})
    return out


def run(job: Path, single: bool = False, budget_usd: float = 3.0, max_rounds: int = MAX_ROUNDS,
        timeout: float = 1700, model: str | None = None, claude: list[str] | None = None,
        job_id: str | None = None, nrm: str | Path | None = None) -> dict:
    """Run the loop on one job folder; write the draft and loop.log.json there; return the log."""
    job = Path(job)
    check_cards()
    method = find_method(nrm)
    if not job.is_dir():
        raise LoopError(f"{job}: not a folder")
    if not list(job.glob("*.pdf")):
        raise LoopError(f"{job}: no drawing PDFs")
    if (job / "review.v1.json").exists():
        raise LoopError(f"{job}: already has review.v1.json; the loop starts from the drawings only")
    if max_rounds < 1 or budget_usd <= 0:
        raise LoopError("--max-rounds must be 1 or more, and --max-budget-usd above 0")
    claude = claude or claude_exe()
    put_method(method, job)
    job_id = job_id or (job.parent.name if job.name in ("loop", "single") else job.name)
    max_rounds = 1 if single else max_rounds
    t0 = time.monotonic()
    bud = Budget(budget_usd, t0 + timeout)
    log = {"schema": LOG_SCHEMA, "started": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "single_pass": single, "max_rounds": max_rounds, "budget_usd": budget_usd,
           "reviewer_rubric": None if single else REVIEWER_RUBRIC, "fixer_prompt": None if single else FIXER_PROMPT,
           "model_asked": model or "default", "method": "NRM 1 rule cards (" + METHOD_RULES.name + ")" + (" and extraction v2" if method else ", no extraction"), "rounds": 0, "verdict": "fix_first", "stopped": "", "ok": False,
           "cost_usd": 0.0, "seconds": 0.0, "source_share_first": None, "source_share_last": None,
           "sums_share_first": None, "sums_share_last": None, "sums_restored": [], "sums_questions": [],
           "questions_added": [], "restored_round": None, "round_log": []}
    prev = good = None                    # the last draft that read, and the last that passed every check
    drafts: list[tuple[int, dict]] = []   # every draft that passed every check, by round (to put lines back)
    good_round, open_findings, open_round = None, [], None
    for rnd in range(1, max_rounds + 1):
        kind = "draft" if rnd == 1 else "fix"
        stop = bud.why_not(kind, to_come(kind, rnd, max_rounds, single))
        if stop:
            log["stopped"] = stop
            break
        log["rounds"] = rnd
        entry: dict = {"round": rnd, "drafter": {}, "problems": [], "source": None, "sums": None, "reviewer": None,
                       "changes": []}
        log["round_log"].append(entry)
        share = bud.share(kind, to_come(kind, rnd, max_rounds, single))
        prompt = None if kind == "draft" else fixer_prompt(job_id, rnd, max_rounds)
        res = call(drafter_command(claude, job_id, share, model, prompt), job, bud.seconds_left())
        bud.spent += res["cost_usd"]
        (job / "loop.findings.json").unlink(missing_ok=True)
        fixes = _pop_json(job / "loop.fixes.json")
        entry["drafter"] = {"kind": kind, "ok": res["ok"], "why": res["why"], "cost_usd": round(res["cost_usd"], 4),
                            "seconds": res["seconds"], "model": res["model"], "budget_usd": round(share, 2)}
        if fixes is not None:
            entry["fixes"] = fixes
        doc, problems = read_draft(job)
        if doc is None and good is not None:          # the fix lost the file: put the last good draft back
            (job / "review.v1.json").write_text(json.dumps(good, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        if doc is not None and not problems:
            entry["changes"] = changes(prev, doc, _whys(fixes)) if prev is not None else []
            prev = doc
            problems = source_guard(good, doc) if good is not None else []
        entry["problems"] = problems
        if doc is not None and not problems:
            entry["source"] = source_check(doc, job)
            if log["source_share_first"] is None:
                log["source_share_first"] = entry["source"]["share"]
            log["source_share_last"] = entry["source"]["share"]
            entry["sums"] = sums_check(doc)
            if log["sums_share_first"] is None:
                log["sums_share_first"] = entry["sums"]["share"]
            log["sums_share_last"] = entry["sums"]["share"]
            good, good_round = copy.deepcopy(doc), rnd
            drafts.append((rnd, copy.deepcopy(doc)))
        if good is None and doc is None and rnd == 1:
            log["stopped"] = "drafter_failed"
            break
        findings = _code_findings(rnd, problems, entry["source"], entry["sums"])
        sums_wrong = bool(entry["sums"] and entry["sums"]["misses"])    # blocks ship like a check problem
        if single:
            log["verdict"] = "ship" if not problems and not sums_wrong else "fix_first"
            log["stopped"] = "single_pass"
            break
        if not problems and not sums_wrong:
            stop = bud.why_not("review", to_come("review", rnd, max_rounds, single))
            if stop:
                log["stopped"] = stop
                break
            rv = review(job, claude, bud.share("review", to_come("review", rnd, max_rounds, single)), model,
                        bud.seconds_left(), rnd, method)
            bud.spent += rv.pop("_cost")
            entry["reviewer"] = rv
            open_findings, open_round = rv["findings"], rnd
            findings = rv["findings"] + findings
            if rv["verdict"] == "ship":
                log["verdict"], log["stopped"] = "ship", "ship"
                break
        if rnd < max_rounds:
            (job / "loop.findings.json").write_text(json.dumps(
                {"round": rnd, "findings": findings,
                 "rule": "A finding is not a source. Fix only from the drawings, or ask a question."},
                indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    else:
        log["stopped"] = log["stopped"] or "max_rounds"
    (job / "loop.findings.json").unlink(missing_ok=True)
    log["cost_usd"] = round(bud.spent, 4)
    final, problems = read_draft(job)
    if good is not None and (problems or final != good or good_round != log["rounds"]):
        final, problems = good, []         # the last draft failed a check: keep the last one that passed
        if good_round != log["rounds"]:
            log["restored_round"] = good_round
    if final is not None and not problems:
        log["sums_restored"], log["sums_questions"] = repair_sums(final, drafts)
        log["questions_added"] = list(log["sums_questions"])
        if log["verdict"] != "ship" and open_findings:
            why = {"max_rounds": f"{max_rounds} rounds done", "budget": "budget spent",
                   "time": "time up"}.get(log["stopped"], "loop stopped")
            log["questions_added"] += findings_to_questions(final, open_findings, f"reviewer round {open_round}, {why}")
        write_draft(job, final)
        log["ok"] = not validate(final)
    else:
        log["why"] = "; ".join(problems[:5]) or "no draft"
    log["seconds"] = round(time.monotonic() - t0, 1)
    (job / "loop.log.json").write_text(json.dumps(log, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return log


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m takeoff.loop", description=__doc__.splitlines()[0])
    ap.add_argument("job", help="the job folder: the drawing and specification PDFs only")
    ap.add_argument("--single-pass", action="store_true", help="drafter and checks once, no reviewer")
    ap.add_argument("--max-budget-usd", type=float, default=3.0, help="USD cap for the whole loop (default 3.00)")
    ap.add_argument("--max-rounds", type=int, default=MAX_ROUNDS, help=f"default {MAX_ROUNDS} (ADR 0018)")
    ap.add_argument("--timeout", type=float, default=1700, help="seconds for the whole loop (default 1700)")
    ap.add_argument("--model", help="the model for drafter and reviewer (default: Claude Code's)")
    ap.add_argument("--claude", help="the claude command (default: claude on the PATH; a .py runs with Python)")
    ap.add_argument("--nrm", help="folder with the optional NRM 1 extraction (default: BT_NRM_DIR, else resources/nrm above; "
                    "without it the rule cards alone are used)")
    ap.add_argument("--job-id", help="the job id in the drafter's prompt (default: the folder name)")
    a = ap.parse_args(argv)
    try:
        log = run(Path(a.job), a.single_pass, a.max_budget_usd, a.max_rounds, a.timeout, a.model,
                  claude_exe(a.claude), a.job_id, a.nrm)
    except LoopError as e:
        print(e, file=sys.stderr)
        return 2
    print(f"{log['rounds']} round(s), verdict {log['verdict']}, stopped: {log['stopped']}, "
          f"cost ${log['cost_usd']:.2f}, {log['seconds']:.0f} s, questions added: {len(log['questions_added'])}")
    if not log["ok"]:
        print(f"no valid review.v1.json: {log.get('why', '')}", file=sys.stderr)
    return 0 if log["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())