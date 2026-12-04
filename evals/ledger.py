"""The score ledger (P109): one row per job per judge run, in git. Opaque job ids and numbers only.

Headline: coverage (same + covers, judge v2, ADR 0030). Guards: same, quantities within tolerance on same pairs,
our lines no firm line points to (unpaired), cost. Each row records what it was scored with (golden file hash,
judge, tag and draft prompt hashes, commit), so a change in any of them is a break in the series, not a jump.
Work set and holdout are always apart. Means are across jobs, not lines.

    python -m evals.ledger [--label TEXT] [--set work|holdout]       # the table: per label, per job, mean of runs
"""
from __future__ import annotations

import argparse
import csv
import statistics
import sys
from pathlib import Path

LEDGER = Path(__file__).with_name("scores.csv")
FIELDS = ["when", "label", "commit", "set", "job", "run", "golden_sha", "judge_sha", "tag_sha", "draft_sha",
          "review_sha", "firm_lines", "ours_lines", "covered", "same", "covers", "qty_comparable", "qty_ok",
          "unpaired_ours", "judge_usd", "draft_usd"]


def append(rows: list[dict], path: Path = LEDGER) -> None:
    new = not path.exists()
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        if new:
            w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in FIELDS})


def read(path: Path = LEDGER) -> list[dict]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _share(a, b) -> float | None:
    a, b = float(a or 0), float(b or 0)
    return a / b if b else None


def table(rows: list[dict]) -> list[dict]:
    """Per (label, set, job): mean and spread of the runs; then per (label, set): the mean across jobs."""
    groups: dict[tuple, list[dict]] = {}
    for r in rows:
        groups.setdefault((r["label"], r["set"], r["job"]), []).append(r)
    out = []
    for (label, st, job), rs in groups.items():
        cov = [_share(r["covered"], r["firm_lines"]) for r in rs]
        out.append({"label": label, "set": st, "job": job, "runs": len(rs),
                    "coverage": statistics.mean(cov), "spread": max(cov) - min(cov),
                    "same": statistics.mean(_share(r["same"], r["firm_lines"]) for r in rs),
                    "qty_ok": statistics.mean(x for x in (_share(r["qty_ok"], r["qty_comparable"]) for r in rs)
                                              if x is not None) if any(r["qty_comparable"] not in ("", "0")
                                                                       for r in rs) else None,
                    "unpaired": statistics.mean(_share(r["unpaired_ours"], r["ours_lines"]) for r in rs),
                    "usd": statistics.mean(float(r["judge_usd"] or 0) for r in rs) + float(rs[0]["draft_usd"] or 0),
                    "when": max(r["when"] for r in rs)})
    return out


def _pct(x) -> str:
    return "-" if x is None else f"{100 * x:.0f}%"


def to_markdown(rows: list[dict]) -> str:
    t = table(rows)
    lines = ["| Label | Set | Job | Runs | Coverage | Spread | Same | Qty ok | Unpaired ours | $ |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    by: dict[tuple, list[dict]] = {}
    for r in sorted(t, key=lambda r: (r["when"], r["label"], r["set"], r["job"])):
        lines.append(f"| {r['label']} | {r['set']} | {r['job']} | {r['runs']} | {_pct(r['coverage'])} | "
                     f"{100 * r['spread']:.0f} pts | {_pct(r['same'])} | {_pct(r['qty_ok'])} | "
                     f"{_pct(r['unpaired'])} | {r['usd']:.2f} |")
        by.setdefault((r["label"], r["set"]), []).append(r)
    lines += ["", "| Label | Set | Jobs | Mean coverage | Mean same | Mean qty ok | Mean unpaired |",
              "|---|---|---|---|---|---|---|"]
    for (label, st), rs in by.items():
        q = [r["qty_ok"] for r in rs if r["qty_ok"] is not None]
        lines.append(f"| {label} | {st} | {len(rs)} | {_pct(statistics.mean(r['coverage'] for r in rs))} | "
                     f"{_pct(statistics.mean(r['same'] for r in rs))} | {_pct(statistics.mean(q) if q else None)} | "
                     f"{_pct(statistics.mean(r['unpaired'] for r in rs))} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.ledger", description=__doc__.split("\n")[0])
    ap.add_argument("--label")
    ap.add_argument("--set", choices=("work", "holdout"))
    a = ap.parse_args(argv)
    rows = [r for r in read() if (not a.label or r["label"] == a.label) and (not a.set or r["set"] == a.set)]
    print(to_markdown(rows) if rows else "no rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
