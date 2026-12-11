"""ADR 0028: symbol counts on services sheets (symbols/<ref>.json), from the legend, room by room.

A headless claude -p with the Read tool only runs in the page folder (overview and tiles), like the transcription.
Code checks that each room's counts add up to the totals and keeps both.

    python -m extract.symbols OUT_DIR --refs P335 P336 P337 [--model opus]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from extract.llm import first_json
from extract.transcribe import command

PROMPT = Path(__file__).with_name("prompts") / "symbols.v1.md"
SYMBOL_DPI = 300    # E15: at 150 dpi a 3 mm symbol is ~18 px and similar symbols get confused; F-007 electrical counts
                    # exact with the firm 9 of 20 at 150 dpi, 14 of 20 at 300. Sharp tiles in pages/<ref>/sym300/.


def sharp_folder(out: Path, ref: str, job_dir: Path | None) -> Path:
    """Tiles at SYMBOL_DPI for this sheet, rendered once; falls back to the normal tiles if the PDF is not found."""
    from extract import pages as P
    folder = out / "pages" / ref / f"sym{SYMBOL_DPI}"
    if (folder / "overview.png").exists():
        return folder
    listing = json.loads((out / P.LIST).read_text(encoding="utf-8"))
    entry = next((p for p in listing["pages"] if p["ref"] == ref), None)
    base = job_dir or Path(listing.get("job_dir") or "")
    for root in (base, out.parent / base):
        pdf = root / entry["file"] if entry else None
        if pdf and pdf.exists():
            P.render(pdf, entry["page"], folder, dpi=SYMBOL_DPI)
            return folder
    return out / "pages" / ref


def sums(obj: dict) -> dict[str, int]:
    tot: dict[str, int] = {}
    for r in obj.get("rooms") or []:
        for k, v in (r.get("counts") or {}).items() if isinstance(r, dict) else []:
            if isinstance(v, (int, float)):
                tot[k] = tot.get(k, 0) + int(v)
    return tot


def count_page(out: Path, ref: str, model: str, budget: float, timeout: float, job_dir: Path | None = None) -> dict:
    import shutil
    folder = sharp_folder(out, ref, job_dir)
    t0 = time.monotonic()
    p = subprocess.run(command(shutil.which("claude"), model, budget), cwd=folder,
                       input=PROMPT.read_text(encoding="utf-8"), capture_output=True, text=True, encoding="utf-8",
                       timeout=timeout)
    try:
        res = json.loads(p.stdout)
    except json.JSONDecodeError:
        res = {}
    obj = first_json(str(res.get("result") or "")) or {}
    room_sums = sums(obj)
    obj["_meta"] = {"ref": ref, "dpi": SYMBOL_DPI if folder.name.startswith("sym") else None, "cost_usd": res.get("total_cost_usd"), "seconds": round(time.monotonic() - t0),
                    "totals_differ": {k: [v, (obj.get("totals") or {}).get(k)] for k, v in room_sums.items()
                                      if (obj.get("totals") or {}).get(k) != v}}
    obj["totals"] = room_sums                                 # code's sums stand
    (out / "symbols").mkdir(exist_ok=True)
    (out / "symbols" / f"{ref}.json").write_text(json.dumps(obj, indent=1) + "\n", encoding="utf-8")
    return obj


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m extract.symbols", description=__doc__.split("\n")[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--refs", nargs="+", required=True)
    ap.add_argument("--model", default="opus")
    ap.add_argument("--budget", type=float, default=4.0)
    ap.add_argument("--timeout", type=float, default=1800)
    ap.add_argument("--job-dir", type=Path, help="the job's PDF folder, for the sharp tiles (default: pages.json)")
    a = ap.parse_args(argv)
    with ThreadPoolExecutor(max_workers=3) as ex:
        for o in ex.map(lambda r: count_page(a.out, r, a.model, a.budget, a.timeout, a.job_dir), a.refs):
            m = o["_meta"]
            print(f"{m['ref']}: {len(o.get('legend') or [])} legend symbols, totals {o['totals']}, "
                  f"${m['cost_usd'] or 0:.2f}, {m['seconds']} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
