"""P121 check B: is a board layer drawn on every wall it belongs on, or only on some?

Code draws the layer in red over the wall layers in grey (`vectors.overlay`); one headless claude -p with the Read tool
looks at that picture only and answers full, partial or unsure. Run it on a plan that check A flagged (vector and
house more than vectors.GAP_FLAG apart). A partial layer is not measured as the whole; the house value stands and the
gap goes to the questions.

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
from extract.vectors import overlay

PROMPT = Path(__file__).with_name("prompts") / "layercheck.v1.md"
VERDICTS = ("full", "partial", "unsure")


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
    res.update(verdict=verdict, red_on=obj.get("red_on"), missing=obj.get("missing") or [],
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
