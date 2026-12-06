"""P121 check B: is a board layer drawn on every wall it belongs on, or only on some?

Code draws the layer in red over the wall layers in grey (`vectors.overlay`); one headless claude -p with the Read tool
looks at that picture (with a labelled grid) only and answers full, partial or unsure, and names the missing walls by
grid cell. Run it on a plan that check A flagged (vector and house more than vectors.GAP_FLAG apart).

Partial is room by room (Florin, 2026-12-06): the board layer is measured where it is drawn; each missing space
becomes a question for the estimator with the wall run code measures there from the wall layers ("C4-D4: 9.6 m of
wall line, no board drawn: lined?"). A wall line run counts every leaf and face, so it is the size of the question,
not a quantity.

    python -m extract.layercheck PDF --board LAYER [--board ...] --wall LAYER [--wall ...] --out DIR [--model opus]
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

from extract.llm import first_json
from extract.transcribe import command
from extract.vectors import overlay, run_in_cells, scale_of, segments_by_layer

PROMPT = Path(__file__).with_name("prompts") / "layercheck.v2.md"
VERDICTS = ("full", "partial", "unsure")


def questions(pdf: Path, page: int, walls: list[str], grid: dict, obj: dict) -> list[dict]:
    """Each missing space from the look, with the wall line run code finds in its cells (none if no scale)."""
    items = [m for m in obj.get("missing") or [] if isinstance(m, dict)]
    if not items:
        return []
    segs, texts = segments_by_layer(pdf, page)
    scale, _ = scale_of(texts)
    w = [s for l in walls for s in segs.get(l, [])]
    out = []
    for m in items:
        cells = [str(c) for c in m.get("cells") or []]
        run = run_in_cells(w, grid, cells, scale) if scale else None
        out.append({"cells": cells, "what": m.get("what") or "", "maybe": m.get("maybe") or "", "wall_line_m": run,
                    "question": f"{'-'.join(cells) or '?'}: {m.get('what') or 'walls'}, "
                                f"{run if run is not None else '?'} m of wall line, no board drawn: lined?"})
    return out


def check(pdf: Path, page: int, board: list[str], walls: list[str], out: Path, model: str = "opus",
          budget: float = 1.0, timeout: float = 600) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    pic = overlay(pdf, page, board, walls, out / "overlay.png")
    res = {"file": pdf.name, "page": page, "board": board, "walls": walls, "prompt": PROMPT.name, **pic}
    if not pic["png"]:
        return {**res, "verdict": "unsure", "reason": "no lines on these layers"}
    prompt = PROMPT.read_text(encoding="utf-8").replace("{layer}", " + ".join(board))
    t0 = time.monotonic()
    try:
        p = subprocess.run(command(shutil.which("claude"), model, budget), cwd=out, input=prompt,
                           capture_output=True, text=True, encoding="utf-8", timeout=timeout)
        o = json.loads(p.stdout)
        answer = str(o.get("result") or "")
        if o.get("is_error"):                    # a usage limit or API error is said, not hidden as 'unsure'
            res["error"] = answer or str(o.get("api_error") or "error")
            answer = ""
    except (subprocess.TimeoutExpired, json.JSONDecodeError) as e:
        answer, res["error"] = "", type(e).__name__
    obj = first_json(answer) or {}
    verdict = obj.get("verdict") if obj.get("verdict") in VERDICTS else "unsure"
    res.update(verdict=verdict, red_on=obj.get("red_on"), missing=questions(pdf, page, walls, pic["grid"], obj),
               reason=obj.get("reason") or res.get("error") or ("no json in the answer" if answer else "no answer"),
               seconds=round(time.monotonic() - t0))
    (out / "layercheck.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m extract.layercheck", description=__doc__.split("\n")[0])
    ap.add_argument("pdf", type=Path)
    ap.add_argument("--page", type=int, default=1)
    ap.add_argument("--board", action="append", required=True)
    ap.add_argument("--wall", action="append", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--model", default="opus")
    a = ap.parse_args(argv)
    r = check(a.pdf, a.page, a.board, a.wall, a.out, a.model)
    print(json.dumps({k: r[k] for k in ("verdict", "red_on", "missing", "reason")}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
