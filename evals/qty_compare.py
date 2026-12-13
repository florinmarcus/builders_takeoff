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


def rescore(golden: Path, jd: Path, once: bool = False, bykey: bool = False, key_ours=None, join: bool = False) -> dict:
    """Groups and quantity right from the saved matches of one job; writes them back into judge-flow.json.
    bykey (needs once): the judge's groups mended by key first (judge_flow.key_regroup, E38). join: our unpaired
    storey lines of one total join their sibling's group (judge_flow.storey_join, E41). key_ours: a function
    that keys our lines in place before scoring (the keyed wrong-job control only; never a scorer default)."""
    if bykey and not once:
        raise ValueError("bykey needs once: firm keys come from the area tags")
    p = jd / "plain" / F.OUT_FILE
    data = json.loads(p.read_text(encoding="utf-8"))
    firm, ours = Q.job_lines(golden, jd, once)
    if key_ours:
        key_ours(ours)
    kinds = json.loads((golden / jd.name / K.FILE).read_text(encoding="utf-8"))
    if bykey and F.judge_mode(data) != "pair":
        raise F.ModeError(f"{p}: bykey mends the pair judge's groups; a node-judge file has none to mend")
    groups = F.groups_from(data, firm, ours, kinds)
    moves = []
    if bykey:
        groups, moves = F.key_regroup(firm, ours, groups)
    joins = []
    if join:
        groups, joins = F.storey_join(ours, groups, firm)
    q = F.qty_right(firm, ours, groups, kinds, once)
    data["qty_groups"] = q.pop("qty_groups")
    data["score"] = (data["score"] | q | F.mode_stamp(golden, jd.name, once, bykey, join)
                     | {"key_moves": len(moves), "storey_joins": len(joins)})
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


def compare_job(golden: Path, job: str, a: list[dict], b: list[dict], by: str = "cluster",
                weights: dict[str, float] | None = None, drawn: bool = False) -> dict:
    """McNemar of one job. by="cluster": firm lines sharing a group are one unit (default); by="line": each firm
    line is its own unit (ADR 0033 wording). Noise (ADR 0036): side A's first two drafts against each other; a job is
    significantly worse only when it loses more than it wins, p < 0.05 and lost > noise. weights: the firm's priced
    shares (money right, laptop only); adds the same McNemar on priced lines and the money share lost and won."""
    firm = Q.J.firm_lines(golden, job)
    base = base_lines(golden, job, firm)
    if drawn:                                   # headline (ADR 0060): only the firm lines the documents show
        from evals import drawn as T
        keep = T.drawn_refs(golden, job)
        if keep is None:
            raise F.ModeError(f"{job}: no drawn-tags.json; run python -m evals.drawn first")
        base &= keep
    cl = clusters(base, a + b) if by == "cluster" else [{r} for r in sorted(base)]
    ra, rb = side_right(cl, a), side_right(cl, b)
    lost = sum(1 for x, y in zip(ra, rb) if x and not y)
    won = sum(1 for x, y in zip(ra, rb) if not x and y)
    noise = None
    if len(a) > 1:
        n1, n2 = side_right(cl, a[:1]), side_right(cl, a[1:2])
        noise = sum(1 for x, y in zip(n1, n2) if x != y)
    out = {"clusters": len(cl), "right_a": sum(ra), "right_b": sum(rb), "lost": lost, "won": won,
           "p": round(C.binom_p(lost, won), 4), "noise": noise}
    if weights:
        priced = [i for i, c in enumerate(cl) if any(r in weights for r in c)]
        w = [sum(weights.get(r, 0.0) for r in cl[i]) for i in range(len(cl))]
        tot = sum(w[i] for i in priced) or 1.0
        pl = [i for i in priced if ra[i] and not rb[i]]
        pw = [i for i in priced if not ra[i] and rb[i]]
        out["money"] = {"units": len(priced), "lost": len(pl), "won": len(pw), "p": round(C.binom_p(len(pl), len(pw)), 4),
                        "lost_share": round(sum(w[i] for i in pl) / tot, 4), "won_share": round(sum(w[i] for i in pw) / tot, 4),
                        "right_a": round(sum(w[i] for i in priced if ra[i]) / tot, 4),
                        "right_b": round(sum(w[i] for i in priced if rb[i]) / tot, 4)}
    return out


def _drafts(runs: list[Path], job: str, mode: str | None = None, golden: Path | None = None) -> list[dict]:
    """The side's saved judge files of one job: all of one count mode (`mode` when given) and one set of rule hashes,
    else ModeError. The two sides may differ (that is what a before/after compares)."""
    out = []
    for run in runs:
        if (run / job / "plain" / F.OUT_FILE).exists():
            out.append(F.load_flow(run / job, mode))
    modes = {tuple(d["score"].get(k) for k in ("count_mode", "count_rules", "tags_rules")) + (F.judge_mode(d),)
             for d in out}
    if len(modes) > 1:
        raise F.ModeError(f"{job}: one side mixes count modes, rule hashes or judges {sorted(map(str, modes))}")
    return out


