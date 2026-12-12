"""Quantities by group (P131): compare totals, not line pairs.

The judge links each firm line to one of our lines, so a split on either side breaks the quantity check: the firm
writes floor tiles per room and we write one line, or the firm writes "internal doors" once and we write one line per
door type. Measured on 6 work jobs (11 Dec 2026): of 688 "same" pairs, 244 had different units and 157 differed more
than twice, mostly from splits, not from measuring.

Here a model groups the lines of one NRM 1 group on both sides into items of work (prompts/qty_groups.v1.md); plain
code adds each side up per unit and compares the totals with score.TOLERANCE. Firm codes come from the judge's cached
tags (nrm-tags.json beside the ideal set); ours from the section column. Groups are kept per job in the run folder
(qty-groups.json, laptop only) and reused while the lines they rest on are unchanged.

    python -m evals.qty_groups --golden IDEAL --runs RUN [RUN ...] [--model sonnet]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from evals import count_once as CO
from evals import judge as J
from evals import judge_nrm as N
from evals import run as R
from evals.score import TOLERANCE

PROMPT = Path(__file__).with_name("prompts") / "qty_groups.v1.md"
FILE = "qty-groups.json"
BANDS = ("within tolerance", "within 25%", "too high", "too low")


def _line(ln: dict) -> str:
    unit = ln.get("unit") or ln.get("unit_raw") or ""
    return f"{ln['ref']} | {ln.get('code') or '?'} | {unit} | {' '.join(str(ln.get('description') or '').split())[:200]}"


def render(firm: list[dict], ours: list[dict]) -> str:
    return (PROMPT.read_text(encoding="utf-8") + f"\n\nFIRM ({len(firm)} lines):\n" + "\n".join(_line(f) for f in firm)
            + f"\n\nOURS ({len(ours)} lines):\n" + "\n".join(_line(o) for o in ours) + "\n")


def parse(text: str, firm_refs: set[str], our_refs: set[str]) -> list[dict]:
    """Groups from the answer: unknown refs dropped, a ref already used dropped, groups left one-sided dropped."""
    used_f, used_o, out = set(), set(), []
    for g in J._json_in(text).get("groups") or []:
        if not isinstance(g, dict):
            continue
        f = [r for r in map(str, g.get("firm") or []) if r in firm_refs and r not in used_f]
        o = [r for r in map(str, g.get("ours") or []) if r in our_refs and r not in used_o]
        if f and o:
            used_f |= set(f)
            used_o |= set(o)
            out.append({"firm": f, "ours": o})
    return out


def _sig(firm: list[dict], ours: list[dict]) -> str:
    keys = sorted("F" + N._key(x) for x in firm) + sorted("O" + N._key(x) for x in ours)
    return hashlib.sha256(("\n".join(keys) + PROMPT.read_text(encoding="utf-8")).encode("utf-8")).hexdigest()[:16]


def by_group(lines: list[dict]) -> dict[str, list[dict]]:
    out = defaultdict(list)
    for ln in lines:
        out[N.group(ln.get("code")) or "?"].append(ln)
    return out


def make_groups(firm: list[dict], ours: list[dict], call, saved: dict | None = None, workers: int = 4) -> tuple[dict, float]:
    """{NRM 1 group: {"sig", "groups"}} for every NRM 1 group both sides have. One call per NRM 1 group, reused from
    `saved` while its lines are unchanged. Returns (result, cost)."""
    saved = saved or {}
    fg, og = by_group(firm), by_group(ours)
    todo, out = [], {}
    for g in sorted(set(fg) & set(og) - {"?"}):
        s = _sig(fg[g], og[g])
        if saved.get(g, {}).get("sig") == s:
            out[g] = saved[g]
        else:
            todo.append((g, s))

    def ask(item):
        g, s = item
        for _ in range(2):
            reply = N._ask(call, render(fg[g], og[g]))
            if reply is None:
                continue
            text, c = reply
            try:
                return g, s, parse(text, {x["ref"] for x in fg[g]}, {x["ref"] for x in og[g]}), c
            except (J.JudgeError, json.JSONDecodeError, AttributeError):
                continue
        return g, s, None, 0.0
    cost = 0.0
    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        for g, s, groups, c in ex.map(ask, todo):
            cost += c
            if groups is not None:
                out[g] = {"sig": s, "groups": groups}
    return out, round(cost, 4)


def compare(firm: list[dict], ours: list[dict], made: dict) -> dict:
    """Totals per group and unit, banded. Plain code, no model."""
    fr, orr = {x["ref"]: x for x in firm}, {x["ref"]: x for x in ours}
    count = {b: 0 for b in BANDS} | {"not comparable": 0}
    rows, firm_in = [], 0
    for g, entry in sorted(made.items()):
        for grp in entry["groups"]:
            fs, os_ = defaultdict(float), defaultdict(float)
            for r in grp["firm"]:
                x = fr.get(r)
                if x and x.get("unit") and x.get("quantity") is not None:
                    fs[x["unit"]] += x["quantity"]
            for r in grp["ours"]:
                x = orr.get(r)
                if x and x.get("unit") and x.get("quantity") is not None:
                    os_[x["unit"]] += x["quantity"]
            units = [u for u in fs if u in os_ and u != "item" and fs[u]]
            if not units:
                count["not comparable"] += 1
                continue
            firm_in += len(grp["firm"])
            for u in units:
                ratio = os_[u] / fs[u]
                err = abs(ratio - 1)
                band = ("within tolerance" if err <= TOLERANCE.get(u, 0.0) + 1e-9 else "within 25%" if err <= 0.25
                        else "too high" if ratio > 1 else "too low")
                count[band] += 1
                rows.append({"nrm_group": g, "unit": u, "firm": round(fs[u], 3), "ours": round(os_[u], 3),
                             "ratio": round(ratio, 3), "band": band, "firm_lines": len(grp["firm"]),
                             "our_lines": len(grp["ours"])})
    compared = sum(count[b] for b in BANDS)
    return {"counts": count, "compared": compared, "firm_lines_compared": firm_in, "firm_lines": len(firm),
            "within_tolerance": round(count["within tolerance"] / compared, 4) if compared else None,
            "within_25": round((count["within tolerance"] + count["within 25%"]) / compared, 4) if compared else None,
            "rows": rows}


def job_lines(golden: Path, jd: Path, once: bool = False) -> tuple[list[dict], list[dict]]:
    """Firm lines with their cached NRM 1 codes, ours with the section-column codes."""
    firm = J.firm_lines(golden, jd.name)
    tags_p = golden / jd.name / "nrm-tags.json"
    tags = json.loads(tags_p.read_text(encoding="utf-8")) if tags_p.exists() else {}
    for ln in firm:
        ln["code"] = tags.get(N._key(ln))
    if once:                                      # faces, storey, layer from the ideal set's area tags (ADR 0052)
        CO.tag_firm(firm, golden, jd.name)
    p = jd / "plain" / "takeoff.csv"
    ours, codes = R.plain_lines(p), N.our_codes(p)
    for ln in ours:
        ln["code"] = codes.get(" ".join(str(ln.get("description") or "").split()))
    attach_alt(ours, jd / "plain")
    return firm, ours


def attach_alt(ours: list[dict], plain: Path) -> int:
    """When the draft and house that made the take-off sit beside it (draft.json, house.json), each of our lines gets
    its sourced second unit (`also`, evals.alt_units). Lines join on their words. Returns how many got one."""
    dp, hp = plain / "draft.json", plain / "house.json"
    if not (dp.exists() and hp.exists()):
        return 0
    from evals import alt_units
    hq = json.loads(hp.read_text(encoding="utf-8")).get("quantities") or []
    by = {" ".join(str(x.get("description") or "").split()): x
          for x in json.loads(dp.read_text(encoding="utf-8")).get("lines") or []}
    n = 0
    for ln in ours:
        d = by.get(" ".join(str(ln.get("description") or "").split()))
        a = alt_units.alt(d, hq) if d else {}
        if a:
            ln["also"] = a
            n += 1
    return n


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.qty_groups", description=__doc__.split("\n")[0])
    ap.add_argument("--golden", required=True, type=Path)
    ap.add_argument("--runs", required=True, nargs="+", type=Path)
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--budget", type=float, default=2.0)
    ap.add_argument("--timeout", type=float, default=300)
    a = ap.parse_args(argv)
    for r in a.runs:
        R.check_out(r, a.golden)
    call = J.claude_call(a.model, a.budget, a.timeout)
    print("| Run | Job | Compared | Within tol | Within 25% | Too high | Too low | Not comparable | Firm lines in |")
    print("|---|---|---|---|---|---|---|---|---|")
    for run in a.runs:
        for jd in sorted(p for p in run.iterdir() if p.is_dir() and R.JOB_RE.match(p.name)):
            if not (jd / "plain" / "takeoff.csv").exists():
                continue
            firm, ours = job_lines(a.golden, jd)
            keep = jd / "plain" / FILE
            saved = json.loads(keep.read_text(encoding="utf-8")).get("made") if keep.exists() else None
            made, cost = make_groups(firm, ours, call, saved)
            res = compare(firm, ours, made)
            keep.write_text(json.dumps({"made": made, "result": res, "cost_usd": cost}, indent=1) + "\n",
                            encoding="utf-8")
            c = res["counts"]
            print(f"| {run.name} | {jd.name} | {res['compared']} | {c['within tolerance']} | {c['within 25%']} | "
                  f"{c['too high']} | {c['too low']} | {c['not comparable']} | "
                  f"{res['firm_lines_compared']}/{res['firm_lines']} |", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
