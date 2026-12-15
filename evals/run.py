"""The eval runner (W1.16, ADR 0017, ADR 0018). Runs on Florin's laptop, against a golden folder outside the repo.

    python -m evals.run --golden FOLDER [--single-pass] [--plain] [--external NAME] [--dry-run] [--holdout] [--out FOLDER]
                        [--job F-nnn]                     # only these jobs of the set (a smoke test)

The golden folder, one subfolder per job, each named with an opaque id (F-001, F-002 ...):

    FOLDER/columns.json                 the default column map for the firms' take-offs (see evals/importer.py)
    FOLDER/F-001/*.pdf                  the drawings (or in FOLDER/F-001/drawings/)
    FOLDER/F-001/takeoff.csv            the firm's take-off (or takeoff.xlsx), and optionally its own columns.json
    FOLDER/F-001/external/NAME/         another agent's take-off for this job: review.v1.json, or takeoff.csv/.xlsx
    FOLDER/holdout.json                 written on the first run: the split, made once with a fixed seed
    FOLDER/golden.vN.json               the golden list (tools/golden_build.py); its "left_out" jobs are skipped:
                                        not split, not run, not scored, not counted (only how many, in the report)

Contestants, each scored the same way against the firm's take-off:

- loop:   the drafter and reviewer loop, up to 3 rounds (ADR 0018), run with the loop command (--loop-cmd).
- single: the same, with --single-pass. If the loop command is not there yet, the draft-takeoff skill headless.
- plain:  Claude with the drawings and one plain prompt, as the customer does it (--plain): headless claude -p, the
          prompt from evals/prompts/plain.v1.md, no skill, no plugin, no method files. Its takeoff.csv (columns
          section, description, quantity, unit) is scored on its lines only, like an external spreadsheet.
- NAME:   an external take-off (--external NAME, repeatable). A review.v1.json is scored in full; a spreadsheet
          through the column map, on its lines only (coverage, quantity, missed, added).

By default loop and single run; --single-pass runs single only; --plain adds plain to either. A loop-versus-single
table shows, job by job, whether the reviewer helps; plain-against-loop and plain-against-single tables show whether
our agent beats the plain prompt. --dry-run drafts nothing: loop and single score a review.v1.json already in the job
folder (F-001/loop/ or F-001/single/ first, else F-001/), and a job without one counts as not drafted. Failed runs
are counted, never dropped: a failed draft found none of the firm's lines. Runs go to --out (default
~/bt-eval-runs/<time>), which must be outside the golden folder and the repo, so the drafter never sees the firm's
take-off. The report (report.json and report.md under --out) holds opaque job ids and numbers only (ADR 0017
decision 4).
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import random
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from takeoff.files import load

from . import importer, match, score, source_check

REPO = Path(__file__).resolve().parents[1]
SEED = 20261203
HOLDOUT_SHARE = 0.25
JOB_RE = re.compile(r"^F-\d{3,}$")
TAKEOFF_NAMES = ("takeoff.csv", "takeoff.xlsx")
PLAIN_PROMPT = Path(__file__).resolve().parent / "prompts" / "plain.v1.md"
PLAIN_COLUMNS = ("section", "description", "quantity", "unit")     # the columns the plain prompt asks for
PLAIN_TOOLS = "Read,Write,Glob,Bash(python:*),Bash(pdftotext:*)"


DEFAULT_RUNS = Path.home() / "bt-eval-runs"


class RunError(Exception):
    """The golden folder cannot be used. The message says why, in plain English."""


# ---------------------------------------------------------------- the golden folder

def _inside(p: Path, folder: Path) -> bool:
    p, folder = p.resolve(), folder.resolve()
    return p == folder or folder in p.parents


def check_out(out: Path, golden: Path) -> None:
    """The drafter works in --out, so --out must not be inside the golden folder (it would see the firm's take-off,
    the answer key) nor inside the repo."""
    if _inside(out, golden):
        raise RunError("--out must be outside the golden folder: the drafter must not see the firm's take-off")
    if _inside(out, REPO):
        raise RunError("--out must be outside the repo folder (ADR 0017 decision 1)")


def find_jobs(golden: Path) -> list[str]:
    if not golden.is_dir():
        raise RunError(f"{golden}: not a folder")
    if REPO in golden.resolve().parents or golden.resolve() == REPO:
        raise RunError("the golden folder must be outside the repo folder (ADR 0017 decision 1)")
    jobs, bad = [], []
    for p in sorted(golden.iterdir()):
        if p.is_dir():
            (jobs if JOB_RE.match(p.name) else bad).append(p.name)
    if bad:
        raise RunError(f"job folders must be named with an opaque id like F-001; rename: {', '.join(bad)}")
    if not jobs:
        raise RunError(f"{golden}: no job folders (F-001, F-002 ...)")
    return jobs


GOLDEN_LIST_RE = re.compile(r"^golden\.v(\d+)\.json$")


def left_out(golden: Path) -> list[str]:
    """Jobs the golden list leaves out of every run and report: "left_out" in the newest golden.vN.json, a list of
    {"id": "F-016", "why": "..."} (for example a reference with no measured lines). Their files stay in the golden
    folder. No golden list, or none listed: none left out."""
    lists = sorted(((int(m.group(1)), p) for p in golden.glob("golden.v*.json")
                    if (m := GOLDEN_LIST_RE.match(p.name))), key=lambda t: t[0])
    if not lists:
        return []
    try:
        entries = json.loads(lists[-1][1].read_text()).get("left_out", [])
        ids = [e["id"] for e in entries]
    except (ValueError, TypeError, KeyError, AttributeError):
        raise RunError(f"{lists[-1][1].name}: left_out must be a list of {{\"id\": \"F-nnn\", \"why\": \"...\"}}")
    bad = [i for i in ids if not isinstance(i, str) or not JOB_RE.match(i)]
    if bad:
        raise RunError(f"{lists[-1][1].name}: left_out ids must look like F-001: {', '.join(map(str, bad))}")
    return sorted(set(ids))


def split(golden: Path, jobs: list[str]) -> dict:
    """The holdout split, made once with SEED and kept in holdout.json. Never redrawn here: a new split is a new
    version, made by hand (ADR 0007 item 12)."""
    path = golden / "holdout.json"
    if path.exists():
        return json.loads(path.read_text())
    order = sorted(jobs)
    random.Random(SEED).shuffle(order)
    k = round(len(order) * HOLDOUT_SHARE) if len(order) >= 4 else 0
    data = {"version": 1, "seed": SEED, "made": dt.date.today().isoformat(),
            "holdout": sorted(order[:k]), "work": sorted(order[k:])}
    path.write_text(json.dumps(data, indent=2) + "\n")
    return data


def drawings_of(job_dir: Path) -> list[Path]:
    sub = job_dir / "drawings"
    return sorted((sub if sub.is_dir() else job_dir).glob("*.pdf"))


def firm_takeoff(golden: Path, job_dir: Path, ideal: bool = False) -> tuple[Path, dict]:
    """The firm's take-off and its column map. Scorers get it only from an approved drawings-only set (ADR 0073);
    ideal=True is for the two readers of the ideal set itself: the drawn tagger and the drawn-set builder."""
    if not ideal:
        from evals import drawn_set
        try:
            drawn_set.require(golden, job_dir.name)
        except drawn_set.NotDrawnSet as e:
            raise RunError(str(e)) from e
    files = [job_dir / n for n in TAKEOFF_NAMES if (job_dir / n).exists()]
    if not files:
        raise RunError(f"{job_dir.name}: no takeoff.csv or takeoff.xlsx")
    cm = job_dir / "columns.json" if (job_dir / "columns.json").exists() else golden / "columns.json"
    if not cm.exists():
        raise RunError(f"{job_dir.name}: no columns.json in the job folder or the golden folder")
    return files[0], importer.load_map(cm)


# ---------------------------------------------------------------- drafting

DEFAULT_LOOP = ["python", "-m", "takeoff.loop"]           # the loop command agreed with the take-off builder (W2.7)


def loop_available(loop_cmd: list[str]) -> bool:
    if loop_cmd != DEFAULT_LOOP:
        return True
    return (REPO / "takeoff" / "loop.py").exists()


def loop_command(loop_cmd: list[str], job_dir: Path, single: bool, budget: float) -> list[str]:
    cmd = [sys.executable if c == "python" else c for c in loop_cmd] + [str(job_dir)]
    return cmd + (["--single-pass"] if single else []) + ["--max-budget-usd", f"{budget:.2f}"]


def draft_command(job_id: str, budget: float) -> list[str]:
    prompt = (f"Use the draft-takeoff skill to draft a take-off for job {job_id}. The drawings and any specifications "
              "are the PDF files in the current folder. Save review.v1.json, review.md and review.csv in the current "
              "folder. Work on your own: there is no one to answer questions, so write them into the file.")
    return ["claude", "-p", "--plugin-dir", str(REPO / "plugin"), "--permission-mode", "acceptEdits",
            "--allowedTools", "Read,Write,Edit,Glob,Grep,Bash(python:*),Bash(python3:*),Bash(pdftotext:*)",
            "--disallowedTools", "WebFetch,WebSearch", "--strict-mcp-config",       # no web, no connectors
            "--output-format", "json", "--max-budget-usd", f"{budget:.2f}", "--no-session-persistence", prompt]


def _run(cmd: list[str], cwd: Path, timeout: float) -> tuple[int | None, str]:
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return None, f"timed out after {int(timeout)} s"
    except OSError as e:
        return None, f"could not start: {type(e).__name__}"
    return r.returncode, r.stdout


def draft(job_id: str, work: Path, budget: float, timeout: float) -> dict:
    """One pass of the skill, headless, in the work folder. {'ok', 'why', 'cost_usd'}"""
    exe = shutil.which("claude")
    if not exe:
        return {"ok": False, "why": "claude CLI not found", "cost_usd": 0.0}
    code, stdout = _run([exe] + draft_command(job_id, budget)[1:], work, timeout)
    if code is None:
        return {"ok": False, "why": stdout, "cost_usd": 0.0}
    try:
        out = json.loads(stdout)
    except json.JSONDecodeError:
        out = {}
    cost = float(out.get("total_cost_usd") or 0.0) if isinstance(out, dict) else 0.0
    if not (work / "review.v1.json").exists():
        return {"ok": False, "why": f"no review.v1.json (claude exit {code})", "cost_usd": cost}
    return {"ok": True, "why": "", "cost_usd": cost}


def plain_prompt() -> str:
    """The plain prompt, as a builder would type it. One line: whitespace is closed up so it passes safely as one
    argument (claude.cmd on Windows)."""
    return " ".join(PLAIN_PROMPT.read_text(encoding="utf-8").split())


def plain_command(budget: float) -> list[str]:
    """Claude as the customer uses it: the drawings and one prompt. No --plugin-dir, no skill, no method files;
    no web, no connectors (the same isolation as single)."""
    return ["claude", "-p", "--permission-mode", "acceptEdits", "--allowedTools", PLAIN_TOOLS,
            "--disallowedTools", "WebFetch,WebSearch", "--strict-mcp-config",
            "--output-format", "json", "--max-budget-usd", f"{budget:.2f}", "--no-session-persistence",
            plain_prompt()]


def run_plain(work: Path, budget: float, timeout: float, claude: list[str] | None = None) -> dict:
    """The plain prompt, headless, in the work folder (a copy of the drawings only).
    {'ok', 'why', 'plain': {'cost_usd', 'seconds', 'turns'}}"""
    if claude is None:
        exe = shutil.which("claude")
        if not exe:
            return {"ok": False, "why": "claude CLI not found", "plain": {"cost_usd": 0.0, "seconds": 0.0}}
        claude = [exe]
    t0 = time.monotonic()
    code, stdout = _run(claude + plain_command(budget)[1:], work, timeout)
    meta = {"cost_usd": 0.0, "seconds": round(time.monotonic() - t0, 1)}
    try:
        out = json.loads(stdout) if code is not None else {}
    except json.JSONDecodeError:
        out = {}
    if isinstance(out, dict):
        try:
            meta["cost_usd"] = round(float(out.get("total_cost_usd") or 0.0), 4)
        except (TypeError, ValueError):
            pass
        if isinstance(out.get("num_turns"), int):
            meta["turns"] = out["num_turns"]
    if code is None:
        return {"ok": False, "why": f"claude {stdout}", "plain": meta}
    if not (work / "takeoff.csv").exists():
        return {"ok": False, "why": f"no takeoff.csv (claude exit {code})", "plain": meta}
    return {"ok": True, "why": "", "plain": meta}


def plain_lines(csv_path: Path) -> list[dict]:
    """The plain take-off through the importer, with the fixed column map. Header names are found without regard
    to case or spaces; section is optional (free text, so it pairs with any section)."""
    rows = importer.read_rows(csv_path)
    if not rows:
        raise importer.TakeoffImportError("takeoff.csv: no header row")
    header = {h.strip().lower(): h.strip() for h in rows[0] if h.strip()}
    cols = {f: header[f] for f in PLAIN_COLUMNS if f in header}
    missing = [f for f in PLAIN_COLUMNS[1:] if f not in cols]
    if missing:
        raise importer.TakeoffImportError(f"takeoff.csv: no column called {missing[0]!r}")
    lines = importer.import_takeoff(csv_path, {"columns": cols})["lines"]
    if {"line_id", "measures", "layer", "node"} & set(header):   # the key from draft to score (ADR 0052, 0055)
        key = {f"R{n}": row for n, row in enumerate(rows[1:], start=2)}
        names = [h.strip().lower() for h in rows[0]]
        for ln in lines:
            row = dict(zip(names, key.get(ln["ref"]) or []))
            ln["line_id"] = (row.get("line_id") or "").strip() or None
            ln["cells"] = parse_cells(row.get("measures") or "")
            ln["layer"] = (row.get("layer") or "").strip() or None
            ln["node"] = (row.get("node") or "").strip() or None
    return lines


def parse_cells(text: str) -> dict[str, float]:
    """'ceiling_dry.ff=201.44; ceiling_dry.sf=14.39' -> {cell: value}; a cell without a number is left out."""
    out = {}
    for part in text.split(";"):
        k, _, v = part.strip().partition("=")
        try:
            out[k.strip()] = float(v)
        except ValueError:
            continue
    return out


def run_loop(loop_cmd: list[str], work: Path, single: bool, budget: float, timeout: float) -> dict:
    """The ADR 0018 loop on the work folder. Reads only numbers from loop.log.json."""
    code, msg = _run(loop_command(loop_cmd, work, single, budget), REPO, timeout)
    log = {}
    if (work / "loop.log.json").exists():
        try:
            log = json.loads((work / "loop.log.json").read_text())
        except json.JSONDecodeError:
            log = {}
    meta = {k: log.get(k) for k in ("rounds", "verdict", "cost_usd", "seconds")
            if isinstance(log.get(k), (int, float)) or (k == "verdict" and log.get(k) in ("ship", "fix_first"))}
    if code is None:
        return {"ok": False, "why": f"loop {msg}", "loop": meta}
    if code != 0 or not (work / "review.v1.json").exists():
        return {"ok": False, "why": f"loop exit {code}" + ("" if (work / "review.v1.json").exists()
                                                            else ", no review.v1.json"), "loop": meta}
    return {"ok": True, "why": "", "loop": meta}


# ---------------------------------------------------------------- one job, one contestant

def _score_review(work: Path, firm: list[dict]) -> dict:
    try:
        review = load(work / "review.v1.json")
    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        return {"status": "failed", "stage": "draft", "why": "review.v1.json is not valid JSON"}
    valid = not score.validate(review)
    paired = match.match(match.our_lines(review), firm) if valid else \
        {"pairs": [], "missed": [t["ref"] for t in firm], "added": []}
    sources = source_check.check_review(review, work) if isinstance(review, dict) and "header" in review else None
    scores = score.score_job(review, firm, paired, sources)
    (work / "match.json").write_text(json.dumps(paired, indent=1) + "\n")       # stays on the laptop
    return {"status": "scored", **scores}


def run_contestant(golden: Path, job_id: str, who: str, firm: list[dict], pdfs: list[Path], out: Path,
                   dry_run: bool, budget: float, timeout: float, loop_cmd: list[str],
                   claude: list[str] | None = None) -> dict:
    job_dir = golden / job_id
    work = out / job_id / who
    work.mkdir(parents=True, exist_ok=True)
    for p in pdfs:
        shutil.copy2(p, work / p.name)
    extra: dict = {}
    if who == "plain":
        if dry_run:
            given = job_dir / "plain" / "takeoff.csv"
            if not given.exists():
                return {"status": "failed", "stage": "draft", "why": "dry run: no plain/takeoff.csv in the job folder"}
            shutil.copy2(given, work / "takeoff.csv")
        else:
            r = run_plain(work, budget, timeout, claude)
            extra = {"plain": r["plain"]}
            if not r["ok"]:
                return {"status": "failed", "stage": "draft", "why": r["why"], **extra}
        try:
            ours = plain_lines(work / "takeoff.csv")
        except (importer.TakeoffImportError, OSError, ValueError) as e:     # its own file: a failed draft, counted
            return {"status": "failed", "stage": "draft", "why": _plain(e, work), **extra}
        kept = [ln for ln in ours if ln["unit"]]
        paired = match.match(kept, firm)
        (work / "match.json").write_text(json.dumps(paired, indent=1) + "\n")
        return {"status": "scored", "lines_only": True, "unit_not_mapped": len(ours) - len(kept),
                **score.score_lines(kept, firm, paired), **extra}
    if who in ("loop", "single"):
        if dry_run:
            given = next((p for p in (job_dir / who / "review.v1.json", job_dir / "review.v1.json") if p.exists()),
                         None)
            if not given:
                return {"status": "failed", "stage": "draft", "why": "dry run: no review.v1.json in the job folder"}
            shutil.copy2(given, work / "review.v1.json")
        elif loop_available(loop_cmd):
            r = run_loop(loop_cmd, work, who == "single", budget, timeout)
            extra = {"loop": r["loop"]}
            if not r["ok"]:
                return {"status": "failed", "stage": "draft", "why": r["why"], **extra}
        elif who == "single":
            r = draft(job_id, work, budget, timeout)
            extra = {"cost_usd": round(r["cost_usd"], 4), "drafted_by": "skill, one pass (no loop yet)"}
            if not r["ok"]:
                return {"status": "failed", "stage": "draft", "why": r["why"], **extra}
        else:
            return {"status": "failed", "stage": "draft", "why": "the loop is not there yet (W2.7)"}
        return {**_score_review(work, firm), **extra}
    ext = job_dir / "external" / who
    if (ext / "review.v1.json").exists():
        shutil.copy2(ext / "review.v1.json", work / "review.v1.json")
        return _score_review(work, firm)
    sheets = [ext / n for n in TAKEOFF_NAMES if (ext / n).exists()]
    if not sheets:
        return {"status": "failed", "stage": "draft", "why": "no external take-off for this job"}
    cm = next((p for p in (ext / "columns.json", job_dir / "columns.json", golden / "columns.json") if p.exists()),
              None)
    try:
        theirs = importer.import_takeoff(sheets[0], importer.load_map(cm))["lines"] if cm else None
    except (importer.TakeoffImportError, OSError, ValueError) as e:
        return {"status": "failed", "stage": "import", "why": _plain(e, ext)}
    if theirs is None:
        return {"status": "failed", "stage": "import", "why": "no columns.json for the external take-off"}
    theirs = [ln for ln in theirs if ln["unit"]]
    paired = match.match(theirs, firm)
    (work / "match.json").write_text(json.dumps(paired, indent=1) + "\n")
    return {"status": "scored", "lines_only": True, **score.score_lines(theirs, firm, paired)}


def run_job(golden: Path, job_id: str, out: Path, contestants: list[str], dry_run: bool, budget: float,
            timeout: float, loop_cmd: list[str], claude: list[str] | None = None) -> dict:
    job_dir = golden / job_id
    try:
        takeoff_file, colmap = firm_takeoff(golden, job_dir)
        firm = importer.import_takeoff(takeoff_file, colmap)
    except (RunError, importer.TakeoffImportError, OSError, ValueError) as e:
        failed = {"status": "failed", "stage": "import", "why": _plain(e, job_dir)}
        return {who: dict(failed) for who in contestants}
    pdfs = drawings_of(job_dir)
    res = {}
    for who in contestants:
        r = run_contestant(golden, job_id, who, firm["lines"], pdfs, out, dry_run, budget, timeout, loop_cmd,
                           claude)
        if r["status"] == "failed" and r["stage"] == "draft":
            r["firm_lines"] = len(firm["lines"])               # counts in coverage and missed (score.total)
        if r["status"] == "scored":
            r = {"status": "scored", "drawings": len(pdfs), "import_problems": len(firm["problems"]),
                 **{k: v for k, v in r.items() if k != "status"}}
        res[who] = r
    return res


def _plain(e: Exception, job_dir: Path) -> str:
    """An error message with no firm text: the kind of problem only."""
    msg = str(e)
    if isinstance(e, importer.TakeoffImportError):
        return msg.split(":")[0] + ": " + ("column not found" if "no column" in msg else "cannot read")
    return type(e).__name__


# ---------------------------------------------------------------- the report

def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _git_head() -> str:
    r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO, capture_output=True, text=True)
    return r.stdout.strip() or "unknown"


def run(golden: Path, out: Path | None = None, dry_run: bool = False, holdout: bool = False,
        budget: float = 3.0, timeout: float = 1800, single_pass: bool = False, externals: list[str] = (),
        loop_cmd: list[str] | None = None, only: list[str] = (), plain: bool = False,
        claude: list[str] | None = None, loop_only: bool = False) -> dict:
    golden = Path(golden).expanduser()
    loop_cmd = list(loop_cmd or DEFAULT_LOOP)
    bad = [e for e in externals if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", e) or e in ("loop", "single", "plain")]
    if bad:
        raise RunError(f"external names are letters, digits, - and _ (not loop, single or plain): {', '.join(bad)}")
    if single_pass and loop_only:
        raise RunError("--single-pass and --loop-only cannot go together")
    mine = ["single"] if single_pass else ["loop"] if loop_only else ["loop", "single"]
    contestants = mine + (["plain"] if plain else []) + list(externals)
    skipped = left_out(golden)
    jobs = [j for j in find_jobs(golden) if j not in skipped]
    sp = split(golden, jobs)
    chosen = [j for j in (sp["holdout"] if holdout else sp["work"]) if j not in skipped]
    if only:                                                  # a few jobs of the chosen set (a smoke test)
        stray = sorted(set(only) - set(chosen))
        if stray:
            raise RunError(f"--job must be in the {'holdout' if holdout else 'work'} set: {', '.join(stray)}")
        chosen = [j for j in chosen if j in only]
    unsplit = sorted(set(jobs) - set(sp["holdout"]) - set(sp["work"]))
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = Path(out).expanduser() if out else DEFAULT_RUNS / stamp
    check_out(out, golden)
    out.mkdir(parents=True, exist_ok=True)
    results = {j: run_job(golden, j, out, contestants, dry_run, budget, timeout, loop_cmd, claude) for j in chosen}
    by_who = {who: {j: results[j][who] for j in chosen} for who in contestants}
    report = {
        "run": {"at": stamp, "repo": _git_head(), "dry_run": dry_run, "set": "holdout" if holdout else "work",
                "contestants": contestants, "loop_available": loop_available(loop_cmd),
                "holdout_file_sha256": _sha(golden / "holdout.json"), "words_version": match.Words.load().version,
                "tolerance": score.TOLERANCE, "source_min_share": source_check.MIN_SHARE,
                "jobs_in_set": len(chosen), "only": sorted(only), "jobs_not_in_split": unsplit, "jobs_left_out": len(skipped)},
        "jobs": results,
        "total": {who: score.total(by_who[who]) | _spend(by_who[who]) for who in contestants},
    }
    if plain:
        report["run"]["plain_prompt"] = {"file": PLAIN_PROMPT.name, "sha256": _sha(PLAIN_PROMPT)}
    for a, b in PAIRS:
        if a in contestants and b in contestants:
            report[f"{a}_vs_{b}"] = score.paired(by_who[a], by_who[b])
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    (out / "report.md").write_text(to_markdown(report))
    return report


PAIRS = (("loop", "single"), ("plain", "loop"), ("plain", "single"))
PAIR_TITLES = {"loop_vs_single": ("Loop against single pass", "Loop", "Single"),
               "plain_vs_loop": ("Plain prompt against loop", "Plain", "Loop"),
               "plain_vs_single": ("Plain prompt against single pass", "Plain", "Single")}


def _meta(j: dict) -> dict:
    """Cost and seconds of one job's run: from the loop log, the plain run or the skill fallback."""
    m = j.get("loop") or j.get("plain") or {}
    return {"cost_usd": m.get("cost_usd", j.get("cost_usd")), "seconds": m.get("seconds")}


