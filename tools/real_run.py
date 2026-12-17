"""Run the drawing reader, as it is, on each work-set job's ground floor plan; one result row per job.

Design: architecture/design/bim-reader.md, "Real-plan run". The frozen counts come from git
(`evals/real_plans.json`: F-id, page, external walls); the job list (F-id: the PDF, the page) is a local file or an
S3 object. Firm PDFs are read only when the job list names them on S3; they are copied to `--out`, which must be
outside git. Writes to S3 only under `takeoff/bt-cloud/real-run-`.

    python tools/real_run.py --jobs s3://.../real-run-w1.168/jobs.json --counts evals/real_plans.json \
        --out /tmp/real-run --upload s3://.../real-run-w1.168/2026-12-17/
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


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--jobs", required=True, help="job list: a local JSON file or an s3:// object")
    ap.add_argument("--counts", default=str(ROOT / "evals" / "real_plans.json"))
    ap.add_argument("--out", required=True, help="a folder outside git")
    ap.add_argument("--upload", help="s3:// prefix under takeoff/bt-cloud/real-run-")
    a = ap.parse_args(argv)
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
