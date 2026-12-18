"""Run the drawing reader, as it is, on each work-set job's ground floor plan; one result row per job.

Design: architecture/design/bim-reader.md, "Real-plan run". The frozen counts come from git
(`evals/real_plans.json`: F-id, page, external walls); the job list (F-id: the PDF, the page) is a local file or an
S3 object. Firm PDFs are read only when the job list names them on S3; they are copied to `--out`, which must be
outside git. Writes to S3 only under `takeoff/bt-cloud/real-run-`.

    python tools/real_run.py --jobs s3://.../real-run-w1.168/jobs.json --counts evals/real_plans.json \
        --out /tmp/real-run --upload s3://.../real-run-w1.168/2026-12-17/
    python tools/real_run.py --check /tmp/expert-run     # the ratchet: fails if any work job got worse
    python tools/real_run.py --update /tmp/expert-run    # a new baseline, only when none got worse
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

WORK_SET = ("F-002", "F-005", "F-007", "F-008", "F-009", "F-011", "F-012", "F-013")
BUCKET = "s3://builders-estimate-jobs-090536882862/"
UPLOAD_UNDER = BUCKET + "takeoff/bt-cloud/real-run-"
STOREY = "ground floor"
AWS = os.environ.get("AWS_CLI", "aws")


def upload_allowed(prefix: str) -> bool:
    return prefix.startswith(UPLOAD_UNDER) and ".." not in prefix


def _aws(*args: str) -> None:
    subprocess.run([AWS, *args, "--region", "eu-west-2", "--only-show-errors"], check=True)


def _local(path_or_s3: str, into: Path) -> Path:
    """A local copy of a job file: S3 objects are copied into `into`; local paths are used as they are."""
    if path_or_s3.startswith("s3://"):
        if not path_or_s3.startswith(BUCKET):
            raise SystemExit(f"refused: {path_or_s3} is not in the firm bucket")
        into.mkdir(parents=True, exist_ok=True)
        dest = into / Path(path_or_s3).name
        _aws("s3", "cp", path_or_s3, str(dest))
        return dest
    return Path(path_or_s3)


def _one_page(pdf: Path, page: int, dest: Path) -> Path:
    """The chosen page (1-based) as a one-page PDF, so the drawing reader reads it as it is."""
    import pymupdf
    src = pymupdf.open(pdf)
    out = pymupdf.open()
    out.insert_pdf(src, from_page=page - 1, to_page=page - 1)
    out.save(dest)
    return dest


def _row(read, frozen: dict) -> dict:
    outcomes = read.outcomes
    causes = [q.cause for q in read.model.questions.values()]
    return {"external_walls": frozen["external_walls"], "page": frozen["page"], "scale": read.scale,
            "found": len(outcomes),
            "accepted": sum(o.id is not None and o.rounds == 1 for o in outcomes),
            "accepted_after_look_again": sum(o.id is not None and o.rounds > 1 for o in outcomes),
            "refused": sum(o.id is None or o.rounds > 1 for o in outcomes),
            "unresolved": sum(o.id is None for o in outcomes),
            "questions": len(causes), "closed": read.closed, "crash": None,
            "why": sorted(set(causes))}


def run(jobs_file: Path | str, counts_file: Path, out: Path) -> dict[str, dict]:
    """Read every job in the frozen counts; a crash is recorded and the run goes on. Writes per-job results and
    traces under `out`, and `out/summary.json` (numbers and causes only)."""
    from bim.reader.offer import read_storey

    counts = json.loads(Path(counts_file).read_text())
    bad = [j for j in counts["jobs"] if j not in WORK_SET]
    if bad:
        raise SystemExit(f"refused: not in the work set: {bad} (never the holdout)")
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    jobs = json.loads(_local(str(jobs_file), out / "_in").read_text())
    rows = {}
    for job, frozen in sorted(counts["jobs"].items()):
        d = out / job
        d.mkdir(parents=True, exist_ok=True)
        try:
            spec = jobs[job]
            pdf = _one_page(_local(spec["pdf"], out / "_in" / job), int(spec["page"]), d / "page.pdf")
            row = _row(read_storey(pdf, STOREY, d / "trace.jsonl", run=f"real-{job}"), frozen)
        except Exception as e:   # noqa: BLE001  (a crash is a result: recorded, the run goes on)
            row = {"external_walls": frozen["external_walls"], "page": frozen["page"], "scale": None, "found": 0,
                   "accepted": 0, "accepted_after_look_again": 0, "refused": 0, "unresolved": 0, "questions": 0,
                   "closed": False, "crash": type(e).__name__, "why": [type(e).__name__]}
            (d / "crash.txt").write_text(f"{type(e).__name__}: {e}\n")
        (d / "result.json").write_text(json.dumps(row, indent=1, sort_keys=True) + "\n")
        rows[job] = row
    (out / "summary.json").write_text(json.dumps({"frozen": counts.get("frozen"), "jobs": rows}, indent=1,
                                                 sort_keys=True) + "\n")
    return rows


def table(rows: dict[str, dict]) -> str:
    head = ("job", "on plan", "found", "accepted", "after look-again", "refused", "unresolved", "questions",
            "closed", "why")
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for job, r in rows.items():
        lines.append("| " + " | ".join(str(v) for v in (
            job, r["external_walls"], r["found"], r["accepted"], r["accepted_after_look_again"], r["refused"],
            r["unresolved"], r["questions"], "yes" if r["closed"] else "no", "; ".join(r["why"]) or "-")) + " |")
    return "\n".join(lines)


# ---- the ratchet on the real plans (design: bim-reader.md, "The loop that stops us going in circles") ----------

BASELINE = ROOT / "evals" / "real_baseline.json"
SHOWN = ("candidates", "labelled_outside", "accepted", "closed", "missed_here")


def summary_of(out: Path) -> dict[str, dict]:
    """Per job, the numbers of its last round in a drawing-expert run folder (`tools/expert_run.py apply`)."""
    rows = {}
    for d in sorted(p for p in Path(out).iterdir() if p.is_dir() and p.name in WORK_SET):
        results = sorted(d.glob("result_r*.json"), key=lambda p: int(p.stem.split("_r")[1]))
        if results:
            r = json.loads(results[-1].read_text())
            rows[d.name] = {k: r[k] for k in SHOWN}
    return rows


def check(baseline: dict, run: dict[str, dict]) -> list[str]:
    """What got worse, per job: fewer walls accepted, a storey that closed and no longer does, more missed-here
    tiles, or a job not in the run. Jobs on the skip list count neither way."""
    worse = []
    for job, base in sorted(baseline["jobs"].items()):
        if job in baseline.get("skip", {}):
            continue
        now = run.get(job)
        if now is None:
            worse.append(f"{job}: not in the run")
            continue
        if now["accepted"] < base["accepted"]:
            worse.append(f"{job}: accepted {base['accepted']} -> {now['accepted']}")
        if base["closed"] and not now["closed"]:
            worse.append(f"{job}: closed -> not closed")
        if now["missed_here"] > base["missed_here"]:
            worse.append(f"{job}: missed-here tiles {base['missed_here']} -> {now['missed_here']}")
    return worse


def updated(baseline: dict, run: dict[str, dict]) -> dict:
    """The new baseline: the run's numbers for every job the baseline holds; refused when anything got worse."""
    worse = check(baseline, run)
    if worse:
        raise ValueError("refused: " + "; ".join(worse))
    jobs = {j: ({k: run[j][k] for k in SHOWN} if j in run and j not in baseline.get("skip", {}) else b)
            for j, b in baseline["jobs"].items()}
    return {**baseline, "jobs": jobs}