def compare(golden: Path, a_runs: list[Path], b_runs: list[Path], by: str = "cluster",
            weights_dir: Path | None = None, mode_a: str | None = None, mode_b: str | None = None,
            drawn: bool = False) -> dict:
    jobs = sorted({p.name for run in a_runs + b_runs for p in run.iterdir() if p.is_dir() and R.JOB_RE.match(p.name)})
    res = {}
    for job in jobs:
        a, b = _drafts(a_runs, job, mode_a, golden), _drafts(b_runs, job, mode_b, golden)
        if a and b and F.judge_mode(a[0]) != F.judge_mode(b[0]):
            raise F.ModeError(f"{job}: side A judged by {F.judge_mode(a[0])}, side B by {F.judge_mode(b[0])}; "
                              f"compare like with like")
        if a and b:
            w = None
            if weights_dir:
                wp = weights_dir / f"{job}.json"
                w = json.loads(wp.read_text(encoding="utf-8")).get("weights") if wp.exists() else None
            res[job] = compare_job(golden, job, a, b, by, w, drawn) | {
                f"{k}_{s}": d[0]["score"].get(k) for s, d in (("a", a), ("b", b))
                for k in ("count_mode", "count_rules", "tags_rules")} | {"judge_mode": F.judge_mode(a[0])}
    lost, won = sum(r["lost"] for r in res.values()), sum(r["won"] for r in res.values())
    worse = [j for j, r in res.items() if r["lost"] > r["won"] and r["p"] < C.ALPHA and r["lost"] > (r["noise"] or 0)]
    p = C.binom_p(lost, won)
    verdict = ("better" if p < C.ALPHA and won > lost and not worse else
               "worse" if (p < C.ALPHA and lost > won) or worse else "no clear change")
    out = {"jobs": res, "lost": lost, "won": won, "p": round(p, 4), "worse_jobs": worse, "verdict": verdict, "by": by,
           "lines": "drawn" if drawn else "all"}
    mj = {j: r["money"] for j, r in res.items() if r.get("money")}
    if mj:
        ml, mw = sum(m["lost"] for m in mj.values()), sum(m["won"] for m in mj.values())
        out["money"] = {"lost": ml, "won": mw, "p": round(C.binom_p(ml, mw), 4),
                        "worse_jobs": [j for j, m in mj.items() if m["lost"] > m["won"] and m["p"] < C.ALPHA]}
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.qty_compare", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("rescore")
    r.add_argument("--golden", required=True, type=Path)
    r.add_argument("--runs", required=True, nargs="+", type=Path)
    r.add_argument("--once", action="store_true", help="the one counting rule, with firm area tags (E25, ADR 0052; off by default)")
    r.add_argument("--bykey", action="store_true", help="with --once: mend the judge's groups by key (E38; off by default)")
    r.add_argument("--join", action="store_true", help="join our unpaired storey lines of one total to their sibling's group (E41)")
    c = sub.add_parser("compare")
    c.add_argument("--golden", required=True, type=Path)
    c.add_argument("--a", required=True, nargs="+", type=Path)
    c.add_argument("--b", required=True, nargs="+", type=Path)
    c.add_argument("--by", choices=("cluster", "line"), default="cluster",
                   help="McNemar unit: firm lines sharing a group (default) or each firm line")
    c.add_argument("--mode-a", choices=("plain", "once", "plain+join", "once+join"), help="refuse side A files of another count mode")
    c.add_argument("--mode-b", choices=("plain", "once", "plain+join", "once+join"), help="refuse side B files of another count mode")
    c.add_argument("--weights", type=Path, help="laptop folder of <job>.json money shares: McNemar on priced lines too")
    c.add_argument("--drawn", action="store_true", help="headline: only the firm lines the documents show (ADR 0060)")
    a = ap.parse_args(argv)
    pct = lambda x: "-" if x is None else f"{x:.0%}"
    if a.cmd == "rescore":
        print("| Run | Job | Quantity right | Lines right / measured lines |")
        print("|---|---|---|---|")
        for run in a.runs:
            for jd in sorted(p for p in run.iterdir() if p.is_dir() and (p / "plain" / F.OUT_FILE).exists()):
                s = rescore(a.golden, jd, a.once, a.bykey, join=a.join)
                print(f"| {run.name} | {jd.name} | {pct(s['headline_qty'])} | {s['qty_right']}/{s['qty_lines']} |")
        return 0
    res = compare(a.golden, a.a, a.b, a.by, a.weights, a.mode_a, a.mode_b, a.drawn)
    print(f"| Job | Units ({a.by}) | Right A | Right B | Lost | Won | Noise | p | Money lost / won (p) |")
    print("|---|---|---|---|---|---|---|---|---|")
    for j, x in res["jobs"].items():
        m = x.get("money")
        ms = f"{m['lost']} ({m['lost_share']:.1%}) / {m['won']} ({m['won_share']:.1%}) ({m['p']})" if m else "-"
        print(f"| {j} | {x['clusters']} | {x['right_a']} | {x['right_b']} | {x['lost']} | {x['won']} | "
              f"{'-' if x['noise'] is None else x['noise']} | {x['p']} | {ms} |")
    print(f"\nPooled: lost {res['lost']}, won {res['won']}, p {res['p']}. Verdict: **{res['verdict']}**")
    if res.get("money"):
        m = res["money"]
        print(f"Money (priced lines): lost {m['lost']}, won {m['won']}, p {m['p']}; worse jobs {m['worse_jobs'] or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
