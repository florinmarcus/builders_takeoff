"""Scratch (W1.268): the walls one reading holds against a frozen count of the same floor. Measures; changes nothing.

    python proto/w1268/score.py RUN_DIR COUNT.json [OUTSIDE_M]

Rules: requirements/briefs/W1.268.md. Both sides become the same thing, straight centre lines with a thickness, and one
function (`lay`) measures both. OUTSIDE_M is a calibrated centre line length; without it the count's own is the truth.
Writes walls_score.json in the run folder.
"""
from __future__ import annotations

import json
import math
import sys
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

STEP = 0.02                     # a wall is looked at every 20 mm
NEAR, TURN = 0.3, 15.0          # beside each other: within 0.3 m and 15 degrees
ASKED_NEAR = 1.0                # a missed length this close to a place asked about is "asked"


@dataclass(frozen=True)
class Wall:
    id: str
    outside: bool
    a: tuple[float, float]      # metres, y down
    b: tuple[float, float]
    thick: float
    length: float | None = None  # an edge of a counted outer line: its length, the printed one if there is one


@dataclass(frozen=True)
class Bit:
    """A short length of a wall that counts, at its middle point."""
    wall: Wall
    at: tuple[float, float]
    size: float


def off(p, w: Wall) -> tuple[float, float]:
    """How far p lies from the wall's centre line sideways, and how far past its ends (0 between them)."""
    long = math.dist(w.a, w.b)
    ux, uy = (w.b[0] - w.a[0]) / long, (w.b[1] - w.a[1]) / long
    dx, dy = p[0] - w.a[0], p[1] - w.a[1]
    t = dx * ux + dy * uy
    return abs(dx * uy - dy * ux), max(0.0, -t, t - long)


def lean(v: Wall, w: Wall) -> float:
    """The angle between two walls, 0 to 90 degrees."""
    d = [math.degrees(math.atan2(x.b[1] - x.a[1], x.b[0] - x.a[0])) for x in (v, w)]
    return abs((d[0] - d[1] + 90) % 180 - 90)


def points(w: Wall) -> list[tuple[float, float]]:
    n = max(1, round(math.dist(w.a, w.b) / STEP))
    return [(w.a[0] + (w.b[0] - w.a[0]) * (i + 0.5) / n, w.a[1] + (w.b[1] - w.a[1]) * (i + 0.5) / n) for i in range(n)]


def corner_left(w: Wall, x: Wall) -> float:
    """How far w may still run into the body of x, already laid. Where two walls of one kind meet, the corner counts as one
    thickness in all, whether one runs through it, or both stop at each other's centre line (as the reader holds them)."""
    if w.outside != x.outside or lean(w, x) < 45:
        return 0.0
    into = sum(side <= w.thick / 2 and past <= x.thick for side, past in (off(p, w) for p in points(x))) * STEP
    return x.thick * max(0.0, 1 - into / w.thick) if w.thick else 0.0


def lay(walls: list[Wall]) -> list[Bit]:
    """No length twice: outside first, longest first; what lies in the body of a wall already laid does not count, but for
    its share of a corner. An edge of a counted line round the building is whole: its corners are taken off already."""
    done, bits = [], []
    for w in sorted((w for w in walls if math.dist(w.a, w.b) > 0), key=lambda w: (not w.outside, -math.dist(w.a, w.b))):
        at = points(w)
        mid = ((w.a[0] + w.b[0]) / 2, (w.a[1] + w.b[1]) / 2)
        left = {id(x): corner_left(w, x) for x in done} if w.length is None else {}

        def twice(p, x, left=left, mid=mid):
            side, past = off(p, x)
            if side > x.thick / 2 or past > 0:
                return False
            deep = x.thick / 2 + (side if across(p, x) * across(mid, x) < 0 else -side)
            return deep > left[id(x)] or off(mid, x)[0] <= x.thick / 2
        for p in at:
            if w.length is not None or not any(twice(p, x) for x in done):
                bits.append(Bit(w, p, (w.length if w.length is not None else math.dist(w.a, w.b)) / len(at)))
        done.append(w)
    return bits


