"""Money by band: a second view next to the line bands (Florin, 11 Dec; bands ADR 0074). Plain code, no model.

Scores are bands, by number only (within 10%, within 25%, within 50%; >50%, unit mismatch, not found), never a
word label. "Money right" is the old name of money within 25%. The line bands count every measured line the same. Here each of the firm's lines is weighted by its share of the
firm's own priced total, so a miss on the roof or blockwork weighs more than a miss on paint. Never the headline:
one firm's rates, provisional sums and prelims can mislead, and a cheap line still counts in quantity right.

Weights live on the laptop only, outside git (the firm's prices never enter the repo): one JSON per job,
{"weights": {firm ref: share of his priced total}, ...}, shares only, no money. They are built by a laptop script
that joins the firm's workbook line totals to the golden line refs.

    money bands   share of his priced money in the counted lines (measured, with a unit) whose item group total
                  is within 10, 25 and 50% of his (cumulative), and per exclusive band; money_right = within 25%
    by cause      the same money split: right, wrong amount (ours in his unit, off by more than 25%), different
                  unit (ours in the group, none in his unit), not found (nothing of ours in the group)
    outside       his money in lines quantity right does not count (item, package, allowance, running)

    python -m evals.money_right --golden IDEAL --weights DIR --runs RUN [RUN ...] [--once]

--once (off by default, ADR 0052): the item groups are rebuilt from the judge's saved matches with the one counting
rule (evals/count_once.py, firm area tags), so money right and quantity right are measured under the same rule.
Off: the groups saved in judge-flow.json, as before.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from evals import judge_flow as F
from evals import judge_nrm as N
from evals import kinds as K
from evals import qty_groups as Q

CAUSES = ("right", "wrong_amount", "different_unit", "not_found")
TOL = 0.25


def causes(firm: list[dict], ours: list[dict], groups: list[dict], base: set[str]) -> dict[str, str]:
    """Cause per counted firm line, from the saved item groups (judge-flow.json qty_groups)."""
    orr = {x["ref"]: x for x in ours}
    right = {r for g in groups for r in g.get("right", [])}
    group_of = {r: g for g in groups for r in g.get("firm", [])}
    unit = {f["ref"]: f.get("unit") for f in firm}
    out = {}
    for r in base:
        if r in right:
            out[r] = "right"
            continue
        g = group_of.get(r)
        mine = [orr[o] for o in (g or {}).get("ours", []) if o in orr]
        if not mine:
            out[r] = "not_found"
        elif any(o.get("unit") == unit[r] and o.get("quantity") is not None for o in mine):
            out[r] = "wrong_amount"
        else:
            out[r] = "different_unit"
    return out


def base_refs(firm: list[dict], kinds: dict) -> set[str]:
    """The quantity-right base (judge_flow.qty_right): measured lines with a quantity and a unit other than item."""
    return {f["ref"] for f in firm if kinds.get(N._key(f)) == "measured" and f.get("unit") not in (None, "", "item")
            and f.get("quantity") is not None}


def money_right(firm: list[dict], ours: list[dict], groups: list[dict], kinds: dict, weights: dict[str, float],
                top: int = 10, once: bool = False) -> dict:
    """Shares only. None where the job has no priced lines (the firm's workbook carries quantities only).
    Bands (ADR 0074): the counted lines per band (judge_flow.bands) and his counted money per band, both the
    exclusive bands and the cumulative within 10, 25 and 50%. Money within 25% is money right."""
    base = base_refs(firm, kinds)
    b = F.bands(firm, ours, groups, kinds, once)
    cause = causes(firm, ours, groups, base)
    priced = {r for r in base if r in weights}
    total = sum(weights.values())
    counted = sum(weights[r] for r in priced)
    by = {c: sum(weights[r] for r in priced if cause[r] == c) for c in CAUSES}
    qn = sum(1 for r in base if cause[r] == "right")
    fr = {f["ref"]: f for f in firm}
    misses = sorted((r for r in priced if cause[r] != "right"), key=lambda r: -weights[r])[:top]
    share = (lambda x: round(x / total, 4)) if total else (lambda x: None)
    return {"qty_lines": len(base), "qty_right": qn, "headline_qty": round(qn / len(base), 4) if base else None,
            "priced_lines": len(priced), "priced_share_of_counted_lines": round(len(priced) / len(base), 4) if base else None,
            "counted_share_of_money": share(counted),
            "money_right": round(by["right"] / counted, 4) if counted else None,
            "bands": b["counts"], "bands_within": b["cum"],
            "money_bands": {k: round(sum(weights[r] for r in priced if b["refs"][r] == k) / counted, 4)
                            if counted else None for k in F.BANDS},
            "money_within": {k: round(sum(weights[r] for r in priced if b["refs"][r] in F.CUM_OF[k]) / counted, 4)
                             if counted else None for k, _ in F.CUM},
            "money_by_cause": {c: round(by[c] / counted, 4) if counted else None for c in CAUSES},
            "top_misses": [{"ref": r, "code": fr[r].get("code"), "unit": fr[r].get("unit"),
                            "share_of_total": share(weights[r]), "cause": cause[r]} for r in misses]}


def load_weights(wdir: Path, job: str) -> dict[str, float]:
    p = wdir / f"{job}.json"
    return json.loads(p.read_text(encoding="utf-8")).get("weights", {}) if p.exists() else {}


def regroup(golden: Path, jd: Path, once: bool = False, bykey: bool = False, join: bool = False,
            pull: bool = False) -> tuple[list[dict], dict]:
    """(item groups with their right refs, score) of one job. Off: as saved in judge-flow.json. Once: rebuilt from
    the saved matches with the one counting rule, both sides alike (nothing written back; no model)."""
    if not once and not join and not pull:
        data = F.load_flow(jd, "plain")
        return data.get("qty_groups") or [], data.get("score") or {}
    data = json.loads((jd / "plain" / F.OUT_FILE).read_text(encoding="utf-8"))
    firm, ours = Q.job_lines(golden, jd, once)
    kinds = json.loads((golden / jd.name / K.FILE).read_text(encoding="utf-8"))
    groups = F.groups_from(data, firm, ours, kinds)
    if bykey:
        groups = F.key_regroup(firm, ours, groups)[0]
    if join:
        groups = F.storey_join(ours, groups, firm)[0]
    if pull:
        if F.judge_mode(data) != "pair":
            raise F.ModeError(f"{jd}: pull mends the pair judge's groups; a node-judge file has none to mend")
        groups = F.code_pull(firm, ours, groups)[0]
    q = F.qty_right(firm, ours, groups, kinds, once)
    return q.pop("qty_groups"), (q | F.mode_stamp(golden, jd.name, once, bykey, join, pull)
                                 | {"judge_mode": F.judge_mode(data)})


def job_money(golden: Path, wdir: Path, jd: Path, once: bool = False, bykey: bool = False, join: bool = False,
              pull: bool = False) -> dict:
    """Quantity and money right over the drawings-only set's firm lines (ADR 0073). The firm's money shares are
    kept for those lines only: a line no drawing shows is not in the set, so it is not our miss."""
    firm, ours = Q.job_lines(golden, jd, once)
    kinds = json.loads((golden / jd.name / K.FILE).read_text(encoding="utf-8"))
    w = load_weights(wdir, jd.name)
    refs = {f["ref"] for f in firm}
    w = {r: x for r, x in w.items() if r in refs}
    return money_right(firm, ours, regroup(golden, jd, once, bykey, join, pull)[0], kinds, w, once=once)


def to_markdown(res: dict) -> str:
    pct = lambda x: "-" if x is None else f"{x:.0%}"
    rows = ["| Run | Job | Lines within 10% | within 25% | within 50% | Money within 10% | within 25% | within 50% | "
            "Money: unit mismatch | not found | Counted lines' share of money |",
            "|---|---|---|---|---|---|---|---|---|---|---|"]
    for run, jobs in res.items():
        for job, s in jobs.items():
            n, w, mw, mb = s["qty_lines"], s["bands_within"], s["money_within"], s["money_bands"]
            rows.append(f"| {run} | {job} | " + " | ".join(F.band_text(w[k], n) for k, _ in F.CUM) + " | "
                        + " | ".join(pct(mw[k]) for k, _ in F.CUM) + f" | {pct(mb['unit_mismatch'])} | "
                        f"{pct(mb['not_found'])} | {pct(s['counted_share_of_money'])} |")
    rows += ["", "Top costliest misses (NRM code, unit, share of his total, cause):", ""]
    for run, jobs in res.items():
        for job, s in jobs.items():
            if s["top_misses"]:
                rows.append(f"- {run} {job}: " + "; ".join(
                    f"{m['code'] or '?'} {m['unit']} {m['share_of_total']:.1%} {m['cause']}" for m in s["top_misses"]))
    return "\n".join(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.money_right", description=__doc__.split("\n")[0])
    ap.add_argument("--golden", required=True, type=Path)
    ap.add_argument("--weights", required=True, type=Path, help="laptop folder of <job>.json shares (outside git)")
    ap.add_argument("--runs", required=True, nargs="+", type=Path)
    ap.add_argument("--json", type=Path, help="also write the shares here (laptop, outside git)")
    ap.add_argument("--once", action="store_true", help="groups by the one counting rule (ADR 0052; off by default)")
    ap.add_argument("--join", action="store_true", help="our unpaired storey lines of one total join their sibling's group (E41)")
    ap.add_argument("--pull", action="store_true", help="our unmatched lines join the one group of their item family; a firm group with no line of ours takes its one candidate (ADR 0081)")
    a = ap.parse_args(argv)
    res = {run.name: {jd.name: job_money(a.golden, a.weights, jd, a.once, join=a.join, pull=a.pull)
                      for jd in sorted(p for p in run.iterdir() if (p / "plain" / F.OUT_FILE).exists())}
           for run in a.runs}
    if a.json:
        a.json.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    print(to_markdown(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
