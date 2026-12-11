"""NRM scorecard (Florin, 11 Dec): the same fixed questions for every job, one per NRM 1 element, each answered on
two dimensions, quantity and cost. Plain code, no model; reads the saved item groups and the laptop weights.

    per question (NRM element), per job:
      his share    share of his priced total in this element: how much the question matters (priced jobs only)
      qty right    share of his counted lines here (measured, with a unit) whose item group is quantity right
      size close   per unit, min(our sum, his sum) / max(...), weighted by his lines in that unit (0 = we have none)
      money right  share of his counted money here sitting in quantity-right lines (priced jobs only)
      cost close   min(our money, his money) / max(...), on measured lines; ours priced from his own lines on the
                   same job (evals.money_weights similar-line rates), his his own money (priced jobs only)
    pooled: the mean over every job and draft that has the element, beside the wrong-job drafts' mean.

A job without the element answers "-" (not 0). Shares only; no price leaves the laptop.

    python -m evals.scorecard --golden IDEAL --weights DIR --runs RUN [RUN ...] [--wrong RUN ... --wrong-golden IDEAL]
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

from evals import judge_flow as F
from evals import kinds as K
from evals import money_right as M
from evals import money_weights as W
from evals import qty_groups as Q
from evals import run as R

QUESTIONS = [                       # (id, our name, NRM 1 code prefixes); the names are ours, the codes NRM's
    ("1", "Substructure", ("1.",)),
    ("2.1", "Frame", ("2.1.",)),
    ("2.2", "Upper floors", ("2.2.",)),
    ("2.3", "Roof", ("2.3.",)),
    ("2.4", "Stairs", ("2.4.",)),
    ("2.5", "External walls", ("2.5.",)),
    ("2.6", "Windows and external doors", ("2.6.",)),
    ("2.7", "Internal walls", ("2.7.",)),
    ("2.8", "Internal doors", ("2.8.",)),
    ("3.1", "Wall finishes", ("3.1.",)),
    ("3.2", "Floor finishes", ("3.2.",)),
    ("3.3", "Ceiling finishes", ("3.3.",)),
    ("4", "Fittings", ("4.",)),
    ("5.1-4", "Plumbing and above-ground drainage", ("5.1.", "5.2.", "5.3.", "5.4.")),
    ("5.5-7", "Heating and ventilation", ("5.5.", "5.6.", "5.7.", "5.9.")),
    ("5.8", "Electrical", ("5.8.",)),
    ("5.10+", "Other services and builder's work", ("5.10.", "5.11.", "5.12.", "5.13.", "5.14.")),
    ("7", "Work to existing buildings", ("7.",)),
    ("8.6", "External drainage", ("8.6.",)),
    ("8", "External works", ("8.",)),
    ("0/9/13", "Preliminaries, facilitating, risk", ("0.", "9", "13")),
]


def question(code: str | None) -> str | None:
    c = str(code or "")
    for qid, _, prefixes in QUESTIONS:
        if any(c == p or (p.endswith(".") and c.startswith(p)) or (not p.endswith(".") and c.startswith(p + "."))
               for p in prefixes):
            return qid
    return None


def _close(a: float, b: float) -> float:
    return min(a, b) / max(a, b) if max(a, b) > 0 else 1.0


def card(firm: list[dict], ours: list[dict], groups: list[dict], kinds: dict, weights: dict[str, float],
         line_rates: dict[str, float]) -> dict[str, dict]:
    """{question id: answers} for one job and draft. Only questions his take-off has."""
    base = M.base_refs(firm, kinds)
    right = {r for g in groups for r in g.get("right", [])}
    lib = W.library(firm, line_rates) if line_rates else []
    om = W.our_money(ours, lib)[0] if lib else {}
    fq = defaultdict(list)
    for f in firm:
        q = question(f.get("code"))
        if q:
            fq[q].append(f)
    oq = defaultdict(list)
    for o in ours:
        q = question(o.get("code"))
        if q:
            oq[q].append(o)
    priced = bool(weights)
    out = {}
    for q, fl in fq.items():
        counted = [f for f in fl if f["ref"] in base]
        his_u, our_u, n_u = defaultdict(float), defaultdict(float), defaultdict(int)
        for f in counted:
            his_u[f["unit"]] += f["quantity"]
            n_u[f["unit"]] += 1
        for o in oq.get(q, []):
            if o.get("unit") in his_u and o.get("quantity"):
                our_u[o["unit"]] += o["quantity"]
        size = (sum(n_u[u] * _close(our_u[u], his_u[u]) for u in his_u) / sum(n_u.values())) if n_u else None
        cm = sum(weights.get(f["ref"], 0.0) for f in counted)
        his_meas = sum(f["quantity"] * line_rates[f["ref"]] for f in fl
                       if f["ref"] in line_rates and f.get("unit") in W.UNITS and f.get("quantity"))
        ours_meas = sum(om.get(o["ref"], 0.0) for o in oq.get(q, []))
        out[q] = {"his_lines": len(fl), "counted": len(counted),
                  "his_share": round(sum(weights.get(f["ref"], 0.0) for f in fl), 4) if priced else None,
                  "qty_right": round(sum(f["ref"] in right for f in counted) / len(counted), 4) if counted else None,
                  "size_close": round(size, 4) if size is not None else None,
                  "money_right": round(sum(weights.get(f["ref"], 0.0) for f in counted if f["ref"] in right) / cm, 4)
                  if priced and cm else None,
                  "cost_close": round(_close(ours_meas, his_meas), 4) if priced and his_meas else None}
    return out


def cards(golden: Path, wdir: Path, runs: list[Path]) -> dict:
    out = {}
    for run in runs:
        for jd in sorted(p for p in run.iterdir() if (p / "plain" / F.OUT_FILE).exists() and R.JOB_RE.match(p.name)):
            firm, ours = Q.job_lines(golden, jd)
            kinds = json.loads((golden / jd.name / K.FILE).read_text(encoding="utf-8"))
            groups = json.loads((jd / "plain" / F.OUT_FILE).read_text(encoding="utf-8")).get("qty_groups") or []
            out.setdefault(run.name, {})[jd.name] = card(firm, ours, groups, kinds, M.load_weights(wdir, jd.name),
                                                        W.line_rates(wdir, jd.name))
    return out


FIELDS = ("his_share", "qty_right", "size_close", "money_right", "cost_close")


def pooled(res: dict) -> dict[str, dict]:
    """Mean of each answer per question over every job and draft that has it; "jobs" = jobs that have it."""
    vals, jobs = defaultdict(lambda: defaultdict(list)), defaultdict(set)
    for run, by_job in res.items():
        for job, c in by_job.items():
            for q, a in c.items():
                jobs[q].add(job)
                for k in FIELDS:
                    if a.get(k) is not None:
                        vals[q][k].append(a[k])
    return {q: {"jobs": len(jobs[q])} | {k: round(statistics.mean(vals[q][k]), 4) if vals[q][k] else None
                                         for k in FIELDS} for q, _, _ in QUESTIONS if q in jobs}


def to_markdown(right: dict, wrong: dict | None = None) -> str:
    pct = lambda x: "-" if x is None else f"{x:.0%}"
    p, w = pooled(right), pooled(wrong) if wrong else {}
    names = {q: n for q, n, _ in QUESTIONS}
    rows = ["| NRM | Question | Jobs | His share of money | Qty right | Size close | Money right | Cost close | "
            "Wrong job: qty right / cost close |", "|---|---|---|---|---|---|---|---|---|"]
    for q, a in sorted(p.items(), key=lambda x: -(x[1]["his_share"] or 0)):
        b = w.get(q, {})
        rows.append(f"| {q} | {names[q]} | {a['jobs']} | {pct(a['his_share'])} | {pct(a['qty_right'])} | "
                    f"{pct(a['size_close'])} | {pct(a['money_right'])} | {pct(a['cost_close'])} | "
                    f"{pct(b.get('qty_right'))} / {pct(b.get('cost_close'))} |")
    return "\n".join(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.scorecard", description=__doc__.split("\n")[0])
    ap.add_argument("--golden", required=True, type=Path)
    ap.add_argument("--weights", required=True, type=Path, help="laptop folder of shares and line rates (outside git)")
    ap.add_argument("--runs", required=True, nargs="+", type=Path)
    ap.add_argument("--wrong", nargs="+", type=Path, help="wrong-job drafts, for contrast")
    ap.add_argument("--wrong-golden", type=Path, help="golden for the wrong-job drafts (default: --golden)")
    ap.add_argument("--json", type=Path, help="also write every job's card here (laptop, outside git)")
    a = ap.parse_args(argv)
    right = cards(a.golden, a.weights, a.runs)
    wrong = cards(a.wrong_golden or a.golden, a.weights, a.wrong) if a.wrong else None
    if a.json:
        a.json.write_text(json.dumps({"right": right, "wrong": wrong}, indent=1) + "\n", encoding="utf-8")
    print(to_markdown(right, wrong))
    return 0


if __name__ == "__main__":
    sys.exit(main())
