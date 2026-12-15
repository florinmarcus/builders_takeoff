"""NRM scorecard v2 (Florin, 11 Dec; E21): one fixed, generic master list of questions, one per NRM 1 sub-element
(roof structure, roof coverings, rooflights, external walls above ground, windows, external doors ...), our own
short names and the NRM codes only. Plain code, no model; reads the saved item groups and the laptop weights.

    which questions a job asks  only the sub-elements it has. For now "has" = the firm's take-off has a counted line
                  there (measured, with a unit). Absent = "-", never 0. Later the drawings should decide, so that
                  lines only we have are judged too.
    per question, per job and draft:
      qty right    share of his counted lines here whose item group is quantity right
      size close   per unit, min(our sum, his sum) / max(...), weighted by his lines in that unit (0 = we have none)
      his share    share of his priced money (all his lines here, items too): how much the question matters
      money right  share of his counted money here sitting in quantity-right lines
    per job      score = mean of qty right over the questions it asks, each weighted by his money share of the
                 counted money where the job is priced (F-002, F-009, F-011, F-012), equally elsewhere
    per question, pooled: right drafts (mean over jobs and drafts) against the wrong-job drafts (E27: the other
                 five jobs' drafts per golden). Flagged "not informative" when the wrong drafts' MEAN comes within
                 MARGIN of the right drafts (or above), or both are 0 (E28). The best wrong draft per job is checked
                 only where the question has MIN_LINES of his lines in that job ("best-of-5 close").
    headline     per job, the saved headline quantity right: does every right draft beat every wrong draft?

Shares only; no price leaves the laptop.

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
from evals import qty_groups as Q
from evals import run as R

MARGIN = 0.05
MIN_LINES = 20         # best-of-5 test only on a job with this many counted lines in the question (E28)
QUESTIONS = [   # (id, our name, NRM 1 codes): a code ending "." takes every code under it; first match wins
    ("0.2", "Demolition", ("0.2.",)),
    ("0", "Other facilitating works", ("0.",)),
    ("1.1.1", "Foundations", ("1.1.1",)),
    ("1.1.2", "Piling", ("1.1.2",)),
    ("1.1.3", "Ground floor slab and bed", ("1.1.3",)),
    ("1.1", "Other substructure", ("1.",)),
    ("2.1.1", "Steel frame", ("2.1.1",)),
    ("2.1", "Other frames", ("2.1.",)),
    ("2.2.1", "Upper floor structure", ("2.2.1",)),
    ("2.2", "Other upper floor work", ("2.2.",)),
    ("2.3.1", "Roof structure", ("2.3.1",)),
    ("2.3.2", "Roof coverings", ("2.3.2",)),
    ("2.3.4", "Roof drainage", ("2.3.4",)),
    ("2.3.5", "Rooflights and roof openings", ("2.3.5",)),
    ("2.3", "Other roof work", ("2.3.",)),
    ("2.4.1", "Stair structure", ("2.4.1",)),
    ("2.4.2", "Stair finishes", ("2.4.2",)),
    ("2.4.3", "Stair balustrades and handrails", ("2.4.3",)),
    ("2.4", "Other stair work", ("2.4.",)),
    ("2.5.1", "External walls above ground", ("2.5.1",)),
    ("2.5.2", "External walls below ground", ("2.5.2",)),
    ("2.5.4", "External soffits", ("2.5.4",)),
    ("2.5.5", "Parapets and subsidiary walls", ("2.5.5",)),
    ("2.5", "Other external wall work", ("2.5.",)),
    ("2.6.1", "External windows", ("2.6.1",)),
    ("2.6.2", "External doors", ("2.6.2",)),
    ("2.7.1", "Internal walls and partitions", ("2.7.1",)),
    ("2.7", "Other internal wall work", ("2.7.",)),
    ("2.8.1", "Internal doors", ("2.8.",)),
    ("3.1.1", "Wall finishes", ("3.1.",)),
    ("3.2.1", "Floor finishes", ("3.2.1",)),
    ("3.2", "Other floor finishes", ("3.2.",)),
    ("3.3.1", "Ceiling finishes", ("3.3.1",)),
    ("3.3.2", "Suspended ceilings", ("3.3.2",)),
    ("3.3", "Other ceiling work", ("3.3.",)),
    ("4.1.1", "General fittings", ("4.1.1",)),
    ("4.1.2", "Kitchen fittings", ("4.1.2",)),
    ("4", "Other fittings", ("4.",)),
    ("5.1", "Sanitary installations", ("5.1.",)),
    ("5.3", "Disposal installations", ("5.3.",)),
    ("5.4", "Water installations", ("5.4.",)),
    ("5.5", "Heat source", ("5.5.",)),
    ("5.6", "Space heating and cooling", ("5.6.",)),
    ("5.7", "Ventilation", ("5.7.",)),
    ("5.8.1", "Electrical mains", ("5.8.1",)),
    ("5.8.2", "Power", ("5.8.2",)),
    ("5.8.3", "Lighting", ("5.8.3",)),
    ("5.8", "Other electrical", ("5.8.",)),
    ("5.11", "Fire and lightning protection", ("5.11.",)),
    ("5.12", "Communications, security and controls", ("5.12.",)),
    ("5.14", "Builder's work in connection", ("5.14.",)),
    ("5", "Other services", ("5.",)),
    ("7.1", "Minor demolition and alterations", ("7.1.",)),
    ("7", "Other work to existing buildings", ("7.", "7")),
    ("8.1", "Site preparation", ("8.1.",)),
    ("8.2", "Roads, paths and paving", ("8.2.",)),
    ("8.3", "Soft landscaping", ("8.3.",)),
    ("8.4", "Fencing and external walls", ("8.4.",)),
    ("8.6", "External drainage", ("8.6.",)),
    ("8.7", "External services", ("8.7.",)),
    ("8", "Other external works", ("8.", "6.", "6")),
    ("9", "Preliminaries", ("9",)),
    ("13", "Risk allowances", ("13", "10", "11", "12")),
]
NAMES = {q: n for q, n, _ in QUESTIONS}


def question(code: str | None) -> str | None:
    c = str(code or "")
    for qid, _, codes in QUESTIONS:
        if any(c.startswith(p) if p.endswith(".") else (c == p or c.startswith(p + ".")) for p in codes):
            return qid
    return None


def _close(a: float, b: float) -> float:
    return min(a, b) / max(a, b) if max(a, b) > 0 else 1.0


def right_at(firm: list[dict], ours: list[dict], groups: list[dict], tol: float, once: bool = False) -> set[str]:
    """Firm refs quantity right at this tolerance: the item group's total in his unit within tol of his (the rule of
    judge_flow.qty_right, which uses 25%). once: totals by the one counting rule (judge_flow.side_total)."""
    fr, orr = {x["ref"]: x for x in firm}, {x["ref"]: x for x in ours}
    right = set()
    for g in groups:
        if once:
            fs = F.side_total([fr[r] for r in g.get("firm", []) if r in fr], True)
            os_ = F.side_total([orr[r] for r in g.get("ours", []) if r in orr], True)
            ok = {u for u in fs if fs[u] and u in os_ and abs(os_[u] / fs[u] - 1) <= tol + 1e-9}
            right |= {r for r in g.get("firm", []) if r in fr and fr[r].get("unit") in ok}
            continue
        fs, os_ = defaultdict(float), defaultdict(float)
        for r in g.get("firm", []):
            x = fr.get(r)
            if x and x.get("unit") and x.get("quantity") is not None:
                fs[x["unit"]] += x["quantity"]
        for r in g.get("ours", []):
            x = orr.get(r)
            if x and x.get("unit") and x.get("quantity") is not None:
                os_[x["unit"]] += x["quantity"]
        ok = {u for u in fs if fs[u] and u in os_ and abs(os_[u] / fs[u] - 1) <= tol + 1e-9}
        right |= {r for r in g.get("firm", []) if r in fr and fr[r].get("unit") in ok}
    return right


def card(firm: list[dict], ours: list[dict], groups: list[dict], kinds: dict, weights: dict[str, float],
         tol: float | None = None, once: bool = False) -> dict:
    """{question id: answers} for one job and draft: only the questions his take-off has a counted line in.
    tol None: the saved quantity-right verdicts (25%); else rebuilt at that tolerance."""
    base = M.base_refs(firm, kinds)
    right = ({r for g in groups for r in g.get("right", [])} if tol is None else right_at(firm, ours, groups, tol, once))
    fq, oq = defaultdict(list), defaultdict(list)
    for f in firm:
        fq[question(f.get("code"))].append(f)
    for o in ours:
        oq[question(o.get("code"))].append(o)
    priced = bool(weights)
    out = {}
    for q, fl in fq.items():
        counted = [f for f in fl if f["ref"] in base]
        if q is None or not counted:
            continue
        his_u, our_u, n_u = defaultdict(float), defaultdict(float), defaultdict(int)
        for f in counted:
            his_u[f["unit"]] += f["quantity"]
            n_u[f["unit"]] += 1
        for o in oq.get(q, []):
            if o.get("unit") in his_u and o.get("quantity"):
                our_u[o["unit"]] += o["quantity"]
        cm = sum(weights.get(f["ref"], 0.0) for f in counted)
        out[q] = {"counted": len(counted),
                  "qty_right": round(sum(f["ref"] in right for f in counted) / len(counted), 4),
                  "size_close": round(sum(n_u[u] * _close(our_u[u], his_u[u]) for u in his_u) / len(counted), 4),
                  "his_share": round(sum(weights.get(f["ref"], 0.0) for f in fl), 4) if priced else None,
                  "counted_share": round(cm, 4) if priced else None,
                  "money_right": round(sum(weights.get(f["ref"], 0.0) for f in counted if f["ref"] in right) / cm, 4)
                  if priced and cm else None}
    return out


def job_score(c: dict) -> dict:
    """Mean qty right over the job's questions: money-weighted where priced, and the plain mean beside it."""
    if not c:
        return {"questions": 0, "weighted": None, "plain": None, "weighting": None}
    plain = statistics.mean(a["qty_right"] for a in c.values())
    w = {q: a["counted_share"] for q, a in c.items() if a.get("counted_share")}
    if w:
        return {"questions": len(c), "weighting": "money", "plain": round(plain, 4),
                "weighted": round(sum(c[q]["qty_right"] * v for q, v in w.items()) / sum(w.values()), 4)}
    return {"questions": len(c), "weighting": "equal", "plain": round(plain, 4), "weighted": round(plain, 4)}


