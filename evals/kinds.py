"""Score each kind of firm line by its own test (ADR 0048).

Kinds: 1 measured (a quantity in m, m2, m3, t, nr), 2 package (work priced as one), 3 allowance (provisional sums,
"allow for"), 4 running the job (scaffolding, fees, management). Rules decide where they can; a model decides the
"item", "sum" and blank-unit lines (prompts/line_kind.v1.md), cached beside the ideal set (kind-tags.json, laptop).
The judge's verdicts (judge-nrm.json in the run folder) are read as they are; nothing is judged again here.

Headline: coverage on kinds 1 and 2. Beside it: coverage of each, quantities on kind 1 same pairs, the allowance
count and the running-the-job lines left out.

    python -m evals.kinds --golden IDEAL --runs RUN [RUN ...] [--model sonnet]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from evals import judge as J
from evals import judge_nrm as N
from evals import run as R

PROMPT = Path(__file__).with_name("prompts") / "line_kind.v1.md"
FILE = "kind-tags.json"
MEASURED = {"m", "m2", "m3", "t", "nr"}
KINDS = ("measured", "package", "allowance", "running")
ALLOW = re.compile(r"\b(provisional|prov\.? ?sum|p\.?c\.? sum|prime cost|contingenc\w*|allowance|budget for|tbc)\b", re.I)
CHUNK = 60


def rule_kind(ln: dict) -> str | None:
    """The kind when plain rules can tell; None when a model must decide."""
    unit = (ln.get("unit") or ln.get("unit_raw") or "").strip().lower()
    words = " ".join(str(ln.get("description") or "").split())
    if unit in ("week", "weeks", "wk", "wks"):
        return "running"
    if unit in ("ps", "prov sum", "pc sum") or ALLOW.search(words):
        return "allowance"
    if unit in MEASURED and ln.get("quantity") not in (None, 0):
        return "measured"
    return None


def tag(lines: list[dict], call, cache: dict | None = None) -> tuple[dict, float]:
    """{line key: kind} for every line: rules first, then the model for the rest (cached). Returns (cache, cost)."""
    cache = dict(cache or {})
    todo = []
    for ln in lines:
        k = N._key(ln)
        r = rule_kind(ln)
        if r:
            cache[k] = r
        elif k not in cache:
            todo.append(ln)
    head, cost = PROMPT.read_text(encoding="utf-8"), 0.0
    for s in range(0, len(todo), CHUNK):
        part = todo[s:s + CHUNK]
        body = "\n".join(f"L{i + 1} | {ln.get('unit') or ln.get('unit_raw') or ''} | "
                         f"{' '.join(str(ln.get('description') or '').split())[:200]}" for i, ln in enumerate(part))
        got = {}
        for _ in range(2):
            reply = N._ask(call, f"{head}\n\nLINES ({len(part)}):\n{body}\n")
            if reply is None:
                continue
            text, c = reply
            cost += c
            try:
                got = {r.get("line"): r.get("kind") for r in J._json_in(text).get("kinds") or [] if isinstance(r, dict)}
                break
            except (J.JudgeError, json.JSONDecodeError, AttributeError):
                got = {}
        for i, ln in enumerate(part):
            k = got.get(f"L{i + 1}")
            cache[N._key(ln)] = k if k in KINDS[1:] else "package"     # unanswered: the cautious default, scored
    return cache, round(cost, 4)


def score(firm: list[dict], kinds: dict, verdicts: dict, ours: list[dict] | None = None) -> dict:
    """Per kind: lines and covered (same + covers). Quantities on measured same pairs. verdicts: {firm ref: {kind, ours}}."""
    oref = {o["ref"]: o for o in (ours or [])}
    out = {k: {"n": 0, "covered": 0} for k in KINDS}
    qc = qok = 0
    for ln in firm:
        k = kinds.get(N._key(ln), "package")
        v = verdicts.get(ln["ref"]) or {}
        out[k]["n"] += 1
        out[k]["covered"] += v.get("kind") in ("same", "covers")
        if k == "measured" and v.get("kind") == "same" and v.get("ours") in oref:
            ok = N.qty_ok(ln, oref[v["ours"]])
            if ok is not None:
                qc += 1
                qok += ok
    n12 = out["measured"]["n"] + out["package"]["n"]
    c12 = out["measured"]["covered"] + out["package"]["covered"]
    share = lambda c, n: round(c / n, 4) if n else None
    return {"kinds": out, "headline": share(c12, n12), "measured": share(out["measured"]["covered"], out["measured"]["n"]),
            "package": share(out["package"]["covered"], out["package"]["n"]), "qty_comparable": qc, "qty_ok": qok,
            "old_coverage": share(sum(o["covered"] for o in out.values()), len(firm))}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.kinds", description=__doc__.split("\n")[0])
    ap.add_argument("--golden", required=True, type=Path)
    ap.add_argument("--runs", required=True, nargs="+", type=Path)
    ap.add_argument("--model", default="sonnet")
    a = ap.parse_args(argv)
    call = J.claude_call(a.model, 2.0, 300)
    print("| Run | Job | Headline (1+2) | Measured | Package | Allowance n | Running n (left out) | Old coverage | Qty ok |")
    print("|---|---|---|---|---|---|---|---|---|")
    pct = lambda x: "-" if x is None else f"{x:.0%}"
    for run in a.runs:
        R.check_out(run, a.golden)
        for jd in sorted(p for p in run.iterdir() if p.is_dir() and R.JOB_RE.match(p.name)):
            jp = jd / "plain" / "judge-nrm.json"
            if not jp.exists():
                continue
            firm = J.firm_lines(a.golden, jd.name)
            cp = a.golden / jd.name / FILE
            cache, _ = tag(firm, call, json.loads(cp.read_text(encoding="utf-8")) if cp.exists() else None)
            cp.write_text(json.dumps(cache, indent=0) + "\n", encoding="utf-8")
            ours = R.plain_lines(jd / "plain" / "takeoff.csv")
            s = score(firm, cache, json.loads(jp.read_text(encoding="utf-8"))["verdicts"], ours)
            k = s["kinds"]
            print(f"| {run.name} | {jd.name} | {pct(s['headline'])} | {pct(s['measured'])} ({k['measured']['n']}) | "
                  f"{pct(s['package'])} ({k['package']['n']}) | {k['allowance']['n']} | {k['running']['n']} | "
                  f"{pct(s['old_coverage'])} | {s['qty_ok']}/{s['qty_comparable']} |", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
