"""Money weights (Florin, 11 Dec): active share for the evals, and a risk-weighted check-first list for live jobs.
Plain code, no model. Index terms: a line's weight is its share of the job's money (quantity x rate / total),
like a market-cap weight; active share is how far our money mix sits from the firm's.

    active share  eval only. Price the firm's lines and ours with the firm's own rates, per NRM code and unit
                  (measured units only, not "item"). Each side's share of its priced total per key;
                  active share = 1/2 x sum |ours - his|. 0% = same money mix, 100% = nothing alike. "level" = our
                  priced total / his: the mix can match while every quantity is double. Reported at full code
                  (2.5.1|m2) and element (2.5|m2).
    risk list     needs no reference, so it works on a new job. Rates and miss rates come only from the OTHER jobs
                  (leave one out, as a new job would see them). Line weight = our quantity x pooled rate, capped at
                  CAP then shares again; miss rate = share of the firm's counted lines in that element and unit our
                  drafts got wrong. Risk = weight x miss rate. Checked on the evals: of the money we got wrong, how
                  much sits in groups the top 10 risk lines touch, against the top 10 by weight and a random 10.

Rates are firm money: they stay on the laptop (<job>.rates.json beside the weights, outside git). Output is shares.

    python -m evals.money_weights --golden IDEAL --weights DIR --runs RUN [RUN ...] [--eval-runs RUN ...]
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

from evals import judge_flow as F
from evals import kinds as K
from evals import money_right as M
from evals import qty_groups as Q
from evals import run as R

UNITS = {"m", "m2", "m3", "nr", "t", "kg"}
CAP = 0.10
TOP = 10


def element(code: str | None) -> str:
    return ".".join(str(code or "?").split(".")[:2])


def key(ln: dict, level: str = "code") -> str | None:
    if ln.get("unit") not in UNITS or not ln.get("quantity"):
        return None
    return f"{ln.get('code') if level == 'code' else element(ln.get('code'))}|{ln['unit']}"


def rate_table(tables: list[dict], level: str = "code") -> dict[str, float]:
    """{key: money per unit} pooled over jobs. tables: {"code|unit": [money, quantity]} each."""
    acc = defaultdict(lambda: [0.0, 0.0])
    for t in tables:
        for k, (m, q) in t.items():
            c, u = k.rsplit("|", 1)
            kk = f"{c if level == 'code' else element(c)}|{u}"
            acc[kk][0] += m
            acc[kk][1] += q
    return {k: m / q for k, (m, q) in acc.items() if q}


def _shares(money: dict[str, float]) -> dict[str, float]:
    t = sum(money.values())
    return {k: v / t for k, v in money.items()} if t else {}


def active_share(firm: list[dict], ours: list[dict], his_rates: dict, level: str = "code") -> dict:
    rates = rate_table([his_rates], level)
    his, mine, unpriced = defaultdict(float), defaultdict(float), 0
    for f in firm:
        k = key(f, level)
        if k in rates:
            his[k] += f["quantity"] * rates[k]
    for o in ours:
        k = key(o, level)
        if k is None:
            continue
        if k in rates:
            mine[k] += o["quantity"] * rates[k]
        else:
            unpriced += 1
    hs, os_ = _shares(his), _shares(mine)
    keys = set(hs) | set(os_)
    act = {k: os_.get(k, 0.0) - hs.get(k, 0.0) for k in keys}
    measured = sum(1 for o in ours if key(o, level))
    return {"active_share": round(sum(abs(v) for v in act.values()) / 2, 4) if hs else None,
            "level": round(sum(mine.values()) / sum(his.values()), 4) if his else None,
            "our_lines_unpriced": round(unpriced / measured, 4) if measured else None,
            "top_active": [{"key": k, "active": round(v, 4), "his": round(hs.get(k, 0.0), 4), "ours": round(os_.get(k, 0.0), 4)} for k, v in sorted(act.items(), key=lambda x: -abs(x[1]))[:TOP]]}


def miss_rates(evals: list[tuple[list[dict], set[str], set[str]]]) -> dict[str, float]:
    """{element|unit or unit or "*": share of counted firm lines not right}. evals: (firm, base, right) per draft."""
    n, bad = defaultdict(int), defaultdict(int)
    for firm, base, right in evals:
        for f in firm:
            if f["ref"] not in base:
                continue
            for k in (f"{element(f.get('code'))}|{f.get('unit')}", f"*|{f.get('unit')}", "*"):
                n[k] += 1
                bad[k] += f["ref"] not in right
    return {k: bad[k] / n[k] for k in n}


def _miss(mr: dict, o: dict) -> float:
    for k in (f"{element(o.get('code'))}|{o.get('unit')}", f"*|{o.get('unit')}", "*"):
        if k in mr:
            return mr[k]
    return 0.0


def line_weights(ours: list[dict], rates_code: dict, rates_el: dict, cap: float = CAP) -> dict[str, float]:
    raw = {}
    for o in ours:
        k1, k2 = key(o), key(o, "element")
        r = rates_code.get(k1) if k1 else None
        r = r if r is not None else (rates_el.get(k2) if k2 else None)
        if r:
            raw[o["ref"]] = o["quantity"] * r
    w = _shares(raw)
    return _shares({r: min(v, cap) for r, v in w.items()})


def risk_list(ours: list[dict], weights: dict, mr: dict) -> list[dict]:
    by = {o["ref"]: o for o in ours}
    rows = [{"ref": r, "code": by[r].get("code"), "unit": by[r].get("unit"), "weight": w,
             "miss_rate": _miss(mr, by[r]), "risk": w * _miss(mr, by[r])} for r, w in weights.items()]
    return sorted(rows, key=lambda x: -x["risk"])


def caught(refs: list[str], groups: list[dict], missed: dict[str, float]) -> float | None:
    """Share of the firm's missed money in groups that hold one of these lines of ours."""
    tot = sum(missed.values())
    if not tot:
        return None
    s = set(refs)
    hit = {f for g in groups if s & set(g.get("ours", [])) for f in g.get("firm", [])}
    return sum(v for f, v in missed.items() if f in hit) / tot


