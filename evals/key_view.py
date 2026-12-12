"""Keyed view (E38): the firm's lines and ours compared by key, faces x storey, with no judge groups. Plain code.

Beside the judge's groups, not instead of them (ADR 0052, E33): each faces and storey both sides name is one cell;
each side's quantity there is `count_once.query` (layers once, rooms and storeys added). A cell is right when ours is
within 25% of the firm's. Per faces a total row (all storeys) as well. Only keyed lines take part: the firm's from
the ideal set's area tags, ours from the draft's measures column (qty-map v5); a draft with no keys scores nothing.

    cells right       cells (faces x known storey, and faces totals) where ours is within 25% of the firm's
    firm lines right  keyed firm lines of a known storey that sit in a right storey cell

Wrong-job control (`--as-job F-0xx`): the same draft folders scored against another job's firm lines. A keyed
draft of another house must score far lower than the right house's keyed drafts.

    python -m evals.key_view --golden IDEAL --runs RUN [RUN ...] [--jobs F-011] [--as-job F-011]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from evals import count_once as CO
from evals import judge as J
from evals import run as R

TOL = 0.25
HOLDOUT = ("F-003", "F-006", "F-010")


def _unit_rows(rows: list[dict], faces: str) -> list[dict]:
    return [r for r in rows if any(c["faces"] == faces for c in CO.cells(r))]


def view(firm: list[dict], ours: list[dict]) -> dict:
    """Cells faces x storey (known storeys) and faces totals: firm vs ours by count_once.query."""
    fk = [f for f in firm if CO.cells(f)]
    ok = [o for o in ours if CO.cells(o)]
    faces = sorted({c["faces"] for x in fk for c in CO.cells(x)})
    cells, right_lines, keyed = [], set(), set()
    for fc in faces:
        fr, orr = _unit_rows(fk, fc), _unit_rows(ok, fc)
        fq = CO.query(fr, faces=fc)
        oq = CO.query(orr, faces=fc) if orr else {"storeys": {}, "quantity": 0.0}
        for st, part in fq["storeys"].items():
            if st == CO.UNKNOWN:
                continue
            refs = {f["line"] for f in part["from"]}
            keyed |= refs
            mine = oq["storeys"].get(st, {}).get("quantity", 0.0)
            ok_ = bool(part["quantity"]) and abs(mine / part["quantity"] - 1) <= TOL + 1e-9
            cells.append({"faces": fc, "storey": st, "firm": part["quantity"], "ours": mine, "right": ok_,
                          "firm_lines": len(refs)})
            if ok_:
                right_lines |= refs
        tot_ok = bool(fq["quantity"]) and abs(oq["quantity"] / fq["quantity"] - 1) <= TOL + 1e-9
        cells.append({"faces": fc, "storey": "total", "firm": fq["quantity"], "ours": oq["quantity"], "right": tot_ok,
                      "firm_lines": len({f["line"] for f in fq["from"]})})
    return {"cells": len(cells), "cells_right": sum(c["right"] for c in cells), "keyed_firm_lines": len(keyed),
            "firm_lines_right": len(right_lines), "our_keyed_lines": len(ok), "detail": cells}


def job_view(golden: Path, jd: Path, as_job: str | None = None) -> dict:
    job = as_job or jd.name
    if job in HOLDOUT:
        raise SystemExit(f"{job} is holdout: not scored")
    firm = J.firm_lines(golden, job)
    CO.tag_firm(firm, golden, job)
    ours = R.plain_lines(jd / "plain" / "takeoff.csv")
    return view(firm, ours) | {"job": job, "draft_job": jd.name}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.key_view", description=__doc__.split("\n")[0])
    ap.add_argument("--golden", required=True, type=Path)
    ap.add_argument("--runs", required=True, nargs="+", type=Path)
    ap.add_argument("--jobs", nargs="+", help="only these draft jobs")
    ap.add_argument("--as-job", help="score the drafts against this job's firm lines (wrong-job control)")
    ap.add_argument("--json", type=Path, help="also write the detail here (laptop, outside git)")
    a = ap.parse_args(argv)
    res = {}
    print("| Run | Draft job | Scored as | Our keyed lines | Cells right | Keyed firm lines right |")
    print("|---|---|---|---|---|---|")
    for run in a.runs:
        for jd in sorted(p for p in run.iterdir() if (p / "plain" / "takeoff.csv").exists() and R.JOB_RE.match(p.name)):
            if a.jobs and jd.name not in a.jobs:
                continue
            v = job_view(a.golden, jd, a.as_job)
            res.setdefault(run.name, {})[jd.name] = v
            print(f"| {run.name} | {jd.name} | {v['job']} | {v['our_keyed_lines']} | {v['cells_right']}/{v['cells']} | "
                  f"{v['firm_lines_right']}/{v['keyed_firm_lines']} |")
    if a.json:
        a.json.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
