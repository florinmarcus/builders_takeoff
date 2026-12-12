"""Money weights (Florin, 11 Dec): active share for the evals, and a risk-weighted check-first list for live jobs.
Plain code, no model. Index terms: a line's weight is its share of the job's money (quantity x rate / total),
like a market-cap weight; active share is how far our money mix sits from the firm's.

Rates, round 2 (E20). Round 1 (E19) gave every line one rate per NRM code and unit, so wall ties and hinges took
the rate of a whole wall or door set. Now each of our lines takes the median rate of the firm's most similar
priced lines: same NRM group (2.5) and unit, ranked by shared words over the shorter text (at least MIN_SIM), top K; with none close
enough, the median of the group and unit; with no such group, close lines (MIN_ANY) in that unit anywhere. Our provisional sums and allowances get no weight (flagged, never
dropped: a lump sum per nr is not a rate). Line weights are capped at CAP, then shared again.

    active share  eval only. Our lines priced from the firm's lines on the same job; his side is his own money.
                  Per NRM group and unit, each side's share of its priced total; active share = 1/2 x sum
                  |ours - his|. 0% = same money mix, 100% = nothing alike. "level" = our priced total / his.
    risk list     needs no reference, so it works on a new job. Rates and miss rates come only from the OTHER jobs
                  (leave one out). Risk = line weight x miss rate (share of the firm's counted lines in that group
                  and unit our drafts got wrong). Checked: of the money we got wrong, how much sits in item groups
                  the top 10 risk lines touch, against the top 10 by weight and a random 10.

Rates are firm money: they stay on the laptop (<job>.linerates.json beside the weights, outside git). Output is
shares.

    python -m evals.money_weights --golden IDEAL --weights DIR --runs RUN [RUN ...] [--eval-runs RUN ...]
"""
from __future__ import annotations

import argparse
import json
import random
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path

from evals import judge as J
from evals import judge_flow as F
from evals import judge_nrm as N
from evals import kinds as K
from evals import money_right as M
from evals import qty_groups as Q
from evals import run as R

UNITS = {"m", "m2", "m3", "nr", "t", "kg"}
CAP = 0.05
TOP = 10
K_SIM = 3
MIN_SIM = 0.5
MIN_ANY = 0.67
STOP = {"and", "the", "with", "for", "to", "of", "in", "on", "mm", "inc", "including", "incl", "all", "per", "not",
        "new", "existing", "as", "or", "be", "at", "from", "by", "x", "nr", "m2", "m3", "m"}


def group(code: str | None) -> str:
    return ".".join(str(code or "?").split(".")[:2])


def words(text: str | None) -> frozenset[str]:
    return frozenset(w for w in re.findall(r"[a-z]+", str(text or "").lower()) if len(w) > 2 and w not in STOP)


def library(firm: list[dict], line_rates: dict[str, float]) -> list[dict]:
    """The firm's priced measured lines: group, unit, words, rate. firm lines carry "code" (cached NRM tags)."""
    return [{"group": group(f.get("code")), "unit": f["unit"], "words": words(f.get("description")),
             "rate": line_rates[f["ref"]]} for f in firm
            if f["ref"] in line_rates and f.get("unit") in UNITS and line_rates[f["ref"]] > 0]


def overlap(a: frozenset, b: frozenset) -> float:
    """Shared words over the shorter text's words: our lines are long, the firm's short."""
    return len(a & b) / min(len(a), len(b)) if a and b else 0.0


def similar_rate(o: dict, lib: list[dict]) -> tuple[float | None, str]:
    """(rate, how): "similar" = median of the K lines with most shared words, same group and unit (at least
    MIN_SIM); "group" = median of the group and unit; "unit" = similar lines in that unit in any group (at least
    MIN_ANY); else (None, "none")."""
    w, u, g = words(o.get("description")), o.get("unit"), group(o.get("code"))
    same = [x for x in lib if x["unit"] == u and x["group"] == g]
    best = lambda pool, floor: [r for s_, r in sorted(((overlap(w, x["words"]), x["rate"]) for x in pool),
                                                       reverse=True)[:K_SIM] if s_ >= floor]
    close = best(same, MIN_SIM)
    if close:
        return statistics.median(close), "similar"
    if same:
        return statistics.median(x["rate"] for x in same), "group"
    close = best([x for x in lib if x["unit"] == u], MIN_ANY)
    if close:
        return statistics.median(close), "unit"
    return None, "none"


