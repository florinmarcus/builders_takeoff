"""Before a missed piece leaves the score as "not on the drawings", read the drawings properly (E13).

The firm's take-offs are end-of-job versions: they hold work agreed after the contract, from outside the drawings.
Our draft reads only the drawings, so such work is not a miss. But the word search in evals.miss_buckets is weak,
and removing too much flatters us. So each piece sorted "not_on_drawings" or "firm_extra" is checked again:

    1 pick pages      model: from the job's page list (ref, kind, title, what it shows), up to 4 pages per piece
    2 read and decide model: the full readings of those pages; "shown", "implied" or "not_shown"; in doubt, implied
    3 score           code: only "not_shown" leaves the score; the rest are real misses

Adds "drawn" (verdict, page, quote, why) to each checked miss in miss-buckets.json, and prints per job the share
of pieces found against everything and against what the drawings support.

    python -m evals.drawn_check --runs RUN [RUN ...] --extract EXTRACT_DIR [--model sonnet]
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from evals import judge as J
from evals import judge_flow as F
from evals import judge_nrm as N
from evals import miss_buckets as M
from evals import run as R

PICK = Path(__file__).with_name("prompts") / "pick_pages.v1.md"
CHECK = Path(__file__).with_name("prompts") / "drawn_check.v1.md"
VERDICTS = ("shown", "implied", "not_shown")
TO_CHECK = ("not_on_drawings", "firm_extra")
PAGES, PAGE_CHARS, CHUNK = 4, 40000, 20


def page_index(out: Path) -> dict[str, str]:
    """{page ref: "kind | title | shows"} for pages that have a reading."""
    have = {p.stem for p in (out / "transcripts").glob("*.md")}
    entries = json.loads((out / "scrapbook.json").read_text(encoding="utf-8"))["entries"]
    return {e["ref"]: f"{e.get('kind') or ''} | {e.get('title') or ''} | {e.get('shows') or ''}"
            for e in entries if e.get("ref") in have}


def reading(out: Path, ref: str) -> str:
    text = (out / "transcripts" / f"{ref}.md").read_text(encoding="utf-8").split("---", 2)[-1]
    return text[:PAGE_CHARS]


def pick(pieces: list[str], index: dict[str, str], call) -> dict[int, list[str]]:
    """{piece position: [page refs]} (known refs only, at most PAGES); unanswered pieces get none."""
    head, lst = PICK.read_text(encoding="utf-8"), "\n".join(f"{r} | {t}" for r, t in index.items())
    out = {}
    for s in range(0, len(pieces), CHUNK):
        part = pieces[s:s + CHUNK]
        body = "\n".join(f"M{i + 1} | {p}" for i, p in enumerate(part))
        reply = N._ask(call, f"{head}\n\nPAGES ({len(index)}):\n{lst}\n\nPIECES ({len(part)}):\n{body}\n")
        if reply is None:
            continue
        try:
            rows = J._json_in(reply[0]).get("picks") or []
        except (J.JudgeError, json.JSONDecodeError, AttributeError):
            continue
        for r in rows:
            m = str(r.get("piece") or "")
            if m[:1] == "M" and m[1:].isdigit() and 0 < int(m[1:]) <= len(part):
                out[s + int(m[1:]) - 1] = [p for p in (r.get("pages") or []) if p in index][:PAGES]
    return out


def check(piece: str, pages: dict[str, str], call) -> dict | None:
    """{verdict, page, quote, why}, or None when no usable answer."""
    body = "\n\n".join(f"=== PAGE {r}\n{t}" for r, t in pages.items()) or "(no pages)"
    for _ in range(2):
        reply = N._ask(call, f"{CHECK.read_text(encoding='utf-8')}\n\nPIECE: {piece}\n\nPAGES:\n{body}\n")
        if reply is None:
            continue
        try:
            r = J._json_in(reply[0])
        except (J.JudgeError, json.JSONDecodeError, AttributeError):
            continue
        if r.get("verdict") in VERDICTS:
            return {"verdict": r["verdict"], "page": r.get("page") if r.get("page") in pages else None,
                    "quote": str(r.get("quote") or "")[:200] or None, "why": str(r.get("why") or "")[:200]}
    return None


def drawable(flow: dict, misses: list[dict]) -> tuple[int, int, int]:
    """(pieces, found, left out): left out = misses the stricter check says the drawings do not show."""
    total = sum(len(v) for v in flow.values())
    found = sum(1 for v in flow.values() for o in v if o)
    out = sum(1 for m in misses if (m.get("drawn") or {}).get("verdict") == "not_shown")
    return total, found, out


def run_job(jd: Path, extract: Path, call) -> tuple[int, int, int]:
    mp = jd / "plain" / M.OUT_FILE
    data = json.loads(mp.read_text(encoding="utf-8"))
    out = extract / f"{jd.name}-out"
    todo = [m for m in data["misses"] if m.get("bucket") in TO_CHECK and "drawn" not in m]
    if todo:
        index = page_index(out)
        picks = pick([m["piece"] for m in todo], index, call)

        def one(k):
            refs = picks.get(k, [])
            return check(todo[k]["piece"], {r: reading(out, r) for r in refs}, call)
        with ThreadPoolExecutor(max_workers=4) as ex:
            for m, v in zip(todo, ex.map(one, range(len(todo)))):
                if v is not None:
                    m["drawn"] = v
        mp.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    flow = F.pieces_of(json.loads((jd / "plain" / F.OUT_FILE).read_text(encoding="utf-8")), jd)
    return drawable(flow, data["misses"])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.drawn_check", description=__doc__.split("\n")[0])
    ap.add_argument("--runs", required=True, nargs="+", type=Path)
    ap.add_argument("--extract", required=True, type=Path)
    ap.add_argument("--model", default="sonnet")
    a = ap.parse_args(argv)
    call = J.claude_call(a.model, 2.0, 300)
    print("| Run | Job | Pieces | Found | Left out (not on drawings) | Against everything | Against the drawings |")
    print("|---|---|---|---|---|---|---|")
    for run in a.runs:
        for jd in sorted(p for p in run.iterdir() if p.is_dir() and R.JOB_RE.match(p.name)):
            if not (jd / "plain" / M.OUT_FILE).exists():
                continue
            t, f, o = run_job(jd, a.extract, call)
            print(f"| {run.name} | {jd.name} | {t} | {f} | {o} | {f / t:.0%} | {f / (t - o):.0%} |", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
