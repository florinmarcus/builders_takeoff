"""Floors drawn at random: a room, and in and round it walls that lie beside, on and across each other, doubled, slanted or very short. Invented, the same
for the same number; from SWAPPED on, each wall's two faces change places; from BOXED on, solid pieces are boxed
beside them, many on one drawn line alone. What stops a reading, and where the
spaces and the walls do not add up, is counted (W1.553, W1.563): `uv run --group bim python -m tests.random_floors FIRST COUNT`."""
from __future__ import annotations

import collections
import contextlib
import importlib.util
import io
import json
import math
import random
import signal
import sys
import tempfile
import traceback
from pathlib import Path
from types import SimpleNamespace

from bim.bimmodel import geometry as g
from bim.bimmodel import regions
from tests import test_rooms_step as room

KINDS = ("any", "short", "short", "beside", "beside", "doubled", "doubled", "slant", "slant_beside", "through")
SWAPPED, BOXED = 100_000, 200_000
LONGEST_M = 8                                                         # no wall drawn here is over 6 m, and a corner adds a little
LATE_S = 15                                                           # a floor is read in a fifth of a second


class Late(Exception):
    pass


def wall(r: random.Random, others: list) -> tuple:
    """One more wall by its two faces, metres; `others`: those it may lie beside or on."""
    def size(lo, hi):
        return r.choice([round(r.uniform(lo, hi), 1), round(r.uniform(lo, hi), 2), r.uniform(lo, hi)])
    kind, thick = r.choice(KINDS), r.choice([0.05, 0.1, 0.1, 0.15, 0.3, r.uniform(0.05, 0.3)])
    n = r.choice([0.01, 0.02, 0.03, 0.05, 0.08, 0.1, 0.2]) if kind == "short" else size(0.3, 4.5)
    p, turn = (size(-0.3, 5.3), size(-0.3, 4.3)), r.choice([0, 90, 180, 270])
    if kind in ("slant", "slant_beside"):
        turn += r.choice([0.5, 1, 1.9, 2.1, 5, 30, 45, r.uniform(0, 90)])
    if kind in ("beside", "doubled", "slant_beside"):
        (a, b), _ = r.choice(others)
        u = math.atan2(b[1] - a[1], b[0] - a[0])
        if math.dist(a, b) > 0:
            if kind != "slant_beside":
                turn = math.degrees(u) + r.choice([0, 180])
            s = r.choice([0, 0.02, -0.02, 0.05, size(0, 1)])
            off = r.choice([0, 0, 0.01, 0.05, -0.05, 0.1, thick, -thick]) if kind != "beside" else size(-0.6, 0.6)
            q = r.choice([a, b])
            p = q[0] + s * math.cos(u) - off * math.sin(u), q[1] + s * math.sin(u) + off * math.cos(u)
            if kind == "doubled":
                n = r.choice([math.dist(a, b), math.dist(a, b) - 0.05, 0.05, n])
    if kind == "through":
        p = p[0], r.choice([-0.3, -0.2, -0.1, 0, 4, 4.2])
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    if r.random() < 0.5 and turn % 90 == 0:
        c, s = round(c), round(s)

    def at(x, y):
        return p[0] + x * c - y * s, p[1] + x * s + y * c
    j0, j1 = (r.choice([0, 0, 0, thick, -thick, 0.05]) for _ in "ab")       # an end cut at a slant
    return (at(0, 0), at(n, 0)), (at(j0, thick), at(n + j1, thick))


def floor(seed: int) -> dict:
    """What `read` of tests/test_rooms_step.py takes."""
    r = random.Random(seed)
    strips = dict(room.SIDES | room.WHOLE) | (room.LAYERS if r.random() < 0.3 else {})
    for k in range(r.randint(1, 4)):
        strips[f"X{k}"] = wall(r, list(strips.values()))
    traces, drawn, curves = [], [], []
    for _ in range(r.randint(0, 3)):
        w = wall(r, list(strips.values()) + traces)
        traces.append(w)
        if r.random() < 0.85:
            drawn += [*w] + ([(w[0][i], w[1][i]) for i in (0, 1)] if r.random() < 0.7 else [])
    if r.random() < 0.25:
        curves = [room.quarter(2.0), room.quarter(2.1)]
        traces += [room.along(2.0, 3, 30), room.along(2.0, 30, 60), room.along(2.0, 60, 87)]
        for _ in range(r.randint(0, 2)):
            arcs, trace = room.short_bay(r.choice(["left", "right", "top", "bottom"]), r.choice([1.2, 1.5, 2.8, 3.0]), 1.0, r.choice([0.03, 0.06, 0.1]))
            curves += arcs
            traces.append(trace)
    inside = [i for i in strips if i[0] == "X" and r.random() < 0.8]
    if SWAPPED <= seed < BOXED:
        strips, traces = {i: w[::-1] if i[0] == "X" else w for i, w in strips.items()}, [w[::-1] for w in traces]
    piers = []
    for _ in range(r.randint(1, 3) if seed >= BOXED else 0):
        (a, b), (c, d) = r.choice(list(strips.values()))
        x, y = r.choice([a, b, c, d, (r.uniform(0, 5), r.uniform(0, 4))])
        wide, deep = r.choice([(0.05, 0.4), (0.4, 0.05), (0.1, 0.1), (0.3, 0.3), (0.05, 4.4), (5.4, 0.05), (r.uniform(0.02, 1), r.uniform(0.02, 1))])
        x, y = x + r.choice([0, 0, -wide, r.uniform(-0.1, 0.1)]), y + r.choice([0, 0, -deep, r.uniform(-0.1, 0.1)])
        piers.append((x, y, x + wide, y + deep))
        mid = (x + wide / 2, y + deep / 2)
        drawn += r.choice([[], [((x, mid[1]), (x + wide, mid[1]))], [((mid[0], y), (mid[0], y + deep))], [((x, y), (x + wide, y)), ((x, y + deep), (x + wide, y + deep))]])
    return {"piers": piers, "strips": strips, "traces": traces, "drawn": drawn, "curves": curves, "inside": inside, "words": [("Store", (4, 0.7))]}


