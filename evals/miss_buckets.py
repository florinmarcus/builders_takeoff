"""Sort what the judge says our draft misses into four buckets, so each gets its own fix.

    we_have_it       the judge was wrong                         -> fix the judge
    drawn_missed     drawings show it, our draft left it out     -> a method rule, grounded in NRM (ADR 0049)
    not_on_drawings  the builder knew it from elsewhere          -> a question for the customer, never a quantity
    firm_extra       the builder's own choice                    -> accept

Reads judge-flow.json (evals.judge_flow) in each run folder, the pieces beside the ideal set, and the drawing
readings (transcripts) of each job. Evidence per piece is picked by plain code: transcript lines sharing its words.
Writes miss-buckets.json into the run folder (firm text: laptop only) and prints counts per job and bucket.

    python -m evals.miss_buckets --golden IDEAL --runs RUN [RUN ...] --extract EXTRACT_DIR [--model sonnet]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from evals import judge as J
from evals import judge_flow as F
from evals import judge_nrm as N
from evals import qty_groups as Q
from evals import run as R

PROMPT = Path(__file__).with_name("prompts") / "miss_bucket.v1.md"
BUCKETS = ("we_have_it", "drawn_missed", "not_on_drawings", "firm_extra")
OUT_FILE, CHUNK, EVIDENCE = "miss-buckets.json", 15, 10
STOP = set("with from into that this then than have each where which their there were been also only some over under "
           "make good existing new supply install fix fixing works work allow including incl area areas".split())


def words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]{4,}", text.lower()) if w not in STOP}


def transcript_lines(folder: Path) -> list[tuple[str, str, set]]:
    """(page ref, line, its words) for every non-empty line of the job's drawing readings, header left out."""
    out = []
    for p in sorted(folder.glob("*.md")):
        body = p.read_text(encoding="utf-8").split("---", 2)[-1]
        for ln in body.splitlines():
            ln = ln.strip(" -#*\t")
            if len(ln) > 6:
                out.append((p.stem, ln[:240], words(ln)))
    return out


def evidence(piece: str, lines: list[tuple[str, str, set]], n: int = EVIDENCE) -> list[str]:
    """Up to n transcript lines sharing the most words with the piece (two words, or one for a one-word piece)."""
    want = words(piece)
    need = 1 if len(want) <= 1 else 2
    scored = sorted(((len(want & w), i) for i, (_, _, w) in enumerate(lines) if len(want & w) >= need), reverse=True)
    return [f"{lines[i][0]} | {lines[i][1]}" for _, i in scored[:n]]


def misses(firm: list[dict], pmap: dict, flow: dict) -> list[dict]:
    """Each piece the judge found nothing for: firm ref, piece text."""
    out = []
    for f in firm:
        got = flow.get(f["ref"])
        ps = pmap.get(N._key(f))
        if not got or not ps:
            continue
        out += [{"firm": f["ref"], "piece": p} for p, o in zip(ps, got) if o is None]
    return out


def render(chunk: list[dict], ours: list[dict], lines) -> str:
    ps = "\n\n".join(f"M{i + 1} | {m['piece']}\nEVIDENCE:\n" + ("\n".join(evidence(m["piece"], lines)) or "(none)")
                     for i, m in enumerate(chunk))
    o = "\n".join(f"{x['ref']} | {x.get('unit') or ''} | {F._words(x)[:160]}" for x in ours)
    return f"{PROMPT.read_text(encoding='utf-8')}\n\nPIECES ({len(chunk)}):\n{ps}\n\nOURS ({len(ours)} lines):\n{o}\n"


def sort_job(ms: list[dict], ours: list[dict], lines, call) -> tuple[list[dict], float]:
    refs = {x["ref"] for x in ours}

    def ask(chunk):
        cost = 0.0
        for _ in range(2):
            reply = N._ask(call, render(chunk, ours, lines))
            if reply is None:
                continue
            text, c = reply
            cost += c
            try:
                rows = {r.get("piece"): r for r in J._json_in(text).get("pieces") or [] if isinstance(r, dict)}
            except (J.JudgeError, json.JSONDecodeError, AttributeError):
                continue
            out = []
            for i, m in enumerate(chunk):
                r = rows.get(f"M{i + 1}") or {}
                b = r.get("bucket") if r.get("bucket") in BUCKETS else None
                out.append(m | {"bucket": b, "ours": r.get("ours") if r.get("ours") in refs else None,
                                "evidence": r.get("evidence"), "why": str(r.get("why") or "")[:200]})
            return out, cost
        return [m | {"bucket": None} for m in chunk], cost
    done, cost = [], 0.0
    with ThreadPoolExecutor(max_workers=4) as ex:
        for out, c in ex.map(ask, [ms[s:s + CHUNK] for s in range(0, len(ms), CHUNK)]):
            done += out
            cost += c
    return done, round(cost, 4)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.miss_buckets", description=__doc__.split("\n")[0])
    ap.add_argument("--golden", required=True, type=Path)
    ap.add_argument("--runs", required=True, nargs="+", type=Path)
    ap.add_argument("--extract", required=True, type=Path, help="folder holding <job>-out/transcripts")
    ap.add_argument("--model", default="sonnet")
    a = ap.parse_args(argv)
    call = J.claude_call(a.model, 2.0, 300)
    print("| Run | Job | Missed pieces | " + " | ".join(BUCKETS) + " | unsorted |")
    print("|---|---|---|" + "---|" * (len(BUCKETS) + 1))
    for run in a.runs:
        for jd in sorted(p for p in run.iterdir() if p.is_dir() and R.JOB_RE.match(p.name)):
            flow_p = jd / "plain" / F.OUT_FILE
            if not flow_p.exists():
                continue
            firm, ours = Q.job_lines(a.golden, jd)
            pmap = json.loads((a.golden / jd.name / F.PIECES_FILE).read_text(encoding="utf-8"))
            ms = misses(firm, pmap, F.pieces_of(json.loads(flow_p.read_text(encoding="utf-8")), flow_p))
            lines = transcript_lines(a.extract / f"{jd.name}-out" / "transcripts")
            done, cost = sort_job(ms, ours, lines, call)
            (jd / "plain" / OUT_FILE).write_text(json.dumps({"misses": done, "cost_usd": cost}, indent=1) + "\n",
                                                 encoding="utf-8")
            n = Counter(m["bucket"] for m in done)
            print(f"| {run.name} | {jd.name} | {len(done)} | " + " | ".join(str(n[b]) for b in BUCKETS)
                  + f" | {n[None]} |", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
