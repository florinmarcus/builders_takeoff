"""Quantities of the pairs the judge called "same" (P107): how many agree with the firm's within tolerance.

Reads judge.json beside a take-off (written by evals.judge) and both take-offs. A pair counts only when both lines
have a quantity and the same unit. Prints counts only (opaque job id), never descriptions.

    python -m evals.judged_qty --golden FOLDER --run RUN_DIR [--who plain]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from evals import judge, run as R

BANDS = (0.05, 0.10, 0.25)


def compare(firm: list[dict], ours: list[dict], verdicts: dict) -> dict:
    by_ref = {o["ref"]: o for o in ours}
    res = {"same": 0, "comparable": 0} | {f"within_{int(b * 100)}": 0 for b in BANDS}
    for f in firm:
        v = verdicts.get(f["ref"]) or {}
        if v.get("kind") != "same":
            continue
        res["same"] += 1
        o = by_ref.get(v.get("ours"))
        if not o or f.get("quantity") in (None, 0) or o.get("quantity") is None or f.get("unit") != o.get("unit"):
            continue
        res["comparable"] += 1
        err = abs(o["quantity"] - f["quantity"]) / abs(f["quantity"])
        for b in BANDS:
            res[f"within_{int(b * 100)}"] += err <= b
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.judged_qty", description=__doc__.split("\n")[0])
    ap.add_argument("--golden", required=True, type=Path)
    ap.add_argument("--run", required=True, type=Path)
    ap.add_argument("--who", default="plain")
    a = ap.parse_args(argv)
    for jd in sorted(p for p in a.run.iterdir() if p.is_dir() and R.JOB_RE.match(p.name)):
        jf = jd / a.who / "judge.json"
        if not jf.exists():
            continue
        r = compare(judge.firm_lines(a.golden, jd.name), judge.lines_of(jd / a.who, a.who),
                    json.loads(jf.read_text())["verdicts"])
        print(f"{jd.name} {a.who}: same {r['same']}, comparable {r['comparable']}, " +
              ", ".join(f"within {int(b * 100)}% {r[f'within_{int(b * 100)}']}" for b in BANDS))
    return 0


if __name__ == "__main__":
    sys.exit(main())