def off(bodies: list, spaces: list) -> str | None:
    """What of this tracing does not add up, by sums of its own: no space lies over a wall's body, and the two fill all that the walls go round, but for a slit."""
    solid = [[[(float(x), float(y)) for x, y in pts]] for pts, _ in bodies]
    found = [r.points for r in spaces]
    over, _ = g.area_where([*found, *solid], lambda x: any(x[:len(found)]) and any(x[len(found):])) if found else (0.0, None)
    loops, _ = regions._trace(regions._halves(bodies, []))
    outer = [i for i, loop in enumerate(loops) if regions._twice_area(loop) > 0]
    round_ = [[[(float(a[0]), float(a[1])) for a, _, _ in loop]] for i, loop in enumerate(loops) if i not in outer and regions._around(loops, i, outer) == -1]
    left, at = g.area_where([*round_, *found, *solid], lambda x: any(x[:len(round_)]) and not any(x[len(round_):]))
    sides = [(a, b) for shape in (*found, *solid) for loop in shape for a, b in zip(loop, (*loop[1:], loop[0]), strict=True) if a != b]
    wide = left > 2e-3 and 2 * min(g.distance_to_segment(at, s) for s in sides) > regions.JOIN_M + 1e-3
    return f"{over:.3f} m2 of a space over a wall" if over > 1e-3 else f"{left:.3f} m2 in no space and no wall" if wide else None


def stops(seed: int, sums: bool = False) -> tuple[str | None, dict | None]:
    """Why its reading stops and where, innermost first; or what it gave. In this process, as a start of Python takes longer than the floor.
    `sums`: each tracing of spaces is looked at too, `off`; but for one where a refused wall is only stood up for a look."""
    def late(*_):
        raise Late(f"over {LATE_S} s")
    spec = importlib.util.spec_from_file_location("build_here", room.BUILD)
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    build.tiles = lambda *_, **__: None

    def run(cmd, **_):
        with contextlib.redirect_stdout(io.StringIO()):
            build.main(Path(cmd[2]), Path(cmd[3]))
        return SimpleNamespace(returncode=0, stderr="")

    def traced(bodies, *more):
        found = trace(bodies, *more)
        if not any(tags[0][1] == "seen" for _, tags in bodies) and (why := off(bodies, found)):
            raise ArithmeticError(why)
        return found
    trace = regions._regions
    was, ring = room.subprocess, signal.signal(signal.SIGALRM, late)
    room.subprocess = SimpleNamespace(run=run)
    regions._regions = traced if sums else trace
    signal.alarm(LATE_S * (4 if sums else 1))
    try:
        with tempfile.TemporaryDirectory() as d:
            got = room.read(Path(d), **floor(seed))
        far = [w["id"] for w in got["walls"].values() if max(math.dist(*w["face_a"]), math.dist(*w["face_b"])) > LONGEST_M]
        return f"longer than all that is drawn: {far}" if far else None, got
    except Exception as e:
        where = [f for f in traceback.extract_tb(e.__traceback__) if "/bim/" in f.filename or "/w1232/" in f.filename]
        return f"{type(e).__name__}: {e}, " + " < ".join(f"{Path(f.filename).name} {f.name}" for f in where[::-1][:4]), None
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, ring)
        room.subprocess, regions._regions = was, trace


if __name__ == "__main__":
    first, count = map(int, sys.argv[1:3])
    why = collections.defaultdict(list)
    for n in range(first, first + count):
        why[stops(n, sums=True)[0]].append(n)
    print(json.dumps({str(k): [len(v), v[:5]] for k, v in why.items()}, indent=1))
