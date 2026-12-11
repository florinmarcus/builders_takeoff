"""Quantity right: rescore saved judge v3 verdicts, and compare before and after a change (E15).

    rescore   rebuild the item groups from the judge's saved matches (plain code, no model) and write the score
    compare   McNemar on quantity right, counted per cluster, not per line: firm lines that share a group in any
              draft of either side are one cluster (they go right or wrong together, so counting them one by one
              would overstate the evidence). A cluster is right on a side only when every draft of that side gets
              all its lines right (ADR 0036: our drafts' own swing must not pass for a gain).

    python -m evals.qty_compare rescore --golden IDEAL --runs RUN [RUN ...]
    python -m evals.qty_compare compare --golden IDEAL --a RUN [RUN ...] --b RUN [RUN ...]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from evals import compare as C
from evals import judge_flow as F
from evals import judge_nrm as N
from evals import kinds as K
from evals import qty_groups as Q
from evals import run as R


def rescore(golden: Path, jd: Path, joins=()) -> dict:
    """Groups and quantity right from the saved matches of one job; writes them back into judge-flow.json."""
    p = jd / "plain" / F.OUT_FILE
    data = json.loads(p.read_text(encoding="utf-8"))
    firm, ours = Q.job_lines(golden, jd)
    kinds = json.loads((golden / jd.name / K.FILE).read_text(encoding="utf-8"))
    q = F.qty_right(firm, ours, F.match_groups(firm, ours, data["pieces"], kinds, joins), kinds, joins)
    data["qty_groups"] = q.pop("qty_groups")
    data["score"] = data["score"] | q
    p.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    return data["score"]


def base_lines(golden: Path, job: str, firm: list[dict]) -> set[str]:
    kinds = json.loads((golden / job / K.FILE).read_text(encoding="utf-8"))
    return {f["ref"] for f in firm if kinds.get(N._key(f)) == "measured" and f.get("unit") not in (None, "", "item")
            and f.get("quantity") is not None}


def clusters(base: set[str], drafts: list[dict]) -> list[set[str]]:
    """Firm lines joined when they share a group in any draft; a line in no group is its own cluster."""
    parent = {r: r for r in base}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for d in drafts:
        for g in d.get("qty_groups") or []:
            refs = [r for r in g["firm"] if r in parent]
            for r in refs[1:]:
                parent[find(r)] = find(refs[0])
    out: dict[str, set[str]] = {}
    for r in base:
        out.setdefault(find(r), set()).add(r)
    return list(out.values())


def right_set(d: dict) -> set[str]:
    return {r for g in d.get("qty_groups") or [] for r in g.get("right", [])}


def side_right(cl: list[set[str]], drafts: list[dict]) -> list[bool]:
    """Per cluster: right in every draft of this side (all its lines right)."""
    rs = [right_set(d) for d in drafts]
    return [all(c <= r for r in rs) for c in cl]


def compare_job(golden: Path, job: str, a: list[dict], b: list[dict]) -> dict:
    firm = Q.J.firm_lines(golden, job)
    cl = clusters(base_lines(golden, job, firm), a + b)
    ra, rb = side_right(cl, a), side_right(cl, b)
    lost = sum(1 for x, y in zip(ra, rb) if x and not y)
    won = sum(1 for x, y in zip(ra, rb) if not x and y)
    return {"clusters": len(cl), "right_a": sum(ra), "right_b": sum(rb), "lost": lost, "won": won,
            "p": round(C.binom_p(lost, won), 4)}


def _drafts(runs: list[Path], job: str) -> list[dict]:
    out = []
    for run in runs:
        p = run / job / "plain" / F.OUT_FILE
        if p.exists():
            out.append(json.loads(p.read_text(encoding="utf-8")))
    return out


def compare(golden: Path, a_runs: list[Path], b_runs: list[Path]) -> dict:
    jobs = sorted({p.name for run in a_runs + b_runs for p in run.iterdir() if p.is_dir() and R.JOB_RE.match(p.name)})
    res = {}
    for job in jobs:
        a, b = _drafts(a_runs, job), _drafts(b_runs, job)
        if a and b:
            res[job] = compare_job(golden, job, a, b)
    lost, won = sum(r["lost"] for r in res.values()), sum(r["won"] for r in res.values())
    worse = [j for j, r in res.items() if r["lost"] > r["won"] and r["p"] < C.ALPHA]
    p = C.binom_p(lost, won)
    verdict = ("better" if p < C.ALPHA and won > lost and not worse else
               "worse" if (p < C.ALPHA and lost > won) or worse else "no clear change")
    return {"jobs": res, "lost": lost, "won": won, "p": round(p, 4), "worse_jobs": worse, "verdict": verdict}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.qty_compare", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("rescore")
    r.add_argument("--golden", required=True, type=Path)
    r.add_argument("--runs", required=True, nargs="+", type=Path)
    r.add_argument("--joins", nargs="*", default=[], choices=F.JOINS,
                   help="group joins to try (E16), off by default: none passed the wrong-draft guard")
    c = sub.add_parser("compare")
    c.add_argument("--golden", required=True, type=Path)
    c.add_argument("--a", required=True, nargs="+", type=Path)
    c.add_argument("--b", required=True, nargs="+", type=Path)
    a = ap.parse_args(argv)
    pct = lambda x: "-" if x is None else f"{x:.0%}"
    if a.cmd == "rescore":
        print("| Run | Job | Quantity right | Lines right / measured lines |")
        print("|---|---|---|---|")
        for run in a.runs:
            for jd in sorted(p for p in run.iterdir() if p.is_dir() and (p / "plain" / F.OUT_FILE).exists()):
                s = rescore(a.golden, jd, tuple(a.joins))
                print(f"| {run.name} | {jd.name} | {pct(s['headline_qty'])} | {s['qty_right']}/{s['qty_lines']} |")
        return 0
    res = compare(a.golden, a.a, a.b)
    print("| Job | Clusters | Right A | Right B | Lost | Won | p |")
    print("|---|---|---|---|---|---|---|")
    for j, x in res["jobs"].items():
        print(f"| {j} | {x['clusters']} | {x['right_a']} | {x['right_b']} | {x['lost']} | {x['won']} | {x['p']} |")
    print(f"\nPooled: lost {res['lost']}, won {res['won']}, p {res['p']}. Verdict: **{res['verdict']}**")
    return 0


if __name__ == "__main__":
    sys.exit(main())
