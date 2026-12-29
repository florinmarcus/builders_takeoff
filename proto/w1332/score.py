"""Scratch (W1.332): the marks of a run of heights.py, against a sealed list made by eye (design: architecture/design/heights.md, "Tests").

    python proto/w1332/score.py TRUTH.json JOB=RUN_DIR ... [--show]

Prints counts only; `--show` adds the rooms that miss, by name, for our own eyes. Marks: a) 85% of the rooms the sheets give a height for,
within 25 mm; b) none wrong without a question; c) none given where the sheets print none; d) at most 3 questions a house.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

NEAR_MM = 25.0                # a mark as wrong as this or more is wrong
MM = 25.4 / 72
GIVES = ("printed", "worked out")


def plain(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def pair(truth: Sequence[dict], rooms: Sequence[dict], page_mm: tuple[float, float]) -> dict[int, str]:
    """Each room of the list to the run's room of the same name, the nearest pairs first; {place in the list: RM id}."""
    ways = []
    for n, t in enumerate(truth):
        at = [p / 100 * size for p, size in zip(t["at_percent"], page_mm, strict=True)]
        for r in rooms:
            a, b = plain(t["room"]), plain(r["name"])
            if a and b and (a == b or a in b or b in a):
                ways.append((a != b, sum((p - q) ** 2 for p, q in zip(at, r["at"], strict=True)), n, r["id"]))
    out: dict[int, str] = {}
    for _, _, n, i in sorted(ways):
        if n not in out and i not in out.values():
            out[n] = i
    return out


def verdict(t: dict, said: str, metres: float | None) -> str:
    """One room: `said` is "height", "assumed" (and asked), "sloping", "asked" or "nothing"."""
    slopes = t["ceiling"] in ("sloping", "stepped")
    if t["how"] in GIVES and not slopes and t["mm"] is not None:
        if said == "height":
            return "a: given" if abs(metres * 1000 - t["mm"]) <= NEAR_MM else "b: WRONG"
        if said == "assumed":
            return "a: not given, assumed and asked, " + ("right" if abs(metres * 1000 - t["mm"]) <= NEAR_MM else "wrong")
        return f"a: not given, {said}"
    if slopes:
        return "b: WRONG, one number for a slope or a step" if said == "height" else f"slope or step: {said}"
    if said == "assumed":
        return f"c: assumed and asked, for {t['how']}"
    return f"c: NUMBER for {t['how']}" if said == "height" else f"c: no number, {t['how']}"


def score(truth: dict, listed: dict, done: dict, page_mm: dict[str, tuple[float, float]]) -> tuple[Counter, list[tuple]]:
    counts, rows = Counter(), []
    if len(truth["storeys"]) != len(done["storeys"]):
        raise SystemExit("the list and the run do not have the same storeys")
    for t, settled, handed in zip(truth["storeys"], done["settled"], done["storeys"], strict=True):
        rooms = listed["rooms"][settled["storey"]]
        height = {i: h["metres"] for h in settled["heights"] for i in h["rooms"]}
        guess = {i: h["metres"] for h in settled["assumed"] for i in h["rooms"]}
        asked = {i for q in settled["asked"] for i in q["rooms"]}
        whole = next((x["number"] for x in handed["by_eye"] if "rooms" not in x), None)
        if whole:                                     # the list lays it over every space, also those with no ceiling
            counts["c: NUMBER for a space with no ceiling"] += len(settled["no_ceiling"])
        ids = pair(t["rooms"], rooms, page_mm[settled["storey"]])
        for n, x in enumerate(t["rooms"]):
            i = ids.get(n)
            m = height.get(i, whole if i is None else None)
            said = "height" if m else "assumed" if i in guess else "sloping" if i in settled["sloping"] else "asked" if i in asked else "nothing"
            v = verdict(x, said, m or guess.get(i))
            counts[v] += 1
            rows.append((settled["storey"], x["room"], i, v, x["mm"], m, x.get("cut_by_section"), x.get("sheets_disagree")))
    return counts, rows


if __name__ == "__main__":
    import pymupdf  # only a run needs it; the marks do not
    ap = argparse.ArgumentParser()
    ap.add_argument("truth", type=Path)
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--show", action="store_true")
    a = ap.parse_args()
    sealed = json.loads(a.truth.read_text())
    for job, run in (x.split("=", 1) for x in a.runs):
        sizes = {}
        for s in json.loads((Path(run) / "config.json").read_text())["storeys"]:
            r = pymupdf.open(s["plan"])[s["page"] - 1].rect
            sizes[s["name"]] = (r.width * MM, r.height * MM)
        out = json.loads((Path(run) / "heights.json").read_text())
        c, rows = score(sealed[job], json.loads((Path(run) / "listed.json").read_text()), out, sizes)
        can = sum(n for k, n in c.items() if k.startswith("a:")) + c["b: WRONG"]
        print(f"{job}: a) {c['a: given']} of {can} = {100 * c['a: given'] / max(1, can):.1f}% sure, {c['a: not given, assumed and asked, right']} more right but asked; b) {sum(n for k, n in c.items() if k.startswith('b:'))} wrong; "
              f"c) {sum(n for k, n in c.items() if 'NUMBER' in k)} given a number not on the sheets; d) {len(out['questions'])} questions")
        for k, n in sorted(c.items()):
            print(f"    {n:3d} {k}")
        for r in rows if a.show else []:
            if r[3] != "a: given":
                print("       ", *r, sep=" | ")
