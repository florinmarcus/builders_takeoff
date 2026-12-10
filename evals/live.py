"""One real job, end to end, followed and answered in the live page (ADR 0045, 0046, 0047).

    python -m evals.live DRAWINGS --name NAME [--max-q 8] [--root ~/Take-offs]

Writes ROOT/NAME/: job.json, trace.jsonl (every step, in words), qN.png (the drawing each question is about),
takeoff.csv (the final take-off, with "was" on the lines the answers changed). The route runs as usual, with
BT_TRACE set; the clarifying questions use the human arm of evals.grill: the run waits for answers.jsonl, which the
live page writes. Test harness for now: it lives in evals until the plugin runs jobs (parking lot).
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from pathlib import Path

from extract import trace


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.live", description=__doc__.split("\n")[0])
    ap.add_argument("drawings", type=Path)
    ap.add_argument("--name", required=True)
    ap.add_argument("--max-q", type=int, default=8)
    ap.add_argument("--root", type=Path, default=Path.home() / "Take-offs")
    a = ap.parse_args(argv)
    t = a.root / a.name
    t.mkdir(parents=True, exist_ok=True)
    out, run = t / "work", t / "run"
    os.environ["BT_TRACE"] = str(t)
    (t / "job.json").write_text(json.dumps({"name": a.name}), encoding="utf-8")
    files = [p for p in a.drawings.iterdir() if p.suffix.lower() == ".pdf"]
    if not (t / trace.FILE).exists():
        trace.event(t, "read", 1, f"Started: {len(files)} drawing files")

    from extract import route
    if not (run / a.name / "draft.json").exists():          # a run that stopped after its draft goes on from there
        route.main([str(a.drawings), "--out", str(out), "--run", str(run), "--job", a.name])

    house = json.loads((out / "house.json").read_text(encoding="utf-8"))
    q = {x["id"]: x for x in house.get("quantities") or []}
    size = f", about {round(q['total_gia']['value'])} m2" if "total_gia" in q else ""
    intro = (f"A {len(house.get('storeys') or [])}-storey building{size}. Clear from the drawings: "
             f"{len(q)} figures. I will ask up to {a.max_q} questions, one at a time, biggest first.")
    (t / "job.json").write_text(json.dumps({"name": a.name, "intro": intro}), encoding="utf-8")

    from evals import grill
    grill.main([str(out), str(t / "grill"), "--arm", "human", "--job", a.name, "--pages", str(out / "pages"),
                "--trace", str(t), "--max-q", str(a.max_q), "--swap-run", str(run)])

    before = json.loads((out / "draft.json").read_text(encoding="utf-8"))["lines"]
    after = json.loads((t / "grill" / "draft.swapped.json").read_text(encoding="utf-8"))["lines"]
    changes = json.loads((t / "grill" / "grill-human.json").read_text(encoding="utf-8")).get("changes") or []
    rows, changed = rows_for(before, after, house, changes)
    with open(t / "takeoff.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["section", "description", "quantity", "unit", "was", "answer"])
        w.writerows(rows)
    trace.event(t, "takeoff", 100, f"Take-off ready: {len(rows)} lines. {changed} changed and "
                f"{len(changes)} agreed in your answers, listed first", state="done")
    print(f"{a.name}: take-off ready in {t}")
    return 0


AGREED = "0 Agreed in clarifying questions"


def rows_for(before: list[dict], after: list[dict], house: dict, changes: list[dict]) -> tuple[list[list], int]:
    """The take-off rows: first every change the estimator agreed, word for word (so no answer is lost, even one no
    draft line uses), then the draft lines with "was" where an answer changed the quantity. Returns rows, changed."""
    old = {q.get("id"): q.get("value") for q in house.get("quantities") or []}
    rows = []
    for c in changes:
        try:
            v = float(c.get("value"))
        except (TypeError, ValueError):
            continue
        was = old.get(c.get("replaces"))
        was = _num(was) if isinstance(was, (int, float)) and _num(was) != _num(v) else ""
        rows.append([AGREED, str(c.get("what") or ""), _num(v), c.get("unit") or "item", was,
                     str(c.get("how") or "")[:120]])
    changed = 0
    for b, n in zip(before, after):
        was = _num(b.get("quantity")) if _num(b.get("quantity")) != _num(n.get("quantity")) else ""
        changed += was != ""
        rows.append([n.get("section") or "", n.get("description"), _num(n.get("quantity")), n.get("unit") or "item",
                     was, ""])
    return rows, changed


def _num(v):
    return round(v, 2) if isinstance(v, (int, float)) else (v if v is not None else 1)


if __name__ == "__main__":
    sys.exit(main())