def cards(golden: Path, wdir: Path, runs: list[Path], tol: float | None = None, once: bool = False,
          pull: bool = False) -> dict:
    """once (off by default, ADR 0052): groups rebuilt by the one counting rule (money_right.regroup). pull: with the
    code pull (ADR 0081)."""
    out = {}
    for run in runs:
        for jd in sorted(p for p in run.iterdir() if (p / "plain" / F.OUT_FILE).exists() and R.JOB_RE.match(p.name)):
            firm, ours = Q.job_lines(golden, jd, once)
            kinds = json.loads((golden / jd.name / K.FILE).read_text(encoding="utf-8"))
            groups = M.regroup(golden, jd, once, pull=pull)[0]
            out.setdefault(run.name, {})[jd.name] = card(firm, ours, groups, kinds, M.load_weights(wdir, jd.name), tol,
                                                         once)
    return out


FIELDS = ("qty_right", "size_close", "his_share", "money_right")


def pooled(res: dict) -> dict[str, dict]:
    """Mean of each answer per question over every job and draft that asks it; "jobs" = jobs that ask it."""
    vals, jobs = defaultdict(lambda: defaultdict(list)), defaultdict(set)
    for by_job in res.values():
        for job, c in by_job.items():
            for q, a in c.items():
                jobs[q].add(job)
                for k in FIELDS:
                    if a.get(k) is not None:
                        vals[q][k].append(a[k])
    return {q: {"jobs": len(jobs[q])} | {k: round(statistics.mean(vals[q][k]), 4) if vals[q][k] else None
                                         for k in FIELDS} for q, _, _ in QUESTIONS if q in jobs}


