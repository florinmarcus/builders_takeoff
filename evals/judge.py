"""The judge (P107): pairs the firm's lines with ours by meaning, where the word matcher (match.py) misses.

match.py pairs lines that share enough words. Hand checks on 2026-12-03 found it misses most real pairs (one job:
14 of 30 sampled firm lines were in the plain take-off; the matcher found 3). The judge asks Claude, once per batch
of firm lines, which of our lines is the same piece of work ("same"), a wider item that includes it ("within"),
or nothing ("none"). Descriptions only: it never sees quantities or the drawings, and it scores nothing else.

It is reported next to the word score, never instead of it. The prompt is versioned (prompts/judge.v1.md) and its
sha256 goes into the output. Lines are sent as F1.., O1.. so no firm ref or file name leaves the laptop.

    python -m evals.judge --golden FOLDER --runs RUN_DIR [RUN_DIR ...] [--out FILE] [--model sonnet]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import time
from pathlib import Path

from evals import importer, match
from evals import run as R
from extract import slots

PROMPT = Path(__file__).with_name("prompts") / "judge.v1.md"
KINDS = ("same", "within", "none")
CHUNK = 30                       # firm lines per call (120 swung 122-145 on one take-off; 30 gave 116-120)
CONTESTANTS = ("loop", "single", "plain")


class JudgeError(Exception):
    pass


def render(firm: list[dict], ours: list[dict], start: int) -> str:
    """The prompt text for one batch. firm[i] is F<start+i+1>; ours[j] is O<j+1>."""
    def line(tag, ln):
        unit = ln.get("unit") or ln.get("unit_raw") or ""
        return f"{tag} | {unit} | {' '.join(str(ln.get('description') or '').split())[:200]}"
    head = PROMPT.read_text(encoding="utf-8")
    f = "\n".join(line(f"F{start + i + 1}", ln) for i, ln in enumerate(firm))
    o = "\n".join(line(f"O{j + 1}", ln) for j, ln in enumerate(ours))
    return f"{head}\n\nFIRM ({len(firm)} lines):\n{f}\n\nOURS ({len(ours)} lines):\n{o}\n"


def _json_in(text: str):
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        text = text.rsplit("```", 1)[0]
    i = text.find("{")
    if i < 0:
        raise JudgeError("no JSON object in the answer")
    obj, _ = json.JSONDecoder().raw_decode(text[i:])
    return obj


def parse(text: str, firm_tags: list[str], n_ours: int, kinds: tuple = KINDS) -> dict[str, dict]:
    """{F tag: {'ours': 'O3' | None, 'kind'}} for the tags given. An unknown OURS tag or kind counts as none;
    a tag the answer leaves out is not in the result (unjudged)."""
    obj = _json_in(text)
    rows = obj.get("verdicts") if isinstance(obj, dict) else None
    if not isinstance(rows, list):
        raise JudgeError("answer has no verdicts list")
    want, out = set(firm_tags), {}
    for r in rows:
        if not isinstance(r, dict) or r.get("firm") not in want or r["firm"] in out:
            continue
        kind, ours = r.get("kind"), r.get("ours")
        ok_ours = isinstance(ours, str) and ours[:1] == "O" and ours[1:].isdigit() and 1 <= int(ours[1:]) <= n_ours
        if kind not in kinds or (kind != "none" and not ok_ours):
            kind, ours = "none", None
        out[r["firm"]] = {"ours": ours if kind != "none" else None, "kind": kind}
    return out


def claude_call(model: str, budget: float, timeout: float):
    """A call(text) -> (answer, cost) that runs claude -p with no tools, no connectors, prompt on stdin."""
    exe = shutil.which("claude")
    if not exe:
        raise JudgeError("claude CLI not found")
    cmd = [exe, "-p", "--tools", "", "--strict-mcp-config", "--model", model, "--output-format", "json",
           "--max-budget-usd", f"{budget:.2f}", "--no-session-persistence"]

    def call(text: str) -> tuple[str, float]:
        p = slots.run(cmd, text, timeout)
        try:
            out = json.loads(p.stdout)
        except json.JSONDecodeError:
            raise JudgeError(f"claude exit {p.returncode}: not JSON")
        return str(out.get("result") or ""), float(out.get("total_cost_usd") or 0.0)
    return call


def judge(firm: list[dict], ours: list[dict], call, chunk: int = CHUNK) -> dict:
    """{'verdicts': {firm index: {'ours': our index | None, 'kind'}}, 'unjudged': n, 'cost_usd', 'calls'}."""
    verdicts, cost, calls, unjudged = {}, 0.0, 0, 0
    if not ours:
        return {"verdicts": {i: {"ours": None, "kind": "none"} for i in range(len(firm))},
                "unjudged": 0, "cost_usd": 0.0, "calls": 0}
    for start in range(0, len(firm), chunk):
        part = firm[start:start + chunk]
        tags = [f"F{start + i + 1}" for i in range(len(part))]
        got = {}
        for _ in range(2):                                   # one retry for a garbled answer
            text, c = call(render(part, ours, start))
            cost, calls = cost + c, calls + 1
            try:
                got = parse(text, tags, len(ours))
                break
            except (JudgeError, json.JSONDecodeError):
                got = {}
        for i, tag in enumerate(tags):
            v = got.get(tag)
            if v is None:
                unjudged += 1
                continue
            verdicts[start + i] = {"ours": int(v["ours"][1:]) - 1 if v["ours"] else None, "kind": v["kind"]}
    return {"verdicts": verdicts, "unjudged": unjudged, "cost_usd": round(cost, 4), "calls": calls}


def summary(res: dict, n_firm: int) -> dict:
    v = res["verdicts"].values()
    same = sum(1 for x in v if x["kind"] == "same")
    within = sum(1 for x in v if x["kind"] == "within")
    return {"n": n_firm, "same": same, "within": within, "unjudged": res["unjudged"],
            "same_share": round(same / n_firm, 4) if n_firm else None,
            "same_or_within_share": round((same + within) / n_firm, 4) if n_firm else None,
            "cost_usd": res["cost_usd"], "calls": res["calls"]}


def lines_of(folder: Path, who: str) -> list[dict] | None:
    if who == "plain":
        p = folder / "takeoff.csv"
        return R.plain_lines(p) if p.exists() else None
    p = folder / "review.v1.json"
    if not p.exists():
        return None
    try:
        return match.our_lines(json.loads(p.read_text(encoding="utf-8")))
    except (json.JSONDecodeError, KeyError, TypeError):
        return None


def firm_lines(golden: Path, job: str, ideal: bool = False) -> list[dict]:
    """The firm lines we score against: from an approved drawings-only set only (ADR 0073; ideal=True: the tagger
    and the drawn-set builder, which read the ideal set itself)."""
    f, cm = R.firm_takeoff(golden, golden / job, ideal)
    return importer.import_takeoff(f, cm)["lines"]


def judge_runs(golden: Path, runs: list[Path], call, say=print, chunk: int = CHUNK) -> dict:
    """Every job and contestant found in the run folders: judge, write judge.json beside the take-off (laptop
    only), return counts only."""
    out = {"prompt_sha256": hashlib.sha256(PROMPT.read_bytes()).hexdigest(), "jobs": {}}
    for run in runs:
        for jd in sorted(p for p in run.iterdir() if p.is_dir() and R.JOB_RE.match(p.name)):
            firm = firm_lines(golden, jd.name)
            for who in CONTESTANTS:
                ours = lines_of(jd / who, who)
                if ours is None:
                    continue
                t0 = time.monotonic()
                res = judge(firm, ours, call, chunk)
                s = summary(res, len(firm)) | {"ours_lines": len(ours), "seconds": round(time.monotonic() - t0, 1)}
                (jd / who / "judge.json").write_text(json.dumps(
                    {"prompt_sha256": out["prompt_sha256"],
                     "verdicts": {firm[i]["ref"]: {"ours": ours[v["ours"]]["ref"] if v["ours"] is not None else None,
                                                   "kind": v["kind"]} for i, v in res["verdicts"].items()}},
                    indent=1) + "\n")
                out["jobs"].setdefault(jd.name, {})[who] = s
                say(f"{jd.name} {who}: same {s['same']}/{s['n']}, within {s['within']}, "
                    f"unjudged {s['unjudged']}, ${s['cost_usd']:.2f}")
    return out


def _pct(k: int, n: int) -> str:
    return f"{100 * k / n:.0f}%" if n else "-"


def to_markdown(rep: dict) -> str:
    rows = ["# Judged coverage (P107)", "",
            f"Prompt judge.v1.md, sha256 {rep['prompt_sha256'][:12]}. Opaque job ids and counts only.", "",
            "| Job | Contestant | Firm lines | Our lines | Same | Same or within | Unjudged | Cost |",
            "|---|---|---|---|---|---|---|---|"]
    tot = {}
    for job, by in sorted(rep["jobs"].items()):
        for who, s in by.items():
            rows.append(f"| {job} | {who} | {s['n']} | {s['ours_lines']} | {_pct(s['same'], s['n'])} | "
                        f"{_pct(s['same'] + s['within'], s['n'])} | {s['unjudged']} | ${s['cost_usd']:.2f} |")
            t = tot.setdefault(who, {"n": 0, "same": 0, "within": 0, "cost": 0.0, "jobs": 0})
            t["n"] += s["n"]; t["same"] += s["same"]; t["within"] += s["within"]; t["cost"] += s["cost_usd"]
            t["jobs"] += 1
    rows += ["", "| Contestant | Jobs | Firm lines | Same | Same or within | Cost |", "|---|---|---|---|---|---|"]
    for who, t in tot.items():
        rows.append(f"| {who} | {t['jobs']} | {t['n']} | {_pct(t['same'], t['n'])} | "
                    f"{_pct(t['same'] + t['within'], t['n'])} | ${t['cost']:.2f} |")
    return "\n".join(rows) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.judge", description=__doc__.split("\n")[0])
    ap.add_argument("--golden", required=True, type=Path)
    ap.add_argument("--runs", required=True, nargs="+", type=Path, help="run folders written by evals.run")
    ap.add_argument("--out", type=Path, help="write the markdown table here as well")
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--budget", type=float, default=2.0, help="dollar cap per call")
    ap.add_argument("--timeout", type=float, default=900)
    ap.add_argument("--chunk", type=int, default=CHUNK, help="firm lines per call (smaller is steadier, P109)")
    a = ap.parse_args(argv)
    for r in a.runs:
        R.check_out(r, a.golden)
    rep = judge_runs(a.golden, a.runs, claude_call(a.model, a.budget, a.timeout), chunk=a.chunk)
    md = to_markdown(rep)
    print(md)
    if a.out:
        a.out.write_text(md, encoding="utf-8")
        a.out.with_suffix(".json").write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
