"""The eval runner (W1.16, ADR 0017). Runs on Florin's laptop, against a golden folder outside the repo.

    python -m evals.run --golden FOLDER [--out FOLDER] [--dry-run] [--holdout] [--budget 3.00]

The golden folder, one subfolder per job, each named with an opaque id (F-001, F-002 ...):

    FOLDER/columns.json          the default column map for the firms' take-offs (see evals/importer.py)
    FOLDER/F-001/*.pdf           the drawings (or in FOLDER/F-001/drawings/)
    FOLDER/F-001/takeoff.csv     the firm's take-off (or takeoff.xlsx), and optionally its own columns.json
    FOLDER/holdout.json          written on the first run: the split, made once with a fixed seed

Each job is drafted by Claude Code headless with the draft-takeoff skill, in a copy of its drawings under --out,
then imported, matched, scored and source-checked. --dry-run drafts nothing: it scores a review.v1.json already in
the job folder, and counts a job without one as not drafted (failed runs are counted, never dropped).
The report (report.json and report.md under --out) holds opaque job ids and numbers only (ADR 0017 decision 4).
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
from pathlib import Path

from takeoff.files import load

from . import importer, match, score, source_check

REPO = Path(__file__).resolve().parents[1]
SEED = 20261203
HOLDOUT_SHARE = 0.25
JOB_RE = re.compile(r"^F-\d{3,}$")
TAKEOFF_NAMES = ("takeoff.csv", "takeoff.xlsx")


class RunError(Exception):
    """The golden folder cannot be used. The message says why, in plain English."""


# ---------------------------------------------------------------- the golden folder

def find_jobs(golden: Path) -> list[str]:
    if not golden.is_dir():
        raise RunError(f"{golden}: not a folder")
    if REPO in golden.resolve().parents or golden.resolve() == REPO:
        raise RunError("the golden folder must be outside the repo folder (ADR 0017 decision 1)")
    jobs, bad = [], []
    for p in sorted(golden.iterdir()):
        if p.is_dir() and p.name not in ("runs",):
            (jobs if JOB_RE.match(p.name) else bad).append(p.name)
    if bad:
        raise RunError(f"job folders must be named with an opaque id like F-001; rename: {', '.join(bad)}")
    if not jobs:
        raise RunError(f"{golden}: no job folders (F-001, F-002 ...)")
    return jobs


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


def firm_takeoff(golden: Path, job_dir: Path) -> tuple[Path, dict]:
    files = [job_dir / n for n in TAKEOFF_NAMES if (job_dir / n).exists()]
    if not files:
        raise RunError(f"{job_dir.name}: no takeoff.csv or takeoff.xlsx")
    cm = job_dir / "columns.json" if (job_dir / "columns.json").exists() else golden / "columns.json"
    if not cm.exists():
        raise RunError(f"{job_dir.name}: no columns.json in the job folder or the golden folder")
    return files[0], importer.load_map(cm)


# ---------------------------------------------------------------- drafting

def draft_command(job_id: str, budget: float) -> list[str]:
    prompt = (f"Use the draft-takeoff skill to draft a take-off for job {job_id}. The drawings are the PDF files in "
              "the current folder. Save review.v1.json, review.md and review.csv in the current folder. Work on "
              "your own: there is no one to answer questions, so write them into the file.")
    return ["claude", "-p", "--plugin-dir", str(REPO / "plugin"), "--permission-mode", "acceptEdits",
            "--allowedTools", "Read,Write,Edit,Glob,Grep,Bash(python:*),Bash(python3:*),Bash(pdftotext:*)",
            "--output-format", "json", "--max-budget-usd", f"{budget:.2f}", "--no-session-persistence", prompt]


def draft(job_id: str, work: Path, budget: float, timeout: float) -> dict:
    """Run the skill headless in the work folder. {'ok': bool, 'why': str, 'cost_usd': float}"""
    exe = shutil.which("claude")
    if not exe:
        return {"ok": False, "why": "claude CLI not found", "cost_usd": 0.0}
    cmd = [exe] + draft_command(job_id, budget)[1:]
    try:
        r = subprocess.run(cmd, cwd=work, capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return {"ok": False, "why": f"timed out after {int(timeout)} s", "cost_usd": 0.0}
    try:
        out = json.loads(r.stdout)
    except json.JSONDecodeError:
        out = {}
    cost = float(out.get("total_cost_usd") or 0.0) if isinstance(out, dict) else 0.0
    if not (work / "review.v1.json").exists():
        return {"ok": False, "why": f"no review.v1.json (claude exit {r.returncode})", "cost_usd": cost}
    return {"ok": True, "why": "", "cost_usd": cost}


# ---------------------------------------------------------------- one job

def run_job(golden: Path, job_id: str, out: Path, dry_run: bool, budget: float, timeout: float) -> dict:
    job_dir = golden / job_id
    work = out / job_id
    work.mkdir(parents=True, exist_ok=True)
    try:
        takeoff_file, colmap = firm_takeoff(golden, job_dir)
        firm = importer.import_takeoff(takeoff_file, colmap)
    except (RunError, importer.TakeoffImportError, OSError, ValueError) as e:
        return {"status": "failed", "stage": "import", "why": _plain(e, job_dir)}
    pdfs = drawings_of(job_dir)
    for p in pdfs:
        shutil.copy2(p, work / p.name)
    if dry_run:
        given = job_dir / "review.v1.json"
        if not given.exists():
            return {"status": "failed", "stage": "draft", "why": "dry run: no review.v1.json in the job folder"}
        shutil.copy2(given, work / "review.v1.json")
        drafted = {"ok": True, "why": "", "cost_usd": 0.0}
    else:
        drafted = draft(job_id, work, budget, timeout)
        if not drafted["ok"]:
            return {"status": "failed", "stage": "draft", "why": drafted["why"], "cost_usd": drafted["cost_usd"]}
    try:
        review = load(work / "review.v1.json")
    except (json.JSONDecodeError, OSError):
        return {"status": "failed", "stage": "draft", "why": "review.v1.json is not valid JSON"}
    paired = match.match(match.our_lines(review), firm["lines"]) if not score.validate(review) else \
        {"pairs": [], "missed": [t["ref"] for t in firm["lines"]], "added": []}
    sources = source_check.check_review(review, work)
    scores = score.score_job(review, firm["lines"], paired, sources)
    (work / "match.json").write_text(json.dumps(paired, indent=1) + "\n")       # stays on the laptop
    return {"status": "scored", "drawings": len(pdfs), "import_problems": len(firm["problems"]),
            "cost_usd": round(drafted["cost_usd"], 4), **scores}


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
        budget: float = 3.0, timeout: float = 1800) -> dict:
    golden = Path(golden).expanduser()
    jobs = find_jobs(golden)
    sp = split(golden, jobs)
    chosen = sp["holdout"] if holdout else sp["work"]
    unsplit = sorted(set(jobs) - set(sp["holdout"]) - set(sp["work"]))
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = Path(out).expanduser() if out else golden / "runs" / stamp
    out.mkdir(parents=True, exist_ok=True)
    results = {j: run_job(golden, j, out, dry_run, budget, timeout) for j in chosen}
    report = {
        "run": {"at": stamp, "repo": _git_head(), "dry_run": dry_run, "set": "holdout" if holdout else "work",
                "holdout_file_sha256": _sha(golden / "holdout.json"), "words_version": match.Words.load().version,
                "tolerance": score.TOLERANCE, "source_min_share": source_check.MIN_SHARE,
                "jobs_in_set": len(chosen), "jobs_not_in_split": unsplit},
        "jobs": results,
        "total": score.total(results),
    }
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    (out / "report.md").write_text(to_markdown(report))
    return report


def _pct(s: dict | None) -> str:
    if not s or s.get("value") is None:
        return f"- (n={s['n'] if s else 0})"
    return f"{s['value'] * 100:.0f}% (n={s['n']})"


def to_markdown(report: dict) -> str:
    r, t = report["run"], report["total"]
    lines = [f"# Eval run {r['at']}", "",
             f"Repo {r['repo']}. Set: {r['set']}, {r['jobs_in_set']} jobs. Dry run: {'yes' if r['dry_run'] else 'no'}.",
             "Opaque job ids and numbers only.", "",
             "| Job | Status | Coverage | Qty in tolerance | Missed | Added | Source found | Sums right | Guessed lines |",
             "|---|---|---|---|---|---|---|---|---|"]
    for jid, j in report["jobs"].items():
        if j["status"] != "scored":
            lines.append(f"| {jid} | failed at {j['stage']}: {j['why']} | | | | | | | |")
            continue
        lines.append(f"| {jid} | scored{'' if j['schema_valid'] else ', schema not valid'} | {_pct(j['coverage'])} | "
                     f"{_pct(j['quantity_within_tolerance'])} | {_pct(j['missed'])} | {_pct(j['added'])} | "
                     f"{_pct(j.get('source_confirmed'))} | {_pct(j['arithmetic'])} | "
                     f"{j['asked_vs_guessed']['guessed_lines']} |")
    lines.append(f"| **Total** | {t['jobs_scored']} scored, {t['jobs_failed']} failed | {_pct(t['coverage'])} | "
                 f"{_pct(t['quantity_within_tolerance'])} | {_pct(t['missed'])} | {_pct(t['added'])} | "
                 f"{_pct(t.get('source_confirmed'))} | {_pct(t['arithmetic'])} | "
                 f"{t['asked_vs_guessed']['guessed_lines']} |")
    if r["jobs_not_in_split"]:
        lines += ["", f"Not in the split (make holdout v2 by hand): {', '.join(r['jobs_not_in_split'])}."]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.run", description=__doc__.splitlines()[0])
    ap.add_argument("--golden", required=True, help="the golden folder (outside the repo)")
    ap.add_argument("--out", help="where to write the run (default: GOLDEN/runs/<time>)")
    ap.add_argument("--dry-run", action="store_true", help="draft nothing; score review.v1.json in each job folder")
    ap.add_argument("--holdout", action="store_true", help="run the holdout jobs instead of the work set")
    ap.add_argument("--budget", type=float, default=3.0, help="USD cap per job for drafting (default 3.00)")
    ap.add_argument("--timeout", type=float, default=1800, help="seconds per job for drafting (default 1800)")
    a = ap.parse_args(argv)
    try:
        report = run(Path(a.golden), a.out and Path(a.out), a.dry_run, a.holdout, a.budget, a.timeout)
    except RunError as e:
        print(e, file=sys.stderr)
        return 1
    sys.stdout.write(to_markdown(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