def across(p, w: Wall) -> float:
    """On which side of w's line p lies: the sign."""
    return (p[0] - w.a[0]) * (w.b[1] - w.a[1]) - (p[1] - w.a[1]) * (w.b[0] - w.a[0])


def total(bits, outside: bool) -> float:
    return sum(b.size for b in bits if b.wall.outside == outside)


def beside(bit: Bit, walls: list[Wall]) -> Wall | None:
    """The nearest wall beside this bit, or None."""
    near = [(max(off(bit.at, w)), w) for w in walls if math.dist(w.a, w.b) > 0 and lean(w, bit.wall) <= TURN]
    far, w = min(near, key=lambda x: x[0], default=(math.inf, None))
    return w if far <= NEAR else None


def ring_walls(corners, printed, thick: float, name: str, court: bool = False) -> list[Wall]:
    """A line round a building, as the centre lines of its walls: moved in by half a thickness (out, round a courtyard),
    each edge shorter by what its two corners take."""
    n = len(corners)
    area = sum(corners[i][0] * corners[(i + 1) % n][1] - corners[(i + 1) % n][0] * corners[i][1] for i in range(n))
    way = (1 if area > 0 else -1) * (-1 if court else 1)
    side = [(corners[(i + 1) % n][0] - corners[i][0], corners[(i + 1) % n][1] - corners[i][1]) for i in range(n)]

    def takes(i):                # what the corner at the start of edge i takes from each of its two edges
        (ax, ay), (bx, by) = side[i - 1], side[i]
        turn = math.atan2(ax * by - ay * bx, ax * bx + ay * by) * way
        return thick / 2 * math.tan(max(-1.4, min(1.4, turn / 2)))
    walls = []
    for i in range(n):
        long = math.hypot(*side[i])
        if long == 0:
            continue
        ux, uy = side[i][0] / long, side[i][1] / long
        nx, ny = -uy * way * thick / 2, ux * way * thick / 2
        a, b = corners[i], corners[(i + 1) % n]
        s, e = takes(i), takes((i + 1) % n)
        given = printed[i] / 1000 if printed and printed[i] else long
        walls.append(Wall(f"{name}.{i + 1}", True, (a[0] + nx + ux * s, a[1] + ny + uy * s),
                          (b[0] + nx - ux * e, b[1] + ny - uy * e), thick, max(0.0, given - s - e)))
    return walls


def counted(count: dict, scale: int) -> list[Wall]:
    k = scale / 10_000           # 0.1 mm of paper to metres
    walls = []
    for i, o in enumerate(count["outlines"]):
        walls += ring_walls([(x * k, y * k) for x, y in o["corners"]], o.get("printed_mm"), (o["thickness_mm"] or 0) / 1000,
                            f"O{i + 1}", "courtyard" in o["what"])
    for w in count["inside"]:
        pts = [(x * k, y * k) for x, y in w["points"]]
        walls += [Wall(w["id"], False, a, b, (w["thickness_mm"] or 0) / 1000) for a, b in pairwise(pts)]
    return walls


def held(answers: dict) -> list[Wall]:
    return [Wall(i, w["external"], (w["axis"][0][0], -w["axis"][0][1]), (w["axis"][1][0], -w["axis"][1][1]), w["thickness_m"])
            for i, w in answers["walls"].items()]


def _of_faces(name, outside, fa, fb, k) -> Wall:
    """Two faces [x1,y1,x2,y2] or [[x,y],[x,y]] as one centre line."""
    (a, b), (c, d) = [((f[0], f[1]), (f[2], f[3])) if len(f) == 4 else (tuple(f[0]), tuple(f[1])) for f in (fa, fb)]
    if math.dist(a, c) + math.dist(b, d) > math.dist(a, d) + math.dist(b, c):
        c, d = d, c
    return Wall(name, outside, ((a[0] + c[0]) / 2 * k, (a[1] + c[1]) / 2 * k), ((b[0] + d[0]) / 2 * k, (b[1] + d[1]) / 2 * k), 0.1)