def ratchet_table(baseline: dict, run: dict[str, dict]) -> str:
    lines = ["| job | " + " | ".join(f"{k} (base -> run)" for k in SHOWN) + " |", "|" + "---|" * (len(SHOWN) + 1)]
    for job, base in sorted(baseline["jobs"].items()):
        if job in baseline.get("skip", {}):
            lines.append(f"| {job} | skipped: {baseline['skip'][job]} |" + " |" * (len(SHOWN) - 1))
            continue
        now = run.get(job, {})
        lines.append(f"| {job} | " + " | ".join(f"{base[k]} -> {now.get(k, '-')}" for k in SHOWN) + " |")
    return "\n".join(lines)


def ratchet(mode: str, run_dir: Path, baseline_file: Path = BASELINE) -> int:
    baseline = json.loads(Path(baseline_file).read_text())
    run = summary_of(run_dir)
    print(ratchet_table(baseline, run))
    worse = check(baseline, run)
    if worse:
        print("FAIL: worse than the baseline: " + "; ".join(worse))
        return 1
    if mode == "update":
        Path(baseline_file).write_text(json.dumps(updated(baseline, run), indent=1, sort_keys=True) + "\n")
        print(f"baseline updated: {baseline_file}")
    else:
        print("PASS: no job worse than the baseline")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--check", metavar="RUN_DIR", help="compare a drawing-expert run with evals/real_baseline.json")
    mode.add_argument("--update", metavar="RUN_DIR", help="as --check; writes the new baseline only if none worse")
    ap.add_argument("--baseline", default=str(BASELINE))
    ap.add_argument("--jobs", help="job list: a local JSON file or an s3:// object")
    ap.add_argument("--counts", default=str(ROOT / "evals" / "real_plans.json"))
    ap.add_argument("--out", help="a folder outside git")
    ap.add_argument("--upload", help="s3:// prefix under takeoff/bt-cloud/real-run-")
    a = ap.parse_args(argv)
    if a.check or a.update:
        return ratchet("check" if a.check else "update", Path(a.check or a.update), Path(a.baseline))
    if not (a.jobs and a.out):
        ap.error("--jobs and --out are needed for a run")
    if Path(a.out).resolve().is_relative_to(ROOT):
        raise SystemExit("refused: --out must be outside git (firm files)")
    if a.upload and not upload_allowed(a.upload):
        raise SystemExit(f"refused: uploads only under {UPLOAD_UNDER}")
    rows = run(a.jobs, Path(a.counts), Path(a.out))
    print(table(rows))
    if a.upload:
        _aws("s3", "cp", "--recursive", "--exclude", "_in/*", "--exclude", "*/page.pdf", a.out, a.upload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
