"""Compare two scorings of the same jobs (ADR 0033): which firm lines changed, and is the change more than noise?

Both sides must be judged with judge v2 (judge-nrm.json beside each take-off). For every job in both:
- Two drafts a side (ADR 0036): a line is covered on a side only when every draft covers it, and missed only when
  every draft misses it. A line that flips between a side's own drafts is noise and does not count.
- McNemar on the firm lines (covered = same or covers): only lines that changed count, lost against won; exact
  two-sided binomial p. Pooled over all jobs as well.
- Noise per job: the two "before" drafts compared with each other (lost plus won). A job is worse only when its
  before-after loss is significant and larger than that noise.
- A sign test over jobs (jobs better against jobs worse): lines inside one job share one draft, so the job is the
  honest unit; with few jobs it is weak, and says so.
- Quantities, split-aware: each line of ours is compared with the sum of the firm lines the judge paired with it as
  "same" (the firm often splits one item by room or floor). Within tolerance (score.TOLERANCE) and within 25%.

Plain code, no model. Ids and numbers only.

    python -m evals.compare --golden IDEAL --a RUN [RUN ...] --b RUN [RUN ...]
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

from evals import count_once as CO
from evals import judge as J
from evals import run as R
from evals.score import TOLERANCE

ALPHA = 0.05


def binom_p(lost: int, won: int) -> float:
    """Exact two-sided McNemar p (binomial, p = 0.5) for lost against won."""
    n, k = lost + won, min(lost, won)
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def covered(v: dict | None) -> bool:
    return v is not None and v.get("kind") in ("same", "covers")


def mcnemar(a: dict, b: dict) -> dict:
    """a, b: {firm ref: verdict}. Lines judged on both sides only."""
    refs = [r for r in a if r in b]
    lost = sum(1 for r in refs if covered(a[r]) and not covered(b[r]))
    won = sum(1 for r in refs if not covered(a[r]) and covered(b[r]))
    return {"lines": len(refs), "covered_a": sum(covered(a[r]) for r in refs),
            "covered_b": sum(covered(b[r]) for r in refs), "lost": lost, "won": won, "p": binom_p(lost, won)}


def stable(drafts: list[dict]) -> dict:
    """One side from its drafts: a line is covered only when every draft covers it, missed only when every draft
    misses it. Lines that flip between the side's own drafts are left out (ADR 0036)."""
    out = {}
    for r, v in drafts[0].items():
        if any(r not in d for d in drafts[1:]):
            continue
        if all(covered(d[r]) for d in drafts):
            out[r] = v
        elif not any(covered(d[r]) for d in drafts):
            out[r] = {"kind": "none"}
    return out


def split_qty(firm: dict[str, dict], ours: dict[str, dict], verdicts: dict) -> dict:
    """Each line of ours against the sum of the firm lines paired with it as same, in its unit."""
    groups = defaultdict(list)
    for r, v in verdicts.items():
        if v.get("kind") == "same" and v.get("ours") in ours and r in firm:
            groups[v["ours"]].append(firm[r])
    out = defaultdict(int)
    for oref, fl in groups.items():
        o = ours[oref]
        u, oq = o.get("unit"), o.get("quantity")
        part = [f for f in fl if f.get("unit") == u and f.get("quantity")]
        if not part or oq is None or u not in TOLERANCE:
            out["not_comparable"] += 1
            continue
        fs = sum(f["quantity"] for f in part)
        out["compared"] += 1
        out[f"{u}_n"] += 1
        if abs(oq - fs) <= TOLERANCE[u] * fs + 1e-9:
            out["ok"] += 1
            out[f"{u}_ok"] += 1
        if 0.8 <= oq / fs <= 1.25:
            out["within_25"] += 1
    return dict(out)