def _spend(jobs: dict[str, dict]) -> dict:
    """Cost and seconds added up over the jobs that report them (failed runs too: they were paid for)."""
    ms = [_meta(j) for j in jobs.values()]
    cost = [m["cost_usd"] for m in ms if isinstance(m["cost_usd"], (int, float))]
    secs = [m["seconds"] for m in ms if isinstance(m["seconds"], (int, float))]
    return {"cost_usd": round(sum(cost), 4) if cost else None, "seconds": round(sum(secs), 1) if secs else None}


def _money(j: dict) -> str:
    m = j if "jobs_scored" in j else _meta(j)
    parts = ([f"${m['cost_usd']:.2f}"] if isinstance(m.get("cost_usd"), (int, float)) else []) + \
            ([f"{m['seconds']:.0f} s"] if isinstance(m.get("seconds"), (int, float)) else [])
    return ", ".join(parts)


def _pct(s: dict | None) -> str:
    if not s or s.get("value") is None:
        return f"- (n={s['n'] if s else 0})"
    return f"{s['value'] * 100:.0f}% (n={s['n']})"


def _row(label: str, j: dict) -> str:
    if j.get("status") == "failed":
        return f"| {label} | failed at {j['stage']}: {j['why']} | | | | | | | | {_money(j)} |"
    if "jobs_scored" in j:
        status = f"{j['jobs_scored']} scored, {j['jobs_failed']} failed"
    else:
        status = "scored, lines only" if j.get("lines_only") else \
            "scored" + ("" if j["schema_valid"] else ", schema not valid")
        if j.get("loop", {}).get("rounds") is not None:
            status += f", {j['loop']['rounds']} round(s)"
    guessed = j.get("asked_vs_guessed", {}).get("guessed_lines", "")
    return (f"| {label} | {status} | {_pct(j['coverage'])} | {_pct(j['quantity_within_tolerance'])} | "
            f"{_pct(j['missed'])} | {_pct(j['added'])} | {_pct(j.get('source_confirmed')) if 'source_confirmed' in j else ''} | "
            f"{_pct(j['arithmetic']) if 'arithmetic' in j else ''} | {guessed} | {_money(j)} |")


