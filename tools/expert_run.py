"""The drawing expert on the work-set plans: code's two halves around it (design: architecture/design/bim-reader.md,
"The drawing expert labels every candidate").

    prepare: per job, the chosen page, the candidates, the tile pairs (outside git)
    apply:   per job, the expert's and the checker's answers (JSON files) checked, the outside walls measured and
             offered to the BIM model validator; one result row

Our code calls no model API (rule 5): between the two, a Claude session's subagents read the tiles and write the
answers. Never the holdout; uploads (by `real_run.py`'s rule) only under takeoff/bt-cloud/real-run-.

    python tools/expert_run.py prepare --jobs s3://.../jobs.json --out /tmp/x
    python tools/expert_run.py apply --out /tmp/x --job F-002 --expert e.json --checker c.json --round 1
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from real_run import WORK_SET, _local, _one_page

STOREY = "ground floor"


def _counts(counts_file: Path) -> dict:
    counts = json.loads(Path(counts_file).read_text())
    bad = [j for j in counts["jobs"] if j not in WORK_SET]
    if bad:
        raise SystemExit(f"refused: not in the work set: {bad} (never the holdout)")
    return counts["jobs"]


def prepare(jobs_file, counts_file: Path, out: Path) -> dict[str, dict]:
    from bim.reader.expert import prepare_sheet
    frozen = _counts(counts_file)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    jobs = json.loads(_local(str(jobs_file), out / "_in").read_text())
    got = {}
    for job in sorted(frozen):
        d = out / job
        d.mkdir(parents=True, exist_ok=True)
        spec = jobs[job]
        pdf = _one_page(_local(spec["pdf"], out / "_in" / job), int(spec["page"]), d / "page.pdf")
        from real_run import outline_for
        prep = prepare_sheet(pdf, STOREY, d / "job", outline_for(spec, out / "_in" / job))
        got[job] = {"candidates": len(prep.ids), "tiles": len(prep.tiles), "sample": prep.check_ids,
                    "problem": prep.problem}
    (out / "prepared.json").write_text(json.dumps(got, indent=1, sort_keys=True) + "\n")
    return got


def apply_job(counts_file: Path, out: Path, job: str, expert_file: Path, checker_file: Path, rnd: int) -> dict:
    from bim.reader.expert import apply_answers
    frozen = _counts(counts_file)[job]
    d = Path(out) / job
    expert = Path(expert_file).read_text()
    checker = Path(checker_file).read_text()
    r = apply_answers(d / "page.pdf", STOREY, d / "job", expert, checker, d / f"trace_r{rnd}.jsonl",
                      run=f"expert-{job}-r{rnd}", final_round=rnd >= 3)
    n = len(json.loads((d / "job" / "candidates.json").read_text()))
    row = {"job": job, "round": rnd, "external_walls": frozen["external_walls"], "candidates": n,
           "labelled_outside": sum(v == "outside wall" for v in r.labels.values()), "measured": len(r.outside),
           "accepted": r.accepted, "closed": r.closed, "disagree": len(r.disagree), "settled_by_code": len(r.settled_by_code), "missed_here": len(r.missed),
           "questions": [c for c, _ in r.questions], "problems": r.problems, "ask_again": r.ask_again, "ask_expert": r.ask_expert}
    (d / f"result_r{rnd}.json").write_text(json.dumps(row, indent=1, sort_keys=True) + "\n")
    return row


def check_ids(out: Path, job: str, expert_file: Path) -> dict[str, list[str]]:
    """{tile id: ids} for the drawing checker: one fresh call per tile."""
    from bim.reader.expert import check_ids_for, checker_tiles
    need, problems = check_ids_for(Path(out) / job / "job", Path(expert_file).read_text())
    if problems:
        raise SystemExit("the expert's answer is refused: " + "; ".join(problems))
    return checker_tiles(Path(out) / job / "job", need)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--jobs", required=True)
    p.add_argument("--counts", default=str(ROOT / "evals" / "real_plans.json"))
    p.add_argument("--out", required=True)
    c = sub.add_parser("check-ids")
    c.add_argument("--out", required=True)
    c.add_argument("--job", required=True)
    c.add_argument("--expert", required=True)
    a = sub.add_parser("apply")
    a.add_argument("--counts", default=str(ROOT / "evals" / "real_plans.json"))
    a.add_argument("--out", required=True)
    a.add_argument("--job", required=True)
    a.add_argument("--expert", required=True)
    a.add_argument("--checker", required=True)
    a.add_argument("--round", type=int, default=1)
    args = ap.parse_args(argv)
    if Path(args.out).resolve().is_relative_to(ROOT):
        raise SystemExit("refused: --out must be outside git (firm files)")
    if args.cmd == "prepare":
        print(json.dumps(prepare(args.jobs, Path(args.counts), Path(args.out)), indent=1))
    elif args.cmd == "check-ids":
        print(json.dumps(check_ids(Path(args.out), args.job, Path(args.expert))))
    else:
        print(json.dumps(apply_job(Path(args.counts), Path(args.out), args.job, Path(args.expert),
                                   Path(args.checker), args.round), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