def group_closeness(firm: dict[str, dict], ours: dict[str, dict], verdicts: dict, once: bool = False) -> dict:
    """Quantity closeness on matched work only (W1.34): firm and our lines the judge linked ("same" or "covers")
    form one group; per unit, closeness = smaller sum / larger sum. Firm lines of equal quantity in one group are
    layers of the same area (board, skim, paint) and count once. With once (off by default, ADR 0052): both sides
    by the one counting rule (evals/count_once.py) instead. Items are left out (1 against 1 says nothing)."""
    parent: dict = {}

    def root(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for r, v in verdicts.items():
        if covered(v) and v.get("ours") in ours and r in firm:
            parent[root(("F", r))] = root(("O", v["ours"]))
    groups: dict = defaultdict(lambda: {"F": [], "O": []})
    for n in list(parent):
        groups[root(n)][n[0]].append(n[1])
    by_unit: dict = defaultdict(list)
    for g in groups.values():
        if once:
            fs_, os_t = CO.count_once([firm[r] for r in g["F"]]), CO.count_once([ours[o] for o in g["O"]])
            sums = {u: (fs_.get(u, 0.0), os_t.get(u, 0.0)) for u in set(fs_) | set(os_t)}
        else:
            sums = defaultdict(lambda: [0.0, 0.0])
            seen: dict = defaultdict(set)
            for r in g["F"]:
                f = firm[r]
                q, u = f.get("quantity"), f.get("unit")
                if q and round(q, 2) not in seen[u]:
                    seen[u].add(round(q, 2))
                    sums[u][0] += q
            for o in g["O"]:
                q, u = ours[o].get("quantity"), ours[o].get("unit")
                if q:
                    sums[u][1] += q
        for u, (fs, os_) in sums.items():
            if u != "item" and fs > 0 and os_ > 0:
                by_unit[u].append(min(fs, os_) / max(fs, os_))
    every = [c for cs in by_unit.values() for c in cs]
    return {"groups": len(every), "closeness": sum(every) / len(every) if every else None,
            "by_unit": {u: (sum(cs) / len(cs), len(cs)) for u, cs in sorted(by_unit.items())}}


def _jobs(runs: list[Path]) -> dict[str, list[Path]]:
    """Per job, the plain folder of every run that scored it (one draft per run), in run order."""
    found: dict[str, list[Path]] = defaultdict(list)
    for run in runs:
        for jd in sorted(p for p in run.iterdir() if p.is_dir() and R.JOB_RE.match(p.name)):
            if (jd / "plain" / "judge-nrm.json").exists() and (jd / "plain" / "takeoff.csv").exists():
                found[jd.name].append(jd / "plain")
    return dict(found)


def side(golden: Path, plain: Path, job: str, once: bool = False) -> tuple[dict, dict]:
    v = json.loads((plain / "judge-nrm.json").read_text(encoding="utf-8"))["verdicts"]
    firm = {f["ref"]: f for f in J.firm_lines(golden, job)}
    if once:
        CO.tag_firm(list(firm.values()), golden, job)
    ours = {o["ref"]: o for o in R.plain_lines(plain / "takeoff.csv")}
    return v, split_qty(firm, ours, v) | {"group": group_closeness(firm, ours, v, once)}


def compare(golden: Path, a_runs: list[Path], b_runs: list[Path], once: bool = False) -> dict:
    a, b = _jobs(a_runs), _jobs(b_runs)
    jobs, tot = {}, {"lost": 0, "won": 0}
    for job in sorted(set(a) & set(b)):
        sa = [side(golden, p, job, once=True) if once else side(golden, p, job) for p in a[job]]
        sb = [side(golden, p, job, once=True) if once else side(golden, p, job) for p in b[job]]
        m = mcnemar(stable([v for v, _ in sa]), stable([v for v, _ in sb]))
        # Noise: the two "before" drafts against each other (ADR 0036). One draft a side: no noise measured.
        noise = 0
        if len(sa) > 1:
            n = mcnemar(sa[0][0], sa[1][0])
            noise = n["lost"] + n["won"]
        jobs[job] = m | {"noise": noise, "drafts_a": len(sa), "drafts_b": len(sb),
                         "qty_a": sa[0][1], "qty_b": sb[0][1],
                         "groups_a": [q["group"] for _, q in sa if "group" in q],
                         "groups_b": [q["group"] for _, q in sb if "group" in q]}
        tot["lost"] += m["lost"]
        tot["won"] += m["won"]
    better = sum(1 for m in jobs.values() if m["won"] > m["lost"])
    worse = sum(1 for m in jobs.values() if m["lost"] > m["won"])
    worse_sig = [j for j, m in jobs.items()
                 if m["lost"] > m["won"] and m["p"] < ALPHA and m["lost"] > m["noise"]]
    pooled = binom_p(tot["lost"], tot["won"])
    verdict = ("better" if pooled < ALPHA and tot["won"] > tot["lost"] and not worse_sig else
               "worse" if (pooled < ALPHA and tot["lost"] > tot["won"]) or worse_sig else "no clear change")
    return {"jobs": jobs, "pooled": tot | {"p": pooled}, "sign": {"better": better, "worse": worse,
            "p": binom_p(worse, better)}, "worse_significant": worse_sig, "verdict": verdict}


def _qty_line(q: dict) -> str:
    n = q.get("compared", 0)
    if not n:
        return "no comparable lines"
    units = ", ".join(f"{u} {q.get(u + '_ok', 0)}/{q[u + '_n']}" for u in ("m2", "m", "nr", "m3", "t", "item")
                      if q.get(u + "_n"))
    return f"{q.get('ok', 0) / n:.0%} within tolerance, {q.get('within_25', 0) / n:.0%} within 25% ({units})"


def to_text(res: dict) -> str:
    out = ["| Job | Drafts A/B | Lines | Covered A | Covered B | Lost | Won | Noise | McNemar p |",
           "|---|---|---|---|---|---|---|---|---|"]
    for j, m in res["jobs"].items():
        out.append(f"| {j} | {m['drafts_a']}/{m['drafts_b']} | {m['lines']} | {m['covered_a']} | {m['covered_b']} | "
                   f"{m['lost']} | {m['won']} | {m['noise']} | {m['p']:.3g} |")
    p, s = res["pooled"], res["sign"]
    out += ["", f"Pooled: lost {p['lost']}, won {p['won']}, p = {p['p']:.3g}. "
                f"Jobs better {s['better']}, worse {s['worse']}, sign test p = {s['p']:.3g}.",
            f"Significantly worse jobs: {', '.join(res['worse_significant']) or 'none'}. Verdict: {res['verdict']}.",
            "", "Quantities, our line against the sum of the firm lines paired with it:"]
    for j, m in res["jobs"].items():
        out.append(f"- {j}: A {_qty_line(m['qty_a'])}; B {_qty_line(m['qty_b'])}")
    out += ["", "Matched work: closeness of each group of linked lines (layers once, items left out, mean of drafts):"]
    means: dict = {"A": [], "B": []}
    for j, m in res["jobs"].items():
        cells = []
        for s in ("A", "B"):
            gs = [g["closeness"] for g in m.get(f"groups_{s.lower()}") or [] if g["closeness"] is not None]
            if gs:
                means[s].append(sum(gs) / len(gs))
            cells.append(f"{sum(gs) / len(gs):.0%}" if gs else "-")
        out.append(f"- {j}: A {cells[0]}, B {cells[1]}")
    out.append("Mean over jobs: " + ", ".join(f"{s} {sum(v) / len(v):.0%}" for s, v in means.items() if v))
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.compare", description=__doc__.split("\n")[0])
    ap.add_argument("--golden", required=True, type=Path)
    ap.add_argument("--a", required=True, nargs="+", type=Path,
                    help="run folders before the change, one draft each (two for noise, ADR 0036)")
    ap.add_argument("--b", required=True, nargs="+", type=Path,
                    help="run folders after the change, one draft each (two for a fair test, ADR 0036)")
    ap.add_argument("--once", action="store_true",
                    help="matched-work closeness by the one counting rule with firm area tags (ADR 0052; off by default)")
    a = ap.parse_args(argv)
    print(to_text(compare(a.golden, a.a, a.b, a.once)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
