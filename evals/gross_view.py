"""Second score view (ADR 0050): quantity right on the GROSS shown in a line's working, beside the headline.

External walls (2.5) and wall finishes (3.1) are drafted net of openings, the gross and each opening in the line's
working (extract/draft.py writes them to plain/gross.json). The firm measures some jobs gross, so this view asks:
had we given the gross, would the line be right? It is reported beside the headline and never folded into it.

Plain code, no model: the judge's saved matches (judge-flow.json) are reused; only our quantities change, to the
gross, for lines that have one. Writes plain/gross-view.json per job.

    python -m evals.gross_view --golden IDEAL --runs RUN [RUN ...]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from evals import judge_flow as F
from evals import kinds as K
from evals import qty_groups as Q

OUT_FILE = "gross-view.json"


def _norm(s) -> str:
    return " ".join(str(s or "").split())


def use_gross(ours: list[dict], rows: list[dict]) -> int:
    """Our lines with a gross (joined on their words) take it as their quantity. Returns how many changed."""
    by = {_norm(r.get("description")): r["gross"] for r in rows if r.get("gross") is not None}
    n = 0
    for ln in ours:
        g = by.get(_norm(ln.get("description")))
        if g is not None:
            ln["quantity"] = g
            n += 1
    return n


def job_view(golden: Path, jd: Path) -> dict | None:
    """Headline and gross view for one judged job, or None when it was not judged."""
    jp = jd / "plain" / F.OUT_FILE
    if not jp.exists():
        return None
    data = json.loads(jp.read_text(encoding="utf-8"))
    gp = jd / "plain" / "gross.json"
    rows = json.loads(gp.read_text(encoding="utf-8"))["lines"] if gp.exists() else []
    firm, ours = Q.job_lines(golden, jd)
    kinds = json.loads((golden / jd.name / K.FILE).read_text(encoding="utf-8"))
    swapped = use_gross(ours, rows)
    q = F.qty_right(firm, ours, F.match_groups(firm, ours, data["pieces"], kinds, data.get("more")), kinds)
    out = {"job": jd.name, "headline_qty": data["score"].get("headline_qty"), "gross_view_qty": q["headline_qty"],
           "qty_lines": q["qty_lines"], "qty_right_gross": q["qty_right"], "lines_with_gross": swapped,
           "right_gross": sorted({r for g in q["qty_groups"] for r in g["right"]})}
    (jd / "plain" / OUT_FILE).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.gross_view", description=__doc__.split("\n")[0])
    ap.add_argument("--golden", type=Path, required=True)
    ap.add_argument("--runs", type=Path, nargs="+", required=True)
    a = ap.parse_args(argv)
    print("run  job  headline  gross-view  lines-with-gross")
    for run in a.runs:
        for jd in sorted(p for p in run.iterdir() if p.is_dir() and p.name.startswith("F-")):
            v = job_view(a.golden, jd)
            if v:
                print(f"{run.name}  {v['job']}  {v['headline_qty']}  {v['gross_view_qty']}  {v['lines_with_gross']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