def informative(right: dict | None, wrong: dict | None, margin: float = MARGIN) -> str | None:
    """"yes"; "no: both 0" (we never get it right, so it cannot tell); "no: wrong job as good" (within margin or
    above); None when untested."""
    if not right or not wrong or right.get("qty_right") is None or wrong.get("qty_right") is None:
        return None
    if right["qty_right"] - wrong["qty_right"] > margin:
        return "yes"
    return "no: both 0" if right["qty_right"] == wrong["qty_right"] == 0 else "no: wrong job as good"


def spread(right: dict, wrong: dict, margin: float = MARGIN, min_lines: int = MIN_LINES) -> dict[str, dict]:
    """Per question: qty right of the right drafts (mean over jobs and drafts) against the wrong-job drafts.
    flag        on the WRONG MEAN (every job and wrong draft): "yes" when right beats it by more than margin.
    best wrong  the best wrong draft per job, averaged; tested only on jobs where the question has at least
                min_lines of his counted lines: below that, one line moves the score by more than the margin and the
                best of five small samples runs high (E28: with fewer than 20 lines it came within 5 points on 38-69%
                of questions the mean called informative, at 20 or more on none). "close" = tested jobs whose best
                wrong draft comes within margin of the right drafts; None when no job has enough lines."""
    rq, wq, n = defaultdict(lambda: defaultdict(list)), defaultdict(lambda: defaultdict(list)), defaultdict(dict)
    for res, acc in ((right, rq), (wrong, wq)):
        for by_job in res.values():
            for job, c in by_job.items():
                for q, a in c.items():
                    acc[q][job].append(a["qty_right"])
                    if acc is rq:
                        n[q][job] = a.get("counted", 0)
    out = {}
    for q, by_job in rq.items():
        r_job = {j: statistics.mean(v) for j, v in by_job.items()}
        best = {j: max(wq[q][j]) for j in r_job if wq[q].get(j)}
        if not best:
            out[q] = {"right": round(statistics.mean(r_job.values()), 4), "wrong_mean": None, "best_wrong": None,
                      "tested_jobs": 0, "close_jobs": None, "jobs": len(r_job), "flag": None}
            continue
        r = statistics.mean(r_job[j] for j in best)
        wm = statistics.mean(x for j in best for x in wq[q][j])
        tested = [j for j in best if n[q].get(j, 0) >= min_lines]
        out[q] = {"right": round(r, 4), "wrong_mean": round(wm, 4), "best_wrong": round(statistics.mean(best.values()), 4),
                  "tested_jobs": len(tested), "jobs": len(best),
                  "close_jobs": sum(best[j] >= r_job[j] - margin for j in tested) if tested else None,
                  "flag": informative({"qty_right": r}, {"qty_right": wm}, margin)}
    return out


