"""ADR 0028: the written documents digested into work items (specs.json), page by page, citing page refs.

The pages are the text pages the scrapbook marks as needed for a take-off ("yes" or "maybe"). Code sends them in
batches of about BATCH_CHARS characters to claude -p (no tools) and checks that every item cites a page of its batch.

    python -m extract.specs OUT_DIR JOB_DIR [--model sonnet] [--jobs 4]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from extract.llm import claude_call, first_json

PROMPT = Path(__file__).with_name("prompts") / "specs.v2.md"
BATCH_CHARS = 30000
KINDS = {"work", "provisional_sum", "prime_cost", "contingency", "prelims", "option", "by_others"}


def text_pages(out: Path, job: Path) -> list[tuple[str, str]]:
    import pymupdf
    scrap = json.loads((out / "scrapbook.json").read_text(encoding="utf-8"))["entries"]
    docs, res = {}, []
    for e in scrap:
        wanted = e.get("takeoff") in ("yes", "maybe") or e.get("kind") == "planning"   # conditions can add work
        if e.get("drawing") or not wanted or not e.get("page"):
            continue
        d = docs.setdefault(e["file"], pymupdf.open(str(job / e["file"])))
        t = " ".join(d[e["page"] - 1].get_text().split())
        if t:
            res.append((e["ref"], f"[{e['ref']} | {e['file']} p{e['page']}]\n{t}"))
    return res


def batches(pages: list[tuple[str, str]], limit: int = BATCH_CHARS) -> list[list[tuple[str, str]]]:
    out, cur, n = [], [], 0
    for p in pages:
        if cur and n + len(p[1]) > limit:
            out.append(cur); cur, n = [], 0
        cur.append(p); n += len(p[1])
    return out + ([cur] if cur else [])


def check(items: list[dict], refs: set[str]) -> list[dict]:
    """Keep items that cite a page of the batch; fix unknown kinds to 'work'."""
    keep = []
    for it in items:
        if isinstance(it, dict) and it.get("page") in refs and it.get("item"):
            it["kind"] = it.get("kind") if it.get("kind") in KINDS else "work"
            keep.append(it)
    return keep


def build(out: Path, job: Path, call, jobs: int = 4) -> dict:
    head = PROMPT.read_text(encoding="utf-8")
    bs = batches(text_pages(out, job))

    def one(b):
        text, cost, _ = call(head + "\n\nPAGES:\n\n" + "\n\n".join(t for _, t in b))
        obj = first_json(text) or {}
        return check(obj.get("items") or [], {r for r, _ in b}), cost, len(obj.get("items") or [])
    items, cost, dropped = [], 0.0, 0
    with ThreadPoolExecutor(max_workers=jobs) as ex:
        for got, c, n in ex.map(one, bs):
            items += got; cost += c; dropped += n - len(got)
    for i, it in enumerate(items, 1):
        it["id"] = f"S{i:03d}"
    return {"schema": "specs.v1", "prompt_sha256": hashlib.sha256(PROMPT.read_bytes()).hexdigest(),
            "batches": len(bs), "items": items, "dropped": dropped, "cost_usd": round(cost, 4)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m extract.specs", description=__doc__.split("\n")[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("job", type=Path)
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--budget", type=float, default=2.0)
    a = ap.parse_args(argv)
    s = build(a.out, a.job, claude_call(a.model, a.budget, 1200), a.jobs)
    (a.out / "specs.json").write_text(json.dumps(s, indent=1) + "\n", encoding="utf-8")
    kinds = {}
    for it in s["items"]:
        kinds[it["kind"]] = kinds.get(it["kind"], 0) + 1
    print(f"{len(s['items'])} items from {s['batches']} batches, dropped {s['dropped']}, ${s['cost_usd']:.2f}; {kinds}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
