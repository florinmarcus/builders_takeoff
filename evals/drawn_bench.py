"""Line check bench: score a tag prompt on synthetic firm lines with a known class (W1.57, ADR 0079). No firm data.

Each bench line (evals/bench/drawn_bench.v1.json) has an expected class: drawn, implied or not_shown. The prompt
sees what `evals.drawn` shows it (page list, page readings, specification items, a few lines per call) and its
answer is read as a class (`evals.drawn.klass`: v1's unsure is implied, its not_drawn not_shown).

```
bench.json ─► per job, lines in calls of CHUNK ─► model (claude -p, or a replay record keyed by prompt sha256)
           ─► class per line ─► confusion table (expected x got), every miss listed, the pass rule:
              every not_shown line got not_shown, and at most 1 implied line got not_shown
```

    python -m evals.drawn_bench --prompt evals/prompts/drawn_tag.v2.md --live [--model opus] [--record FILE]
    python -m evals.drawn_bench --prompt evals/prompts/drawn_tag.v2.md --replay FILE
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from evals import drawn as T
from evals import judge as J
from extract.tasks import ShaStore

ROOT = Path(__file__).resolve().parent.parent
BENCH = Path(__file__).with_name("bench") / "drawn_bench.v1.json"
CLASSES = ("drawn", "implied", "not_shown")
CHUNK = 4


def load(path: Path = BENCH) -> list[dict]:
    return json.loads(Path(path).read_text(encoding="utf-8"))["jobs"]


def pages(job: dict) -> dict[str, str]:
    """{ref: reading}: inline pages, or the scan's transcripts (the text after the front matter)."""
    if "pages" in job:
        return dict(job["pages"])
    d = ROOT / job["transcripts"]
    return {r: (d / f"{r}.md").read_text(encoding="utf-8").split("---", 2)[-1] for r in job["index"]
            if (d / f"{r}.md").exists()}


def prompts(head: str, jobs: list[dict]) -> list[tuple[dict, list[dict], str]]:
    """(job, lines, prompt) per call, built with the tagger's own render."""
    out = []
    for job in jobs:
        pg, lines = pages(job), job["lines"]
        for s in range(0, len(lines), CHUNK):
            part = lines[s:s + CHUNK]
            out.append((job, part, T.render(head, part, pg, job.get("specs") or {}, job["index"])))
    return out


def replay_call(record: dict):
    store = ShaStore(record)

    def call(text: str):
        got = store.get(text)
        if got is None:
            raise J.JudgeError("no recorded answer for this prompt (record it with --live --record)")
        return got, 0.0
    return call


def recording(call, record: dict):
    store = ShaStore(record)

    def rec(text: str):
        answer, cost = call(text)
        store.put(text, answer)
        return answer, cost
    return rec


def run(head: str, call, jobs: list[dict]) -> list[dict]:
    """One row per bench line: ref, job, expected, got (a class, or None when unanswered), page, what."""
    rows = []
    for job, part, text in prompts(head, jobs):
        got = T.ask(call, text, len(part))
        for i, ln in enumerate(part):
            g = got.get(i) or {}
            rows.append({"job": job["job"], "ref": ln["ref"], "line": T.line_text(ln), "expected": ln["expected"],
                         "got": T.klass(g.get("tag")), "page": g.get("page"), "what": g.get("what")})
    return rows


def confusion(rows: list[dict]) -> dict[str, dict[str, int]]:
    t = {e: {g: 0 for g in CLASSES + ("none",)} for e in CLASSES}
    for r in rows:
        t[r["expected"]][r["got"] or "none"] += 1
    return t


def verdict(rows: list[dict]) -> dict:
    """The pass rule: never keep a not_shown line (every one got not_shown), at most one implied line removed (got
    not_shown or no answer), no drawn line removed."""
    kept_not_shown = [r["ref"] for r in rows if r["expected"] == "not_shown" and r["got"] != "not_shown"]
    implied_lost = [r["ref"] for r in rows if r["expected"] == "implied" and r["got"] not in ("drawn", "implied")]
    drawn_lost = [r["ref"] for r in rows if r["expected"] == "drawn" and r["got"] not in ("drawn", "implied")]
    ok = not kept_not_shown and len(implied_lost) <= 1 and not drawn_lost
    return {"pass": ok, "not_shown_kept": kept_not_shown, "implied_removed": implied_lost, "drawn_removed": drawn_lost}


def table(rows: list[dict]) -> str:
    t = confusion(rows)
    out = ["| Expected \\ got | drawn | implied | not_shown | no answer | right |", "|---|---|---|---|---|---|"]
    for e in CLASSES:
        n = sum(t[e].values())
        out.append(f"| {e} | {t[e]['drawn']} | {t[e]['implied']} | {t[e]['not_shown']} | {t[e]['none']} | "
                   f"{t[e][e]}/{n} |")
    keep = sum(1 for r in rows if (r["expected"] == "not_shown") == (r["got"] == "not_shown"))
    out.append(f"\nKept or removed right: {keep}/{len(rows)}")
    miss = [r for r in rows if r["got"] != r["expected"]]
    if miss:
        out.append("\nMisses:")
        out += [f"- {r['job']} {r['ref']}: expected {r['expected']}, got {r['got']} ({r['line']}; "
                f"page {r['page']}: {r['what']})" for r in miss]
    v = verdict(rows)
    out.append(f"\nPass: {'yes' if v['pass'] else 'no'} (not_shown kept: {v['not_shown_kept'] or 'none'}; "
               f"implied removed: {v['implied_removed'] or 'none'}; drawn removed: {v['drawn_removed'] or 'none'})")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.drawn_bench", description=__doc__.split("\n")[0])
    ap.add_argument("--prompt", required=True, type=Path)
    ap.add_argument("--bench", type=Path, default=BENCH)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--live", action="store_true", help="ask the model (claude -p)")
    src.add_argument("--replay", type=Path, help="a record of answers keyed by prompt sha256")
    ap.add_argument("--record", type=Path, help="with --live: save the answers here")
    ap.add_argument("--model", default="opus")
    a = ap.parse_args(argv)
    head = a.prompt.read_text(encoding="utf-8")
    if a.live:
        record: dict = {}
        call = recording(J.claude_call(a.model, 2.0, 600), record)
    else:
        call = replay_call(json.loads(a.replay.read_text(encoding="utf-8")))
    rows = run(head, call, load(a.bench))
    if a.live and a.record:
        a.record.write_text(json.dumps(record, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"## {a.prompt.name}: {len(rows)} lines\n")
    print(table(rows))
    return 0 if verdict(rows)["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