def headline(runs: list[Path], wrong: list[Path], golden: Path | None = None, wrong_golden: Path | None = None,
             once: bool = False, pull: bool = False) -> dict[str, dict]:
    """Per job: the saved headline quantity right (judge-flow.json) of each right draft and each wrong-job draft;
    "separates" when every right draft beats every wrong one. once: rebuilt by the one counting rule (needs golden).
    pull: both sides with the code pull (item family, one candidate; ADR 0081), so the control sees the rule too."""
    def scores(rs, g):
        out = defaultdict(list)
        for run in rs:
            for jd in sorted(p for p in run.iterdir() if (p / "plain" / F.OUT_FILE).exists() and R.JOB_RE.match(p.name)):
                s = M.regroup(g, jd, once, pull=pull)[1].get("headline_qty")
                if s is not None:
                    out[jd.name].append(s)
        return out
    r, w = scores(runs, golden), scores(wrong, wrong_golden or golden)
    return {j: {"right": v, "wrong": w.get(j, []), "separates": bool(w.get(j)) and min(v) > max(w[j]),
                "gap": round(min(v) - max(w[j]), 4) if w.get(j) else None} for j, v in sorted(r.items())}


def to_markdown(right: dict, wrong: dict | None = None, head: dict | None = None) -> str:
    pct = lambda x: "-" if x is None else f"{x:.0%}"
    p = pooled(right)
    rows = ["| Job | Draft | Questions asked | Score (weighting) | Plain mean |", "|---|---|---|---|---|"]
    for side, res in (("right", right), ("wrong job", wrong or {})):
        for run, by_job in res.items():
            for job, c in by_job.items():
                s = job_score(c)
                rows.append(f"| {job} | {run} ({side}) | {s['questions']} | {pct(s['weighted'])} ({s['weighting']}) | "
                            f"{pct(s['plain'])} |")
    if head:
        rows += ["", "| Job | Headline qty right: right drafts | wrong drafts (min-max) | Separates every wrong |",
                 "|---|---|---|---|"]
        for j, h in head.items():
            ws = h["wrong"]
            rows.append(f"| {j} | {' / '.join(pct(x) for x in h['right'])} | "
                        f"{pct(min(ws)) + '-' + pct(max(ws)) if ws else '-'} ({len(ws)}) | "
                        f"{'yes' if h['separates'] else '**no**'} |")
    sp = spread(right, wrong or {})
    rows += ["", "| NRM | Question | Jobs | His share of money | Qty right: right | wrong mean | best wrong | "
             "Best-of-5 close (jobs with 20+ lines) | Size close (right) | Money right (right) | Informative |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    order = {q: i for i, (q, _, _) in enumerate(QUESTIONS)}
    for q, a in sorted(p.items(), key=lambda x: (-(x[1]["his_share"] or 0), order[x[0]])):
        x = sp.get(q, {})
        f = x.get("flag")
        rows.append(f"| {q} | {NAMES[q]} | {a['jobs']} | {pct(a['his_share'])} | {pct(x.get('right'))} | "
                    f"{pct(x.get('wrong_mean'))} | {pct(x.get('best_wrong'))} | "
                    f"{'-' if x.get('close_jobs') is None else str(x['close_jobs']) + '/' + str(x['tested_jobs'])} | "
                    f"{pct(a['size_close'])} | {pct(a['money_right'])} | "
                    f"{'-' if f is None else f if f == 'yes' else '**' + f + '**'} |")
    return "\n".join(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.scorecard", description=__doc__.split("\n")[0])
    ap.add_argument("--golden", required=True, type=Path)
    ap.add_argument("--weights", required=True, type=Path, help="laptop folder of <job>.json shares (outside git)")
    ap.add_argument("--runs", required=True, nargs="+", type=Path)
    ap.add_argument("--wrong", nargs="+", type=Path, help="wrong-job drafts, for contrast")
    ap.add_argument("--wrong-golden", type=Path, help="golden for the wrong-job drafts (default: --golden)")
    ap.add_argument("--tol", type=float, help="rebuild quantity right at this tolerance (default: saved, 25%%)")
    ap.add_argument("--json", type=Path, help="also write every job's card here (laptop, outside git)")
    ap.add_argument("--once", action="store_true", help="groups by the one counting rule (ADR 0052; off by default)")
    ap.add_argument("--pull", action="store_true", help="our unmatched lines join the one group of their item family; a firm group with no line of ours takes its one candidate (ADR 0081)")
    a = ap.parse_args(argv)
    right = cards(a.golden, a.weights, a.runs, a.tol, a.once, a.pull)
    wrong = cards(a.wrong_golden or a.golden, a.weights, a.wrong, a.tol, a.once, a.pull) if a.wrong else None
    head = headline(a.runs, a.wrong, a.golden, a.wrong_golden, a.once, a.pull) if a.wrong else None
    if a.json:
        a.json.write_text(json.dumps({"right": right, "wrong": wrong, "spread": spread(right, wrong or {}),
                                      "headline": head}, indent=1) + "\n", encoding="utf-8")
    print(to_markdown(right, wrong, head))
    return 0


if __name__ == "__main__":
    sys.exit(main())
