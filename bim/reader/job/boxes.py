"""Four-sided boxes drawn on a plan, crossed or plain, whole or dashed: a void, a roof light, a hatch, a machine. It says where a box is and never what it is; who
uses it asks the AI. Plain geometry in metres, no AI (design: architecture/design/stair-holes.md, "The one finder of boxes").
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise

import numpy as np

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Line, Pt
from bim.reader.job import stair_lines
from bim.reader.job.second_space import crosses

DASH_M = 0.15                # from one dash to the next, at the most
BREAK_M = 0.5                # a wider break in a line that goes on: a tag, or its circle, stands on it
ON_M = 0.01                  # as far off a line as its own pieces, and the box's four corners from where they should be, twice
TURN_DEG = 1.0               # two lines that run one way
SHARE_SIDE, SHARE_CROSS = 0.75, 0.6           # so much of each side, and of each diagonal, is drawn
SLANT_DEG = 5.0              # diagonals that cross at less are of no box: too narrow
SQUARE_DEG = 1.0             # its corners are square
NARROW_M = 0.25              # no side is shorter
SHORT_M = 0.12               # a shorter run of dashes starts no line of a box: a letter, a scrap
PIECES = 2.5                 # on average more stretches than this on a line: it is dashed. A whole line with a tag on it has two

WHOLE, DASHED = "whole", "dashed"


@dataclass(frozen=True)
class Box:
    """`corners` in order round it. `sides`, `cross`: how they are drawn, whole or dashed; None: not drawn. One of the two is always drawn."""
    corners: tuple[Pt, Pt, Pt, Pt]
    sides: str | None
    cross: str | None

    @property
    def area(self) -> float:
        return g.shoelace_area(list(self.corners))


def boxes(drawn: Sequence[Line], least_m2: float, dash: float = DASH_M) -> list[Box]:
    """Every box of `least_m2` or more, from the lowest left. Crossed: the four sides and both diagonals are drawn, for the most part; or the two diagonals alone, each as one
    whole line. Plain: four sides that end on one another. `dash`: the widest gap between two dashes."""
    pieces = [s for s in drawn if math.dist(*s) > 1e-4]
    if not pieces:
        return []
    ink = _Ink(pieces, dash)
    found = _crossed(ink, least_m2)
    found += [b for s, t in crosses(drawn, least_m2) if not _held(b := Box((s[0], t[0], s[1], t[1]), None, WHOLE), found)]
    found += [b for b in _plain(ink, least_m2) if not _held(b, found)]
    return sorted(found, key=lambda b: min((round(p[1], 3), round(p[0], 3)) for p in b.corners))


class _Ink:
    """The lines as drawn (`pieces`), with their dashes joined (`runs`), and with the breaks in them bridged too (`long`)."""

    def __init__(self, pieces: Sequence[Line], dash: float) -> None:
        self.dash = dash
        self.pieces = _Lines(pieces)
        self.runs = _Lines([s for s in stair_lines.rows(pieces, dash) if math.dist(*s) >= SHORT_M])
        self.long = _Lines(stair_lines.rows(self.runs.lines, max(BREAK_M, dash), through=True) if self.runs.lines else [])

    def share(self, a: Pt, b: Pt) -> float:
        """How much of the line from a to b is drawn, a dash's gaps counted as drawn."""
        return sum(q - p for p, q in self.runs.on(a, b, 0.0)) / math.dist(a, b)

    def how(self, lines: Sequence[Line]) -> str:
        return DASHED if sum(len(self.pieces.on(a, b, 0.002)) for a, b in lines) > PIECES * len(lines) else WHOLE


class _Lines:
    def __init__(self, lines: Sequence[Line]) -> None:
        self.lines = list(lines)
        ends = np.array(self.lines, float).reshape(-1, 2, 2)
        self.a, self.b = ends[:, 0], ends[:, 1]
        d = self.b - self.a
        self.n = np.hypot(d[:, 0], d[:, 1])
        self.u = d / np.maximum(self.n, 1e-9)[:, None]

    def on(self, a: Pt, b: Pt, join: float) -> list[tuple[float, float]]:
        """The stretches of the line from a to b that lie under these lines, in metres from a; those `join` apart or less are one."""
        n = math.dist(a, b)
        u = np.array([(b[0] - a[0]) / n, (b[1] - a[1]) / n])
        v = np.array([-u[1], u[0]])
        p, q = self.a - a, self.b - a
        near = np.nonzero((np.abs(p @ v) <= ON_M) & (np.abs(q @ v) <= ON_M))[0]
        at = np.sort(np.stack([p[near] @ u, q[near] @ u], axis=1), axis=1)
        out: list[tuple[float, float]] = []
        for lo, hi in sorted((max(float(x), 0.0), min(float(y), n)) for x, y in at):
            if hi <= lo:
                continue
            if out and lo <= out[-1][1] + join:
                out[-1] = out[-1][0], max(out[-1][1], hi)
            else:
                out.append((lo, hi))
        return out