def priceable(o: dict) -> bool:
    return o.get("unit") in UNITS and bool(o.get("quantity")) and not F.named_only(o)


def our_money(ours: list[dict], lib: list[dict]) -> tuple[dict[str, float], dict[str, int]]:
    """{our ref: quantity x similar rate}, and how many lines got each kind of rate (or were provisional)."""
    money, how = {}, defaultdict(int)
    for o in ours:
        if o.get("unit") in UNITS and o.get("quantity") and F.named_only(o):
            how["provisional"] += 1
            continue
        if not priceable(o):
            continue
        r, h = similar_rate(o, lib)
        how[h] += 1
        if r:
            money[o["ref"]] = o["quantity"] * r
    return money, dict(how)


def _shares(money: dict) -> dict:
    t = sum(money.values())
    return {k: v / t for k, v in money.items()} if t else {}


def active_share(firm: list[dict], ours: list[dict], line_rates: dict[str, float]) -> dict:
    """Eval only: our lines priced from his lines on the same job, his side his own money; per group and unit."""
    his, mine = defaultdict(float), defaultdict(float)
    for f in firm:
        if f["ref"] in line_rates and f.get("unit") in UNITS and f.get("quantity"):
            his[f"{group(f.get('code'))}|{f['unit']}"] += f["quantity"] * line_rates[f["ref"]]
    om, how = our_money(ours, library(firm, line_rates))
    by = {o["ref"]: o for o in ours}
    for r, v in om.items():
        mine[f"{group(by[r].get('code'))}|{by[r]['unit']}"] += v
    hs, os_ = _shares(his), _shares(mine)
    act = {k: os_.get(k, 0.0) - hs.get(k, 0.0) for k in set(hs) | set(os_)}
    return {"active_share": round(sum(abs(v) for v in act.values()) / 2, 4) if hs else None,
            "level": round(sum(mine.values()) / sum(his.values()), 4) if his else None, "rates": how,
            "top_active": [{"key": k, "active": round(v, 4), "his": round(hs.get(k, 0.0), 4), "ours": round(os_.get(k, 0.0), 4)}
                           for k, v in sorted(act.items(), key=lambda x: (-round(abs(x[1]), 9), x[0]))[:TOP]]}


def miss_rates(evals: list[tuple[list[dict], set[str], set[str]]]) -> dict[str, float]:
    """{group|unit or *|unit or "*": share of counted firm lines not right}. evals: (firm, base, right) per draft."""
    n, bad = defaultdict(int), defaultdict(int)
    for firm, base, right in evals:
        for f in firm:
            if f["ref"] not in base:
                continue
            for k in (f"{group(f.get('code'))}|{f.get('unit')}", f"*|{f.get('unit')}", "*"):
                n[k] += 1
                bad[k] += f["ref"] not in right
    return {k: bad[k] / n[k] for k in n}


def _miss(mr: dict, o: dict) -> float:
    for k in (f"{group(o.get('code'))}|{o.get('unit')}", f"*|{o.get('unit')}", "*"):
        if k in mr:
            return mr[k]
    return 0.0


def line_weights(ours: list[dict], lib: list[dict], cap: float = CAP) -> dict[str, float]:
    w = _shares(our_money(ours, lib)[0])
    return _shares({r: min(v, cap) for r, v in w.items()})


