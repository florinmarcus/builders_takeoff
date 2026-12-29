"""Scratch (W1.353): how each upper plan stands on the one below, on plans read before. Code only, no AI.

    python proto/w1232/storeys.py JOB.json OUT.json [--truth TRUTH.json]

JOB: {"plans": {name: {"pdf", "page", "scale", "box" as for stairs.py, "answers": build.py's answers.json, "stairs": stairs.py's run}}, "pairs": [[lower, upper], ...]};
"answers" and "stairs" may be left out. The walls are the outside walls held where both plans of a pair have "answers", else those the finders offer inside the box.
TRUTH: [{"lower", "upper", "shift": [x to the right, y down]}, ...], metres. All of them stay outside git.
Design: architecture/design/bim-reader-job.md, "Putting an upper plan in the ground plan's frame".
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import math
import sys
from functools import cache
from pathlib import Path

import pymupdf

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).parent), str(Path(__file__).resolve().parents[1] / "w1228")]
import stairs
from measure import displayed

from bim.bimmodel.storeys_laid import Drawn, lay
from bim.reader.candidates import Drawing, style_profile
from bim.reader.finders import FINDERS
from bim.reader.habits import REGISTRY, run_seam
from bim.reader.sheet_pixels import read_pixels
from bim.reader.sheet_vectors import read_vectors

WRONG_M = 0.05                # a move further than this from the truth, at a corner, is wrong
MM = 25.4 / 72


def offered(plan: dict) -> list:
    """The two faces of each wall the finders offer inside the plan's box, metres, y up."""
    pdf, n, k = Path(plan["pdf"]), plan.get("page", 0), plan["scale"] / 1000
    page = pymupdf.open(pdf)[n]
    show, vec = displayed(page), read_vectors(pdf, n)
    d = Drawing(vec, plan["scale"], style_profile(vec, plan["scale"]), read_pixels(pdf, n))
    d, _, _ = run_seam("A", d, d, REGISTRY)
    found = [c for f in FINDERS for c in f.find(d)]
    for seam in "BC":
        d, found, _ = run_seam(seam, d, found, REGISTRY)
    x0, y0, x1, y1 = (f * s * MM for f, s in zip(plan["box"], (page.rect.width, page.rect.height) * 2, strict=True))
    walls = [[[show(p) for p in f] for f in (c.face_a, c.face_b)] for c in found]
    return [tuple(tuple((p[0] * k, -p[1] * k) for p in f) for f in w) for w in walls if all(x0 <= p[0] <= x1 and y0 <= p[1] <= y1 for f in w for p in f)]


def held(plan: dict) -> list:
    return [tuple(tuple(map(tuple, w[f])) for f in ("face_a", "face_b")) for w in json.loads(Path(plan["answers"]).read_text())["walls"].values() if w["external"]]


def treads(plan: dict) -> list:
    """The treads of each stair the saved looks give."""
    if "stairs" not in plan:
        return []
    with contextlib.redirect_stdout(io.StringIO()):
        return [f.stair.treads for f in stairs.measure(plan, Path(plan["stairs"])) if f.is_stair and f.stair]


def main(job: dict, truth: list[dict]) -> list[dict]:
    plans = job["plans"]
    lines, steps, walls = cache(lambda n: stairs.read(plans[n])[0]), cache(lambda n: treads(plans[n])), cache(lambda n: offered(plans[n]))
    known = {(t["lower"], t["upper"]): (t["shift"][0], -t["shift"][1]) for t in truth}
    out = []
    for low, up in job["pairs"]:
        both = all("answers" in plans[n] for n in (low, up))
        got = lay(*(Drawn(held(plans[n]) if both else walls(n), lines(n), steps(n)) for n in (up, low)))
        row = {"lower": low, "upper": up, "walls": "held" if both else "as drawn", "stairs": all("stairs" in plans[n] for n in (low, up)), "shift": got.shift and [got.shift[0], -got.shift[1]],
               "share": round(got.share, 3), "next": round(got.next_share, 3), "by": got.by, "why": got.why, "lines_drawn_again": len(got.lines)}
        if (low, up) in known and got.shift:
            row["off_mm"] = round(math.dist(got.shift, known[low, up]) * 1000)
            row["right"] = row["off_mm"] <= WRONG_M * 1000
        out.append(row)
        print(low, up, "sure" if got.shift else "asked", {True: "right", False: "WRONG"}.get(row.get("right"), ""), f"{row.get('off_mm', '')}", got.by or got.why, f"{got.share:.0%} {got.next_share:.0%}", flush=True)
    print(f"{len(out)} pairs, {sum(x['shift'] is not None for x in out)} sure, {sum(x.get('right', False) for x in out)} right, {sum(x.get('right') is False for x in out)} wrong")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("job", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--truth", type=Path)
    a = ap.parse_args()
    a.out.write_text(json.dumps(main(json.loads(a.job.read_text()), json.loads(a.truth.read_text()) if a.truth else []), indent=1))
