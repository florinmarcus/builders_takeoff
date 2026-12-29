"""Scratch (W1.330): one reading of a roof against its sealed hand measure, by the brief's marks. First written before a seal was opened; mended after
they were open (how the scale is read, and which slope is set beside which; the marks unchanged): architecture/results/roofs.md.

    python proto/w1330/score.py READ.json SEALED.json

READ.json is what `roof.py read` wrote; SEALED.json is {scale "1:50", slopes: [{id, corners_mm, plan_m2, pitch_deg, true_m2}], totals: {slope_true_m2, ridge_m, ...}}.
a) whole true slope area within 10%. b) every slope more than 10% out, or pitch more than 2 degrees out, carries a question: how many do not.
c) ridge, hip, valley, eaves and verge each within 10%. d) questions beside those on pitch: 2 at most.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from bim.bimmodel import geometry as g  # noqa: E402

KINDS = ("ridge", "hip", "valley", "eaves", "verge")
NOTHING_M = 0.5               # a kind the truth has none of: this much is still none


def off(got: float | None, true: float) -> float | None:
    return None if got is None else (got - true) / true if true else 0.0 if got <= NOTHING_M else 1.0


def pairs(read: dict, truth: dict) -> list[tuple[str, dict | None]]:
    """Each true slope with the slope read that fits it best (shared area over the area of both), when that covers more than half of it. A dormer's
    slope lies over the main one, which covers it too: so the best fit, not the most cover."""
    k = int(re.search(r"1:(\d+)", str(truth["scale"])).group(1)) / 1000
    slopes = {n: [tuple(c) for c in p["corners"]] for n, p in read["parts"].items() if p["kind"] == "slope"}
    out = []
    for t in truth["slopes"]:
        ring = [(x * k, -y * k) for x, y in t["corners_mm"]]
        whole = g.shoelace_area(ring)
        shared = {n: g.shared_area([ring], [c]) for n, c in slopes.items()}
        fits = [(s / (whole + g.shoelace_area(slopes[n]) - s), n) for n, s in shared.items() if s > whole / 2]
        out.append((max(fits, default=(0.0, ""))[1], t))
    return out


def score(read: dict, truth: dict) -> dict:
    totals = read["totals"]
    doubted = totals is None or any("shape" in cause or "outline" in cause for cause, _ in read["questions"].values())
    silent, rows = [], []
    for name, t in pairs(read, truth):
        p = read["parts"].get(name)
        area = off(p and p["true_m2"], t["true_m2"])
        turn = None if not p or p["pitch"]["number"] is None or t["pitch_deg"] is None else p["pitch"]["number"] - t["pitch_deg"]
        wrong = area is None or abs(area) > 0.10 or (turn is not None and abs(turn) > 2)
        asked = doubted or bool(p and p["pitch"]["question"])
        rows.append([t["id"], name, area, turn, asked])
        if wrong and not asked:
            silent.append(t["id"])
    lengths = {k: off(totals and totals["sides"][k]["number"], truth["totals"][f"{k}_m"]) for k in KINDS}
    whole = off(totals and totals["slope"]["number"], truth["totals"]["slope_true_m2"])
    beside = [cause for cause, _ in read["questions"].values() if "pitch" not in cause or "dormers" in cause]
    return {"a_area_off": whole, "a": whole is not None and abs(whole) <= 0.10, "b_silent": silent, "b": not silent,
            "c_off": lengths, "c": all(v is not None and abs(v) <= 0.10 for v in lengths.values()),
            "d_questions": len(beside), "d": len(beside) <= 2, "pitch_questions": len(read["questions"]) - len(beside), "slopes": rows}


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    print(json.dumps(score(*(json.loads(Path(p).read_text()) for p in sys.argv[1:])), indent=1))
