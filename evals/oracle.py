"""Answer the house's questions, then hand the answers to the draft (ADR 0038: the question loop, measured).

The house step leaves questions for the estimator (house.json "questions"). Two answerers play the estimator:

- expert: Claude as the firm's estimator, looking at the sheet images and using UK practice and NRM 1. Realistic.
  Its answers are tagged "assumed by simulator" (ADR 0038 point 2).
- firm: answers looked up in the firm's own take-off (the ideal set). Not realistic: it is the ceiling, the most
  that answering the questions could add (ADR 0038, the oracle arm).

The answers go back into a copy of the built job folder as house quantities (id ANS-<arm>-<q>-<k>, basis names
the answer) and assumptions; answered questions leave the list. Then the draft runs on that copy as usual and the
judge scores it against the baseline draft (evals.compare).

    python -m evals.oracle SRC DEST --arm expert|firm --job F-0xx [--golden IDEAL] [--pages DIR]
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from extract.draft import compute, write_csv
from extract.llm import first_json

PROMPTS = Path(__file__).parent / "prompts"
PROMPT = {"expert": PROMPTS / "oracle_expert.v2.md", "firm": PROMPTS / "oracle_firm.v2.md"}
TAG = {"expert": "assumed by simulator", "firm": "firm take-off (oracle)", "human": "the estimator's answer"}
BATCH = 10            # questions per call
MAX_SHEETS = 8        # sheet images offered per call


def sheets_of(q: dict) -> list[str]:
    """Sheet refs a question cites: 'P003:s1/r1' -> 'P003'."""
    return sorted({m.group(0) for r in q.get("refs") or [] for m in [re.match(r"P\d+", str(r))] if m})


def merge(house: dict, answers: list[dict], arm: str) -> dict:
    """A copy of the house with the answers in: quantities and assumptions added, answered questions removed.
    answers: [{"q": 1-based index into house["questions"], "answer", "source", "quantities": [...]}]."""
    h = json.loads(json.dumps(house))
    qs = h.get("questions") or []
    answered, replaced = set(), set()
    own = {q.get("id"): q for q in h.get("quantities") or [] if not str(q.get("id", "")).startswith("ANS-")}
    for a in answers:
        try:
            i = int(a.get("q")) - 1
        except (TypeError, ValueError):
            continue
        if not 0 <= i < len(qs) or (a.get("source") or "none") == "none":
            continue
        answered.add(i)
        for k, x in enumerate(a.get("quantities") or []):
            try:
                v = float(x.get("value"))
            except (TypeError, ValueError):
                continue
            rid = x.get("replaces")
            if rid in own and rid not in replaced:          # the answer corrects the house's own figure: swap it
                q = own[rid]
                replaced.add(rid)
                q.update(was=q.get("value"), value=v, expr=repr(v),
                         basis=f"answer, {TAG[arm]} (was {q.get('value')}): {str(x.get('how') or '')[:120]}")
                continue
            h.setdefault("quantities", []).append({
                "id": f"ANS-{arm}-{i + 1}-{k + 1}", "what": str(x.get("what") or qs[i].get("q", ""))[:160],
                "unit": x.get("unit"), "expr": repr(v), "value": v, "refs": ["ANSWER"], "storey": x.get("storey"),
                "basis": f"answer, {TAG[arm]}: {str(x.get('how') or '')[:120]}"})
        h.setdefault("assumptions", []).append({
            "id": f"ANS-{arm}-{i + 1}", "what": str(qs[i].get("q", ""))[:200], "value": None,
            "why": f"answer, {TAG[arm]}: {str(a.get('answer') or '')[:300]}"})
    h["questions"] = [q for i, q in enumerate(qs) if i not in answered]
    h.setdefault("_meta", {})["oracle"] = {"arm": arm, "asked": len(qs), "answered": len(answered),
                                           "replaced": len(replaced),
                                           "quantities_added": sum(1 for q in h.get("quantities", [])
                                                                   if str(q.get("id", "")).startswith("ANS-"))}
    return h


def swap_draft(draft: dict, house: dict) -> dict:
    """The same draft lines, quantities recomputed from the answered house (plain code, no model): every line that
    uses a swapped figure (q:<id>) changes; nothing else does. New work from the answers is not added here."""
    d = json.loads(json.dumps(draft))
    values = {q.get("id"): q.get("value") for q in house.get("quantities") or []
              if isinstance(q.get("value"), (int, float))}
    changed = 0
    for ln in d.get("lines") or []:
        new = compute(ln.get("qty"), values)
        if new is not None and new != ln.get("quantity"):
            changed += 1
        ln["quantity"] = new if new is not None else ln.get("quantity")
    d["changed"] = changed
    return d


def caller(model: str, budget: float, timeout: float, images: bool):
    exe = shutil.which("claude")
    if not exe:
        raise SystemExit("claude CLI not found")
    tools = ["--tools", "Read", "--allowedTools", "Read"] if images else ["--tools", ""]
    cmd = [exe, "-p", *tools, "--strict-mcp-config", "--model", model, "--output-format", "json",
           "--max-budget-usd", f"{budget:.2f}", "--no-session-persistence"]

    def call(prompt: str, cwd: Path) -> tuple[dict, float]:
        try:
            p = subprocess.run(cmd, cwd=cwd, input=prompt, capture_output=True, text=True, encoding="utf-8",
                               timeout=timeout)
            o = json.loads(p.stdout)
        except (subprocess.TimeoutExpired, json.JSONDecodeError):
            return {}, 0.0
        return first_json(str(o.get("result") or "")) or {}, float(o.get("total_cost_usd") or 0.0)
    return call


def images_for(pages: Path, refs: list[str]) -> list[str]:
    out = []
    for r in refs[:MAX_SHEETS]:
        d = pages / r
        if (d / "overview.png").exists():
            out.append(f"{r} overview: {d / 'overview.png'}")
            tiles = sorted(d.glob("t_*.png"))
            if tiles:
                out.append(f"{r} tiles: " + ", ".join(str(t) for t in tiles))
    return out


def ask(house: dict, arm: str, call, pages: Path | None, firm_lines: str, cwd: Path, jobs: int = 3) -> dict:
    qs = house.get("questions") or []
    batches = [list(range(i, min(i + BATCH, len(qs)))) for i in range(0, len(qs), BATCH)]

    def one(idx: list[int]) -> tuple[list[dict], float]:
        body = PROMPT[arm].read_text(encoding="utf-8")
        body += "\n".join(f"{i + 1}. {qs[i].get('q')}  (refs: {', '.join(map(str, qs[i].get('refs') or []))})"
                          for i in idx) + "\n"
        body += "\nWhat the draft measured (house quantities; ids for \"replaces\"):\n" + json.dumps(
            [{k: q.get(k) for k in ("id", "what", "unit", "value", "storey")} for q in house.get("quantities", [])
             if not str(q.get("id", "")).startswith("ANS-")], separators=(",", ":")) + "\n"
        if arm == "expert":
            refs = sorted({s for i in idx for s in sheets_of(qs[i])})
            body += "\nSheet images you may open:\n" + "\n".join(images_for(pages, refs)) + "\n"
        else:
            body += "\nThe firm's take-off (section, description, quantity, unit):\n" + firm_lines + "\n"
        o, c = call(body, cwd)
        return [a for a in (o.get("answers") or []) if isinstance(a, dict)], c

    with ThreadPoolExecutor(max_workers=jobs) as ex:
        res = list(ex.map(one, batches))
    answers = [a for r, _ in res for a in r]
    return {"arm": arm, "answers": answers, "cost_usd": round(sum(c for _, c in res), 2),
            "batches": len(batches), "empty_batches": sum(1 for r, _ in res if not r)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.oracle", description=__doc__.split("\n")[0])
    ap.add_argument("src", type=Path, help="built job folder (house.json)")
    ap.add_argument("dest", type=Path, help="copy of it with the answers in, for the draft")
    ap.add_argument("--arm", choices=("expert", "firm"), required=True)
    ap.add_argument("--job", required=True)
    ap.add_argument("--golden", type=Path, help="ideal sets folder (firm arm)")
    ap.add_argument("--pages", type=Path, help="page renders (expert arm); default <src parent>/<job>-out/pages")
    ap.add_argument("--model", default="opus")
    ap.add_argument("--budget", type=float, default=3.0, help="dollar cap per batch of questions")
    ap.add_argument("--timeout", type=float, default=1800)
    ap.add_argument("--swap-run", type=Path, help="also recompute SRC's own draft with the swapped figures (no "
                    "model) and write it to SWAP_RUN/<job>/plain/takeoff.csv")
    ap.add_argument("--reuse", action="store_true", help="reuse DEST/oracle-<arm>.json instead of asking again")
    a = ap.parse_args(argv)
    house = json.loads((a.src / "house.json").read_text(encoding="utf-8"))
    pages = a.pages or a.src.parent / f"{a.job}-out" / "pages"
    firm = ""
    if a.arm == "firm":
        if not a.golden:
            raise SystemExit("--golden is needed for the firm arm")
        firm = (a.golden / a.job / "takeoff.csv").read_text(encoding="utf-8")
    elif not pages.exists():
        raise SystemExit(f"no page renders at {pages}")
    saved = a.dest / f"oracle-{a.arm}.json"
    res = (json.loads(saved.read_text(encoding="utf-8")) if a.reuse and saved.exists() else
           ask(house, a.arm, caller(a.model, a.budget, a.timeout, a.arm == "expert"), pages, firm, a.src))
    if not a.dest.exists():
        shutil.copytree(a.src, a.dest, ignore=shutil.ignore_patterns("draft.json", "route-*.log"))
    (a.dest / f"oracle-{a.arm}.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    h = merge(house, res["answers"], a.arm)
    (a.dest / "house.json").write_text(json.dumps(h, indent=1) + "\n", encoding="utf-8")
    m = h["_meta"]["oracle"]
    if a.swap_run:
        d = swap_draft(json.loads((a.src / "draft.json").read_text(encoding="utf-8")), h)
        (a.dest / "draft.swapped.json").write_text(json.dumps(d, indent=1) + "\n", encoding="utf-8")
        write_csv(d["lines"], a.swap_run / a.job / "plain" / "takeoff.csv")
        print(f"{a.job} swapped draft: {d['changed']} lines changed")
    print(f"{a.job} {a.arm}: asked {m['asked']}, answered {m['answered']}, replaced {m['replaced']}, quantities added "
          f"{m['quantities_added']}, ${res['cost_usd']:.2f}, empty batches {res['empty_batches']}/{res['batches']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
