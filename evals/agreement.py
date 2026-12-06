"""P121 step 7: how well the AI house reading agrees with the drawing's own lines (Bland-Altman). No model.

Reads the laptop's calibration file (one row per item measured both ways; rule 1: it stays on the laptop) and, per
item kind, gives the bias and the 95% limits of agreement of the house value against the vector value, as a percent
of their mean: d = (house - vector) / mean(house, vector). Rows marked not usable, flagged as doubt, or with a zero
or missing value on either side are left out and counted. Prints a table; only this summary may go into git.

Use it to find causes and to say how far to trust the AI reading on picture-only jobs; never as a correction factor
(AGENTS.md rule 4).

    python -m evals.agreement [--file ~/bt-extract/calibration.csv]
"""
from __future__ import annotations

import argparse
import csv
import statistics
import sys
from collections import defaultdict
from pathlib import Path

DEFAULT = Path.home() / "bt-extract" / "calibration.csv"
SKIP_NOTES = ("not usable", "jagged shape")     # a house error stays in: it is what this measures


def _num(v: str) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if x > 0 else None


def usable(row: dict) -> tuple[bool, str]:
    note = (row.get("note") or "").lower()
    for s in SKIP_NOTES:
        if s in note:
            return False, s
    if _num(row.get("vector")) is None or _num(row.get("house")) is None:
        return False, "one side missing"
    return True, ""


def agreement(rows: list[dict]) -> list[dict]:
    by: dict[tuple[str, str], list[float]] = defaultdict(list)
    left: dict[tuple[str, str], dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for r in rows:
        key = (r["item_kind"], r["unit"])
        ok, why = usable(r)
        if not ok:
            left[key][why] += 1
            continue
        h, v = float(r["house"]), float(r["vector"])
        by[key].append((h - v) / ((h + v) / 2))
    out = []
    for key in sorted(set(by) | set(left)):
        d = by.get(key, [])
        row = {"item_kind": key[0], "unit": key[1], "n": len(d), "left_out": dict(left.get(key, {}))}
        if d:
            row["bias_pct"] = round(100 * statistics.mean(d), 1)
        if len(d) >= 2:
            sd = statistics.stdev(d)
            row["limits_pct"] = (round(100 * (statistics.mean(d) - 1.96 * sd), 1),
                                 round(100 * (statistics.mean(d) + 1.96 * sd), 1))
        out.append(row)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.agreement", description=__doc__.split("\n")[0])
    ap.add_argument("--file", type=Path, default=DEFAULT)
    a = ap.parse_args(argv)
    rows = list(csv.DictReader(a.file.open(encoding="utf-8")))
    for r in agreement(rows):
        lim = r.get("limits_pct")
        print(f"{r['item_kind'][:46]:46s} {r['unit']:3s} n={r['n']:<2d} bias {r.get('bias_pct', '-'):>6}%  "
              f"limits {lim if lim else '-'}  left out {r['left_out'] or '-'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
