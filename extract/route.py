"""The house route for one job, every step in order, with fixed page choices (ADR 0028, ADR 0030).

pages -> scrapbook -> transcribe -> specs -> symbols -> house -> draft (+ review). Each step is skipped when its
output is already there, so a stopped run picks up where it stopped. Page choices are rules, not hand-picked, so a
baseline is the same for every job:
- transcribe: drawing pages the scrapbook marks take-off "yes" or "maybe";
- symbols: up to 6 of those whose title or contents name electrical, lighting, power or small power.

    python -m extract.route JOB_PDF_DIR --out OUT_DIR --run RUN_DIR --job F-0xx
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

SERVICES = re.compile(r"\b(electric\w*|lighting|small power|power|sockets?)\b", re.I)


def transcribe_refs(entries: list[dict]) -> list[str]:
    return [e["ref"] for e in entries if e.get("drawing") and str(e.get("takeoff")).lower() in ("yes", "maybe")]


def symbol_refs(entries: list[dict], limit: int = 6) -> list[str]:
    keep = set(transcribe_refs(entries))
    return [e["ref"] for e in entries if e["ref"] in keep
            and SERVICES.search(f"{e.get('title') or ''} {e.get('shows') or ''}")][:limit]


def _step(args: list[str], log: Path) -> None:
    with open(log, "a", encoding="utf-8") as f:
        f.write(f"\n$ {' '.join(args)}\n")
        f.flush()
        p = subprocess.run([sys.executable, "-m", *args], stdout=f, stderr=subprocess.STDOUT,
                           cwd=Path(__file__).resolve().parents[1])
    if p.returncode:
        raise SystemExit(f"{args[0]} failed (exit {p.returncode}); see {log}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m extract.route", description=__doc__.split("\n")[0])
    ap.add_argument("job_dir", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--run", type=Path, required=True)
    ap.add_argument("--job", required=True)
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    log = a.out / "route.log"
    o, j = str(a.out), str(a.job_dir)
    if not (a.out / "pages.json").exists():
        _step(["extract.pages", j, "--out", o, "--render"], log)
    if not (a.out / "scrapbook.json").exists():
        _step(["extract.scrapbook", o, j], log)
    entries = json.loads((a.out / "scrapbook.json").read_text(encoding="utf-8"))["entries"]
    refs = transcribe_refs(entries)
    todo = [r for r in refs if not (a.out / "transcripts" / f"{r}.md").exists()]
    if todo:
        _step(["extract.transcribe", o, "--jobs", "3", "--refs", *todo], log)
    if not (a.out / "specs.json").exists():
        _step(["extract.specs", o, j], log)
    sym = [r for r in symbol_refs(entries) if not (a.out / "symbols" / f"{r}.json").exists()]
    if sym:
        _step(["extract.symbols", o, "--refs", *sym], log)
    if not (a.out / "house.json").exists():
        _step(["extract.house", o], log)
    _step(["extract.draft", o, "--run", str(a.run), "--job", a.job, "--review"], log)
    (a.run / a.job).mkdir(parents=True, exist_ok=True)
    (a.run / a.job / "draft.json").write_bytes((a.out / "draft.json").read_bytes())
    print(f"{a.job}: {len(refs)} sheets transcribed, {len(symbol_refs(entries))} symbol sheets; log {log}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