def check(ours: list[dict], groups: list[dict], firm: list[dict], kinds: dict, weights_his: dict, risk: list[dict],
          seed: int = 20261211, draws: int = 200) -> dict:
    base = M.base_refs(firm, kinds)
    cause = M.causes(firm, ours, groups, base)
    missed = {r: weights_his[r] for r in base if r in weights_his and cause[r] != "right"}
    by_risk = [x["ref"] for x in risk[:TOP]]
    by_weight = [x["ref"] for x in sorted(risk, key=lambda x: -x["weight"])[:TOP]]
    pool = [x["ref"] for x in risk]
    rnd = random.Random(seed)
    rand = [caught(rnd.sample(pool, min(TOP, len(pool))), groups, missed) for _ in range(draws)] if pool else []
    rand = [x for x in rand if x is not None]
    r4 = lambda x: None if x is None else round(x, 4)
    return {"caught_by_risk": r4(caught(by_risk, groups, missed)), "caught_by_weight": r4(caught(by_weight, groups, missed)),
            "caught_by_random": r4(sum(rand) / len(rand)) if rand else None,
            "top10_weight_share": r4(sum(x["weight"] for x in risk[:TOP]))}


def _load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def run_all(golden: Path, wdir: Path, runs: list[Path], eval_runs: list[Path]) -> dict:
    tables = {p.name.split(".")[0]: _load(p).get("rates", {}) for p in wdir.glob("F-*.rates.json")}
    evals = defaultdict(list)                       # job -> (firm, base, right) per eval draft, for miss rates
    for run in eval_runs:
        for jd in sorted(p for p in run.iterdir() if (p / "plain" / F.OUT_FILE).exists()):
            firm, ours = Q.job_lines(golden, jd)
            kinds = _load(golden / jd.name / K.FILE)
            groups = _load(jd / "plain" / F.OUT_FILE).get("qty_groups") or []
            evals[jd.name].append((firm, M.base_refs(firm, kinds), {r for g in groups for r in g.get("right", [])}))
    out = {}
    for run in runs:
        for jd in sorted(p for p in run.iterdir() if (p / "plain" / F.OUT_FILE).exists() and R.JOB_RE.match(p.name)):
            job = jd.name
            firm, ours = Q.job_lines(golden, jd)
            kinds = _load(golden / job / K.FILE)
            groups = _load(jd / "plain" / F.OUT_FILE).get("qty_groups") or []
            others = [t for j, t in tables.items() if j != job]
            mr = miss_rates([e for j, es in evals.items() if j != job for e in es])
            risk = risk_list(ours, line_weights(ours, rate_table(others), rate_table(others, "element")), mr)
            res = {"risk_top": [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in x.items() if k != "ref"}
                                for x in risk[:TOP]]}
            if job in tables:
                res |= {"code": active_share(firm, ours, tables[job]), "element": active_share(firm, ours, tables[job], "element"),
                        "check": check(ours, groups, firm, kinds, M.load_weights(wdir, job), risk)}
            out.setdefault(run.name, {})[job] = res
    return out


def to_markdown(res: dict) -> str:
    pct = lambda x: "-" if x is None else f"{x:.0%}"
    rows = ["| Run | Job | Active share (code) | Active share (element) | Level (ours / his) | Missed money caught: "
            "top 10 by risk | by weight | random 10 |", "|---|---|---|---|---|---|---|---|"]
    for run, jobs in res.items():
        for job, s in jobs.items():
            if "code" not in s:
                continue
            c = s["check"]
            rows.append(f"| {run} | {job} | {pct(s['code']['active_share'])} | {pct(s['element']['active_share'])} | "
                        f"{s['code']['level'] if s['code']['level'] is not None else '-'} | {pct(c['caught_by_risk'])} | "
                        f"{pct(c['caught_by_weight'])} | {pct(c['caught_by_random'])} |")
    rows += ["", "Check first (top 5 by risk: code, unit, weight, miss rate):", ""]
    for run, jobs in res.items():
        for job, s in jobs.items():
            rows.append(f"- {run} {job}: " + "; ".join(f"{x['code']} {x['unit']} w{x['weight']:.0%} m{x['miss_rate']:.0%}"
                                                       for x in s["risk_top"][:5]))
    return "\n".join(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.money_weights", description=__doc__.split("\n")[0])
    ap.add_argument("--golden", required=True, type=Path)
    ap.add_argument("--weights", required=True, type=Path, help="laptop folder: <job>.json shares, <job>.rates.json")
    ap.add_argument("--runs", required=True, nargs="+", type=Path)
    ap.add_argument("--eval-runs", nargs="+", type=Path, help="right drafts for miss rates (default: --runs)")
    ap.add_argument("--json", type=Path, help="also write the shares here (laptop, outside git)")
    a = ap.parse_args(argv)
    res = run_all(a.golden, a.weights, a.runs, a.eval_runs or a.runs)
    if a.json:
        a.json.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    print(to_markdown(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