def risk_list(ours: list[dict], weights: dict, mr: dict) -> list[dict]:
    by = {o["ref"]: o for o in ours}
    rows = [{"ref": r, "code": by[r].get("code"), "unit": by[r].get("unit"), "weight": w,
             "miss_rate": _miss(mr, by[r]), "risk": w * _miss(mr, by[r])} for r, w in weights.items()]
    return sorted(rows, key=lambda x: -x["risk"])


def caught(refs: list[str], groups: list[dict], missed: dict[str, float]) -> float | None:
    """Share of the firm's missed money in item groups that hold one of these lines of ours."""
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


def coded_firm(golden: Path, job: str) -> list[dict]:
    firm = J.firm_lines(golden, job)
    tags = _load(golden / job / "nrm-tags.json")
    for f in firm:
        f["code"] = tags.get(N._key(f))
    return firm


def line_rates(wdir: Path, job: str) -> dict[str, float]:
    return _load(wdir / f"{job}.linerates.json").get("rates", {})


def run_all(golden: Path, wdir: Path, runs: list[Path], eval_runs: list[Path]) -> dict:
    priced = sorted(p.name.split(".")[0] for p in wdir.glob("F-*.linerates.json"))
    libs = {j: library(coded_firm(golden, j), line_rates(wdir, j)) for j in priced}
    evals = defaultdict(list)                       # job -> (firm, base, right) per eval draft, for miss rates
    for run in eval_runs:
        for jd in sorted(p for p in run.iterdir() if (p / "plain" / F.OUT_FILE).exists()):
            firm, _ = Q.job_lines(golden, jd)
            groups = _load(jd / "plain" / F.OUT_FILE).get("qty_groups") or []
            evals[jd.name].append((firm, M.base_refs(firm, _load(golden / jd.name / K.FILE)),
                                   {r for g in groups for r in g.get("right", [])}))
    out = {}
    for run in runs:
        for jd in sorted(p for p in run.iterdir() if (p / "plain" / F.OUT_FILE).exists() and R.JOB_RE.match(p.name)):
            job = jd.name
            firm, ours = Q.job_lines(golden, jd)
            kinds = _load(golden / job / K.FILE)
            groups = _load(jd / "plain" / F.OUT_FILE).get("qty_groups") or []
            lib = [x for j, lb in libs.items() if j != job for x in lb]
            mr = miss_rates([e for j, es in evals.items() if j != job for e in es])
            risk = risk_list(ours, line_weights(ours, lib), mr)
            res = {"risk_top": [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in x.items()}
                                for x in risk[:TOP]]}
            if job in libs:
                res |= {"active": active_share(firm, ours, line_rates(wdir, job)),
                        "check": check(ours, groups, firm, kinds, M.load_weights(wdir, job), risk)}
            out.setdefault(run.name, {})[job] = res
    return out


def to_markdown(res: dict) -> str:
    pct = lambda x: "-" if x is None else f"{x:.0%}"
    rows = ["| Run | Job | Active share | Level (ours / his) | Missed money caught: top 10 by risk | by weight | "
            "random 10 |", "|---|---|---|---|---|---|---|"]
    for run, jobs in res.items():
        for job, s in jobs.items():
            if "active" not in s:
                continue
            a, c = s["active"], s["check"]
            rows.append(f"| {run} | {job} | {pct(a['active_share'])} | {a['level'] if a['level'] is not None else '-'} | "
                        f"{pct(c['caught_by_risk'])} | {pct(c['caught_by_weight'])} | {pct(c['caught_by_random'])} |")
    rows += ["", "Check first (top 5 by risk: code, unit, weight, miss rate):", ""]
    for run, jobs in res.items():
        for job, s in jobs.items():
            rows.append(f"- {run} {job}: " + "; ".join(f"{x['code']} {x['unit']} w{x['weight']:.0%} m{x['miss_rate']:.0%}"
                                                       for x in s["risk_top"][:5]))
    return "\n".join(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.money_weights", description=__doc__.split("\n")[0])
    ap.add_argument("--golden", required=True, type=Path)
    ap.add_argument("--weights", required=True, type=Path, help="laptop folder: <job>.json, <job>.linerates.json")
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
