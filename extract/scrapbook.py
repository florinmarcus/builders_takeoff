"""Step 2 of ADR 0028: the scrapbook, one entry per page of the job.

Code gives each batch of pages to claude -p (no tools): the page list facts (file, page, size, drawing or not) and
the first SNIPPET characters of each page's text layer. Claude answers one entry per page ref: kind, title, drawing
number, revision, scale, what it shows, and whether it matters for a take-off. Code checks exactly one entry per
page ref, fills a placeholder for any page left out (kind "unknown"), and saves `scrapbook.json`.

    python -m extract.scrapbook OUT_DIR JOB_DIR [--model sonnet] [--batch 40]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PROMPT = Path(__file__).with_name("prompts") / "scrapbook.v1.md"
SNIPPET = 500
BATCH = 40
BATCH_WORKERS = 4           # batches sent to claude at once
KINDS = {"plan", "elevation", "section", "detail", "schedule", "notes", "site", "specification", "survey",
         "report", "contract", "planning", "photo", "other", "unknown"}


def page_text(job: Path, page: dict) -> str:
    import pymupdf
    try:
        with pymupdf.open(str(job / page["file"])) as doc:
            t = doc[page["page"] - 1].get_text()
    except Exception:
        return ""
    return " ".join(t.split())[:SNIPPET]


def render_batch(rows: list[dict]) -> str:
    head = PROMPT.read_text(encoding="utf-8")
    lines = [f"{r['ref']} | {r['file']} p{r['page']} | {r.get('w_mm')}x{r.get('h_mm')} mm | "
             f"{'drawing sheet' if r.get('drawing') else 'text page'} | {r['snippet'] or '(no text layer)'}"
             for r in rows]
    return head + "\n\nPAGES:\n" + "\n".join(lines) + "\n"


def parse(text: str, refs: list[str]) -> dict[str, dict]:
    text = text.strip()
    i = text.find("{")
    if i < 0:
        return {}
    try:
        obj, _ = json.JSONDecoder().raw_decode(text[i:])
    except json.JSONDecodeError:
        return {}
    out, want = {}, set(refs)
    for e in obj.get("entries", []) if isinstance(obj, dict) else []:
        if isinstance(e, dict) and e.get("ref") in want and e["ref"] not in out:
            e["kind"] = e.get("kind") if e.get("kind") in KINDS else "other"
            out[e["ref"]] = e
    return out


def _batch(part: list[dict], snippets: dict[str, str], call) -> tuple[dict[str, dict], float]:
    rows = [dict(p, snippet=snippets.get(p["ref"], "")) for p in part]
    refs = [p["ref"] for p in part]
    got, cost = {}, 0.0
    for _ in range(2):
        text, c = call(render_batch(rows))
        cost += c
        got = parse(text, refs)
        if len(got) == len(refs):
            break
    return got, cost


def build(pages: list[dict], snippets: dict[str, str], call, batch: int = BATCH,
          workers: int = BATCH_WORKERS) -> dict:
    """call(prompt) -> (answer, cost). {'entries': [... one per page, in page order], 'left_out': n, 'cost_usd'}
    Batches are independent, so `workers` of them run at once; the entries are put back in page order."""
    entries, cost = {}, 0.0
    parts = [pages[k:k + batch] for k in range(0, len(pages), batch)]
    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        for got, c in ex.map(lambda part: _batch(part, snippets, call), parts):
            entries.update(got)
            cost += c
    left = 0
    out = []
    for p in pages:
        e = entries.get(p["ref"])
        if e is None:
            left += 1
            e = {"ref": p["ref"], "kind": "unknown", "title": None, "shows": None, "takeoff": None}
        out.append({"ref": p["ref"], "file": p["file"], "page": p["page"], "drawing": bool(p.get("drawing")), **e})
    return {"schema": "scrapbook.v1", "prompt_sha256": hashlib.sha256(PROMPT.read_bytes()).hexdigest(),
            "entries": out, "left_out": left, "cost_usd": round(cost, 4)}


def check(scrap: dict, pages: list[dict]) -> list[str]:
    """Exactly one entry per page ref, in the page list's order."""
    refs = [e["ref"] for e in scrap["entries"]]
    want = [p["ref"] for p in pages]
    probs = []
    if refs != want:
        probs.append(f"entries do not match the page list ({len(refs)} entries, {len(want)} pages)")
    dup = sorted({r for r in refs if refs.count(r) > 1})
    if dup:
        probs.append("refs twice: " + ", ".join(dup[:5]))
    if scrap.get("left_out"):
        probs.append(f"{scrap['left_out']} pages left out by the model (kind unknown)")
    return probs


def claude_call(model: str, budget: float, timeout: float):
    exe = shutil.which("claude")
    if not exe:
        raise SystemExit("claude CLI not found")
    cmd = [exe, "-p", "--tools", "", "--strict-mcp-config", "--model", model, "--output-format", "json",
           "--max-budget-usd", f"{budget:.2f}", "--no-session-persistence"]

    def call(prompt: str) -> tuple[str, float]:
        p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding="utf-8", timeout=timeout)
        try:
            o = json.loads(p.stdout)
        except json.JSONDecodeError:
            return "", 0.0
        return str(o.get("result") or ""), float(o.get("total_cost_usd") or 0.0)
    return call


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m extract.scrapbook", description=__doc__.split("\n")[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("job", type=Path)
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--batch", type=int, default=BATCH)
    ap.add_argument("--workers", type=int, default=BATCH_WORKERS, help="batches sent at once")
    ap.add_argument("--budget", type=float, default=1.0)
    ap.add_argument("--timeout", type=float, default=600)
    a = ap.parse_args(argv)
    pages = json.loads((a.out / "pages.json").read_text())["pages"]
    snippets = {p["ref"]: page_text(a.job, p) for p in pages if p.get("page")}
    scrap = build(pages, snippets, claude_call(a.model, a.budget, a.timeout), a.batch, a.workers)
    (a.out / "scrapbook.json").write_text(json.dumps(scrap, indent=1) + "\n", encoding="utf-8")
    probs = check(scrap, pages)
    kinds = {}
    for e in scrap["entries"]:
        kinds[e["kind"]] = kinds.get(e["kind"], 0) + 1
    print(f"{len(scrap['entries'])} entries, ${scrap['cost_usd']:.2f}; kinds {kinds}")
    for p in probs:
        print("  " + p)
    return 0 if not probs else 1


if __name__ == "__main__":
    sys.exit(main())
