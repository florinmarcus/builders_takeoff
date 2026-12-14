"""The house route for one job, every step in order, with fixed page choices (ADR 0028, ADR 0030).

pages -> scrapbook -> transcribe -> specs (+ spec documents read whole, W1.45) -> symbols -> room sizes -> house -> draft (+ review). Each step is skipped when its
output is already there, so a stopped run picks up where it stopped. Page choices are rules, not hand-picked, so a
baseline is the same for every job:
- transcribe: drawing pages the scrapbook marks take-off "yes" or "maybe";
- specs: the text pages marked "yes" or "maybe", then every other page of a spec document (E58, extract.keyset_specs
  --digest-only): no model call when there is none, so a key set built on this scan reads every spec page;
- symbols: up to 6 of those whose title or contents name electrical, lighting, power or small power;
- room sizes: those of kind plan (ADR 0044: scaled sizes of walled rooms, used only where nothing is printed).

While it runs, OUT/progress.json says which step is running and how many sheets are done (extract/progress.py).

    python -m extract.route JOB_PDF_DIR --out OUT_DIR --run RUN_DIR --job F-0xx
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

from extract import progress

SERVICES = re.compile(r"\b(electric\w*|lighting|small power|power|sockets?)\b", re.I)
POLL_S = 5
TRANSCRIBE_JOBS = 12        # sessions at once: 12 concurrent sessions finished in 76 s, no errors (was 3)


def transcribe_refs(entries: list[dict]) -> list[str]:
    return [e["ref"] for e in entries if e.get("drawing") and str(e.get("takeoff")).lower() in ("yes", "maybe")]


def symbol_refs(entries: list[dict], limit: int = 6) -> list[str]:
    keep = set(transcribe_refs(entries))
    return [e["ref"] for e in entries if e["ref"] in keep
            and SERVICES.search(f"{e.get('title') or ''} {e.get('shows') or ''}")][:limit]


def spec_pages_unsent(out: Path) -> bool:
    from extract.keyset_specs import unsent_pages
    return bool(unsent_pages(out))


def _step(name: str, args: list[str], log: Path, out: Path, job: str, total: int | None = None) -> None:
    progress.update(out, job, name, "running", total)
    t0 = time.monotonic()
    with open(log, "a", encoding="utf-8") as f:
        f.write(f"\n$ {' '.join(args)}\n# start {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.flush()
        p = subprocess.Popen([sys.executable, "-m", *args], stdout=f, stderr=subprocess.STDOUT,
                             cwd=Path(__file__).resolve().parents[1])
        while True:
            try:
                p.wait(timeout=POLL_S)
                break
            except subprocess.TimeoutExpired:
                progress.update(out, job)          # live counts while the step runs
        f.write(f"# end {name}: exit {p.returncode}, {time.monotonic() - t0:.0f} s\n")
    progress.update(out, job, name, "failed" if p.returncode else "done")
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
    progress.update(a.out, a.job)
    if not (a.out / "pages.json").exists():
        _step("pages", ["extract.pages", j, "--out", o, "--render"], log, a.out, a.job)
    else:
        progress.update(a.out, a.job, "pages", "done")
    if not (a.out / "scrapbook.json").exists():
        _step("scrapbook", ["extract.scrapbook", o, j], log, a.out, a.job)
    else:
        progress.update(a.out, a.job, "scrapbook", "done")
    entries = json.loads((a.out / "scrapbook.json").read_text(encoding="utf-8"))["entries"]
    refs = transcribe_refs(entries)
    todo = [r for r in refs if not progress.is_done(a.out / "transcripts" / f"{r}.md")]   # failed or empty: again
    if todo:
        _step("transcribe", ["extract.transcribe", o, "--jobs", str(TRANSCRIBE_JOBS), "--refs", *todo], log, a.out, a.job,
              total=len(refs))
    else:
        progress.update(a.out, a.job, "transcribe", "done", total=len(refs))
    if not (a.out / "specs.json").exists():
        _step("specs", ["extract.specs", o, j], log, a.out, a.job)
    else:
        progress.update(a.out, a.job, "specs", "done")
    if spec_pages_unsent(a.out):          # W1.45: spec documents read whole, before any key set (E58)
        _step("specs", ["extract.keyset_specs", o, j, "--job", a.job, "--digest-only"], log, a.out, a.job)
    sym = [r for r in symbol_refs(entries) if not (a.out / "symbols" / f"{r}.json").exists()]
    if sym:
        _step("symbols", ["extract.symbols", o, "--job-dir", j, "--refs", *sym], log, a.out, a.job)
    else:
        progress.update(a.out, a.job, "symbols", "done")
    plans = [e["ref"] for e in entries if e["ref"] in set(refs) and e.get("kind") == "plan"]
    rs = [r for r in plans if not (a.out / "roomsizes" / f"{r}.json").exists()]
    if rs:
        _step("roomsizes", ["extract.roomsize", o, "--refs", *rs], log, a.out, a.job)
    else:
        progress.update(a.out, a.job, "roomsizes", "done")
    fp = [r for r in plans if not (a.out / "footprints" / f"{r}.json").exists()]
    if fp:
        _step("footprints", ["extract.footprint", o, "--refs", *fp], log, a.out, a.job)
    else:
        progress.update(a.out, a.job, "footprints", "done")
    if not (a.out / "house.json").exists():
        _step("house", ["extract.house", o], log, a.out, a.job)
    else:
        progress.update(a.out, a.job, "house", "done")
    _step("draft", ["extract.draft", o, "--run", str(a.run), "--job", a.job, "--review"], log, a.out, a.job)
    (a.run / a.job).mkdir(parents=True, exist_ok=True)
    (a.run / a.job / "draft.json").write_bytes((a.out / "draft.json").read_bytes())
    print(f"{a.job}: {len(refs)} sheets transcribed, {len(symbol_refs(entries))} symbol sheets; log {log}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