def to_markdown(report: dict) -> str:
    r = report["run"]
    lines = [f"# Eval run {r['at']}", "",
             f"Repo {r['repo']}. Set: {r['set']}, {r['jobs_in_set']} jobs{' (only ' + ', '.join(r['only']) + ')' if r.get('only') else ''}. Dry run: {'yes' if r['dry_run'] else 'no'}. "
             f"Contestants: {', '.join(r['contestants'])}.", "Opaque job ids and numbers only."]
    head = ["| Job | Status | Coverage | Qty in tolerance | Missed | Added | Source found | Sums right | Guessed lines "
            "| Cost, time |", "|---|---|---|---|---|---|---|---|---|---|"]
    for who in r["contestants"]:
        lines += ["", f"## {who}", ""] + head
        lines += [_row(jid, report["jobs"][jid][who]) for jid in report["jobs"]]
        lines.append(_row("**Total**", report["total"][who]))
    for name, (title, a, b) in PAIR_TITLES.items():
        if name not in report:
            continue
        p = report[name]
        lines += ["", f"## {title} ({p['jobs']} jobs scored by both)", "",
                  f"| Score | {a} better | {a} worse | Same | {a} | {b} |", "|---|---|---|---|---|---|"]
        for key in score.PAIRED_KEYS:
            q = p[key]
            if name != "loop_vs_single" and q["a"]["n"] == 0 and not q["better"] + q["worse"] + q["same"]:
                continue                                      # plain has no sources or sums to compare
            lines.append(f"| {key.replace('_', ' ')} | {q['better']} | {q['worse']} | {q['same']} | {_pct(q['a'])} | "
                         f"{_pct(q['b'])} |")
    lines += ["", "A failed draft counts as nothing found: all the firm's lines go into coverage (none found) and "
                  "missed. A failed import is left out of the totals: there is nothing to score against."]
    if r.get("jobs_left_out"):
        lines += ["", f"Left out by the golden list (no measured reference): {r['jobs_left_out']} job(s), "
                      "not scored and not counted."]
    if r["jobs_not_in_split"]:
        lines += ["", f"Not in the split (make holdout v2 by hand): {', '.join(r['jobs_not_in_split'])}."]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.run", description=__doc__.splitlines()[0])
    ap.add_argument("--golden", required=True, help="the golden folder (outside the repo)")
    ap.add_argument("--out", help="where to write the run, outside the golden folder and the repo "
                                  "(default: ~/bt-eval-runs/<time>)")
    ap.add_argument("--dry-run", action="store_true", help="draft nothing; score review.v1.json in each job folder")
    ap.add_argument("--holdout", action="store_true", help="run the holdout jobs instead of the work set")
    ap.add_argument("--single-pass", action="store_true", help="run the single pass only, not the loop")
    ap.add_argument("--loop-only", action="store_true", help="run the loop only, not the single pass as well")
    ap.add_argument("--plain", action="store_true",
                    help="also run Claude with the drawings and the plain prompt (evals/prompts/plain.v1.md)")
    ap.add_argument("--external", action="append", default=[], metavar="NAME",
                    help="also score F-nnn/external/NAME/ (review.v1.json or a spreadsheet); repeatable")
    ap.add_argument("--job", action="append", default=[], metavar="F-nnn",
                    help="run only this job of the set (repeatable); the report says so")
    ap.add_argument("--loop-cmd", help=f"the loop command (default: {' '.join(DEFAULT_LOOP)})")
    ap.add_argument("--budget", type=float, default=3.0, help="USD cap per job and contestant (default 3.00)")
    ap.add_argument("--timeout", type=float, default=1800, help="seconds per job and contestant (default 1800)")
    a = ap.parse_args(argv)
    try:
        report = run(Path(a.golden), a.out and Path(a.out), a.dry_run, a.holdout, a.budget, a.timeout,
                     a.single_pass, a.external, a.loop_cmd.split() if a.loop_cmd else None, a.job, a.plain,
                     loop_only=a.loop_only)
    except RunError as e:
        print(e, file=sys.stderr)
        return 1
    sys.stdout.write(to_markdown(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