def compare(ours: list[Wall], truth: list[Wall], offered=(), refused=(), asked=()) -> dict:
    """`offered`: strips and traces of the reading; `refused`: strips the AI called no wall; `asked`: places asked about."""
    a, t = lay(ours), lay(truth)
    out = {}
    for name, kind in (("outside", True), ("inside", False)):
        same, other = [w for w in ours if w.outside == kind], [w for w in ours if w.outside != kind]
        row = {"ours_m": total(a, kind), "count_m": total(t, kind), "found_m": 0.0, "missed_asked_m": 0.0,
               "causes": dict.fromkeys(("held as the other kind", "called no wall", "offered, not held", "nothing there"), 0.0),
               "missed_at": {}}
        for b in (b for b in t if b.wall.outside == kind):
            if beside(b, same):
                row["found_m"] += b.size
                continue
            why = ("held as the other kind" if beside(b, other) else "called no wall" if beside(b, refused) else
                   "offered, not held" if beside(b, offered) else "nothing there")
            row["causes"][why] += b.size
            row["missed_asked_m"] += b.size * any(math.dist(b.at, p) <= ASKED_NEAR for p in asked)
            row["missed_at"][b.wall.id] = row["missed_at"].get(b.wall.id, 0) + b.size
        row["missed_m"] = sum(row["causes"].values())
        mates = [w for w in truth if w.outside == kind]
        extra = {}
        for b in (b for b in a if b.wall.outside == kind):
            if not beside(b, mates):
                extra[b.wall.id] = extra.get(b.wall.id, 0) + b.size
        row["extra_m"], row["extra_at"] = sum(extra.values()), extra
        out[name] = row
    return out


def score(run: Path, count: dict, outside_m: float | None) -> dict:
    answers, found = (json.loads((run / f).read_text()) for f in ("answers.json", "found.json"))
    trace = json.loads((run / "trace.json").read_text())
    mm = found["scale"] / 1000
    strips = [_of_faces(s["id"], True, s["face_a"], s["face_b"], mm) for s in found["strips"]]
    no = {i for i, word in trace["H"].items() if word == "not a wall"}
    traces = [_of_faces(w["id"], True, w["face_a"], w["face_b"], mm / 10) for w in trace["walls"]]
    named = {e for q in answers["questions"] for e in q["elements"]}
    ends = [(p[0], -p[1]) for g in answers["gaps"] if g["id"] in named for p in (g["start"], g["end"]) if p]
    ours = held(answers)
    got = compare(ours, counted(count, found["scale"]), [s for s in strips if s.id not in no] + traces,
                  [s for s in strips if s.id in no], ends)
    things = [Wall(f"{x['what']} {i}", True, *[(p[0] * mm / 10, p[1] * mm / 10) for p in pair], 0.1)
              for i, x in enumerate(count["not_walls"]) for pair in pairwise(x["points"])]
    for name, row in got.items():
        row["truth_m"] = outside_m if name == "outside" and outside_m else row["count_m"]
        row["off"] = row["ours_m"] / row["truth_m"] - 1 if row["truth_m"] else None
        lies = {}
        for b in lay(ours):
            if b.wall.id in row["extra_at"] and (x := beside(b, things)):
                lies[x.id.rsplit(" ", 1)[0]] = lies.get(x.id.rsplit(" ", 1)[0], 0) + b.size
        row["extra_on"] = lies
        row["extra_asked_m"] = sum(v for i, v in row["extra_at"].items() if i in named)
    got["closed"] = answers["outside"]["closed"]
    return got


if __name__ == "__main__":
    run = Path(sys.argv[1])
    got = score(run, json.loads(Path(sys.argv[2]).read_text()), float(sys.argv[3]) if len(sys.argv) > 3 else None)
    (run / "walls_score.json").write_text(json.dumps(got, indent=1))
    print({k: {x: round(v[x], 2) for x in ("ours_m", "truth_m", "off", "found_m", "missed_m", "extra_m") if v[x] is not None}
           if isinstance(v, dict) else v for k, v in got.items()})