def _crossed(ink: _Ink, least: float) -> list[Box]:
    """From each pair of lines that cross, as diagonals, outwards: the first four sides, all as far from the middle as a box with those diagonals has them."""
    long, out = ink.long, []
    ways = np.degrees(np.arctan2(long.u[:, 1], long.u[:, 0])) % 180
    for i, s in enumerate(long.lines):
        for j in _meeting(long, ways, i):
            if (x := g.crossing_point(s, long.lines[j])) is None:
                continue
            u, v = long.u[i], long.u[j]
            if float(u @ v) < 0:
                v = -v
            e, f = (u + v) / np.linalg.norm(u + v), (u - v) / np.linalg.norm(u - v)
            cos, sin = float(u @ e), float(u @ f)
            far = min(max(math.dist(x, p) for p in t) for t in (s, long.lines[j])) + ink.dash
            for r in _radii(ink, np.array(x), e, f, cos, sin, far):
                if 2 * r * min(cos, sin) < NARROW_M - ON_M or 4 * r * r * cos * sin < least:
                    continue
                corners = tuple((float(x[0] + r * w[0]), float(x[1] + r * w[1])) for w in (-u, -v, u, v))
                sides, cross = [*pairwise((*corners, corners[0]))], [(corners[0], corners[2]), (corners[1], corners[3])]
                if all(ink.share(*c) >= SHARE_SIDE for c in sides) and all(ink.share(*c) >= SHARE_CROSS for c in cross):
                    out.append(Box(corners, ink.how(sides), ink.how(cross)))
                    break
    return sorted((b for k, b in enumerate(out) if not _held(b, out[:k])), key=lambda b: b.area)


def _meeting(long: _Lines, ways: np.ndarray, i: int) -> list[int]:
    """The later lines that cross line i, and not at a slant under `SLANT_DEG`."""
    n = np.array([-long.u[i][1], long.u[i][0]])
    p, q = long.a[i + 1:], long.b[i + 1:]
    v = np.stack([-long.u[i + 1:, 1], long.u[i + 1:, 0]], axis=1)
    over = ((p - long.a[i]) @ n) * ((q - long.a[i]) @ n) <= 1e-9
    under = np.einsum("ij,ij->i", long.a[i] - p, v) * np.einsum("ij,ij->i", long.b[i] - p, v) <= 1e-9
    return [i + 1 + int(k) for k in np.nonzero(over & under & (np.abs((ways[i + 1:] - ways[i] + 90) % 180 - 90) >= SLANT_DEG))[0]]


def _radii(ink: _Ink, x: np.ndarray, e: np.ndarray, f: np.ndarray, cos: float, sin: float, far: float) -> list[float]:
    """How far from the middle the corners may be: where a line runs along each of the two ways, on both sides, all giving one distance."""
    runs, turn = ink.runs, math.sin(math.radians(TURN_DEG))
    if not len(runs.lines):
        return []
    mid = (runs.a + runs.b) / 2 - x
    found = []
    for way, across, reach in ((e, f, sin), (f, e, cos)):
        on = np.abs(runs.u @ across) <= turn
        off = mid[on] @ across
        found += [off[off > 0] / reach, -off[off < 0] / reach]
    if any(not len(z) for z in found):
        return []
    out: list[float] = []
    for r in np.sort(found[0]):
        if r <= far and all(np.abs(z - r).min() <= 2 * ON_M for z in found[1:]) and (not out or r - out[-1] > ON_M):
            out.append(float(np.mean([z[np.abs(z - r).argmin()] for z in found])))
    return out


def _plain(ink: _Ink, least: float) -> list[Box]:
    """Four lines, each ending where the next one does."""
    lines = [s for s in ink.long.lines if math.dist(*s) >= NARROW_M - ON_M - 2 * ink.dash]
    at: dict[tuple[int, int], list[tuple[int, int]]] = {}
    cell = max(ink.dash, ON_M) * 2
    for i, s in enumerate(lines):
        for k in (0, 1):
            at.setdefault((int(s[k][0] // cell), int(s[k][1] // cell)), []).append((i, k))

    def turns(i: int, k: int) -> list[tuple[int, int]]:
        """The lines square to line i that end where its end k is."""
        p = lines[i][k]
        cx, cy = int(p[0] // cell), int(p[1] // cell)
        return [(j, m) for dx in (-1, 0, 1) for dy in (-1, 0, 1) for j, m in at.get((cx + dx, cy + dy), ())
                if j != i and math.dist(p, lines[j][m]) <= 1.5 * ink.dash and abs(g.angle_between_deg(lines[i], lines[j]) - 90) <= SQUARE_DEG]
    out: list[Box] = []
    seen: set[frozenset[int]] = set()
    for i in range(len(lines)):
        for j, m in turns(i, 1):
            for k, n in turns(j, 1 - m):
                if k <= i or g.angle_between_deg(lines[i], lines[k]) > TURN_DEG:
                    continue
                for o, z in turns(k, 1 - n):
                    if (key := frozenset((i, j, k, o))) in seen or o == j or math.dist(lines[o][1 - z], lines[i][0]) > 1.5 * ink.dash:
                        continue
                    seen.add(key)
                    round_ = [lines[y] for y in (i, j, k, o)]
                    corners = tuple(_meet(p, q) for p, q in zip([round_[-1], *round_[:-1]], round_, strict=True))
                    if any(c is None for c in corners):
                        continue
                    sides = [*pairwise((*corners, corners[0]))]
                    box = Box(corners, ink.how(sides), None)       # type: ignore[arg-type]
                    if min(math.dist(*c) for c in sides) >= NARROW_M - ON_M and box.area >= least and all(ink.share(*c) >= SHARE_SIDE for c in sides) and not _held(box, out):
                        out.append(box)
    return out


def _meet(s: Line, t: Line) -> Pt | None:
    """Where the two lines meet, run on as far as they must."""
    d, e, w = g.sub(s[1], s[0]), g.sub(t[1], t[0]), g.sub(t[0], s[0])
    den = g.cross(d, e)
    return None if abs(den) < 1e-12 else (s[0][0] + d[0] * (k := g.cross(w, e) / den), s[0][1] + d[1] * k)


def _held(b: Box, found: Sequence[Box]) -> bool:
    """The same four corners, whichever comes first."""
    return any(all(min(math.dist(p, q) for q in o.corners) <= 5 * ON_M for p in b.corners) for o in found)


__all__ = ["DASHED", "WHOLE", "Box", "boxes"]
