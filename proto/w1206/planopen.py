"""W1.220 (scratch, not product): each opening's place in its wall, taken from the floor plan. Plain code, no files,
no AI. All lengths in metres, all points in one plan frame.

The AI marks an opening on a floor plan with the wall's number and two jamb points (planfind.py). This module:

- `wall_of`: which wall the two jamb points lie on (the wall the AI named when they do lie on it, else the one wall
  of that storey they lie on; none or more than one: not placed, listed);
- `place`: the opening's middle along that wall and its width on the plan. Each jamb is moved to the drawn line
  that crosses the wall there (the end of the wall's own lines at the hole), when the plan has one within SNAP;
  both found: the place and width are MEASURED by code; else they are the AI's points, ASSUMED. Only a line that
  runs from one face of the wall to the other counts: a sill end or a frame line is not the end of the wall;
- `match`: which saved opening (size and sill from the schedule or elevation reading) each plan opening is: by its
  printed mark; else by its wall and place along it; else, last, by storey, kind and width when only one fits
  (marked: matched by size alone, a question). What is left on either side is listed, never dropped or guessed;
- `width_for`: the width that goes into the BIM model, and whether the printed and the plan width disagree.
"""
from __future__ import annotations

import math
import re

OFF = 0.60        # a jamb point this far off a wall's outer face line is not on that wall
END = 0.50        # ... or this far past the wall's end
SNAP = 0.15       # a drawn jamb line is looked for this far either side of the AI's jamb point, along the wall
CROSS = 10.0      # a jamb line stands across the wall: within this many degrees of square to it
REACH = 0.06      # ... and each of its ends lies within this of one face of the wall
FULL = 0.80       # ... so it is at least this share of the wall's thickness long
POS = 1.00        # by wall and place: a saved and a plan opening pair when their middles are this close along the wall
WTOL = 0.10       # a printed width and the width measured on the plan more than this apart: a question, both kept
MINW = 0.20       # two jamb points closer than this are not an opening


def along(p, a, b) -> tuple[float, float]:
    """Point `p` on the wall a to b: (metres along from a, signed metres off its line)."""
    L = math.dist(a, b)
    ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
    dx, dy = p[0] - a[0], p[1] - a[1]
    return dx * ux + dy * uy, -dx * uy + dy * ux


def lies_on(jambs, a, b) -> float | None:
    """How far off the wall's line the two jamb points are at most, when both lie on the wall (within OFF of its
    line and END of its span); else None."""
    L, worst = math.dist(a, b), 0.0
    for p in jambs:
        t, o = along(p, a, b)
        if abs(o) > OFF or t < -END or t > L + END:
            return None
        worst = max(worst, abs(o))
    return worst


def wall_of(jambs, named, walls: dict) -> tuple[object, str]:
    """The wall the jamb points lie on. `walls`: {key: (a, b)}; `named`: the key the AI named, or None. Returns
    (key, how): how is "named" (the points lie on the named wall), "by place" (they lie on one other wall only, or
    clearly nearest to one), or (None, why)."""
    if named is not None and named in walls and lies_on(jambs, *walls[named]) is not None:
        return named, "named"
    hits = sorted((d, str(k), k) for k, (a, b) in walls.items() for d in [lies_on(jambs, a, b)] if d is not None)
    if not hits:
        return None, "the jamb points lie on no traced wall of this storey"
    if len(hits) > 1 and hits[1][0] - hits[0][0] < 0.10:
        return None, "the jamb points lie on more than one traced wall"
    return hits[0][2], "by place"


def jamb_lines(a, b, thickness: float, lines) -> list[float]:
    """Where a drawn line crosses the whole wall a to b: metres along from a. A line counts when it stands across
    the wall (CROSS) and runs from its outer face to its inner face (one end within REACH of the outer face line,
    the other within REACH of a line one thickness away; either side, the inside is not known here). A shorter
    line there is a sill end, a frame or hatching, not the end of the wall: it does not count."""
    out, L = [], math.dist(a, b)
    t = max(thickness or 0.0, 0.10)
    for p, q in lines:
        if math.dist(p, q) < FULL * t:
            continue
        (tp, op), (tq, oq) = along(p, a, b), along(q, a, b)
        lo, hi = min(op, oq), max(op, oq)
        if hi - lo < FULL * t or abs(tq - tp) > (hi - lo) * math.tan(math.radians(CROSS)):
            continue
        if not ((abs(lo) <= REACH and abs(hi - t) <= REACH) or (abs(hi) <= REACH and abs(lo + t) <= REACH)):
            continue
        m = (tp + tq) / 2
        if -END <= m <= L + END:
            out.append(m)
    return sorted(out)


def place(jambs, a, b, thickness: float | None = None, lines=None) -> dict | None:
    """The opening on the wall a to b. `jambs`: the AI's two points; `lines`: the plan's drawn segments in the same
    frame, or None. Returns dict(along: its middle from a, width, measured: both jambs found on drawn lines,
    jambs: (t0, t1) along the wall, moved: how far each jamb was moved), or None when the two points are closer
    than MINW."""
    ts = sorted(along(p, a, b)[0] for p in jambs)
    crossing = jamb_lines(a, b, thickness or 0.3, lines) if lines else []
    got, moved = [], []
    for i, t in enumerate(ts):
        near = [c for c in crossing if abs(c - t) <= SNAP]
        if near:
            c = min(near, key=lambda c: abs(c - t))            # the nearest line that crosses the whole wall there
            got.append(c)
            moved.append(round(c - t, 3))
        else:
            got.append(None)
    measured = got[0] is not None and got[1] is not None and got[1] - got[0] >= MINW
    t0, t1 = (got[0], got[1]) if measured else (ts[0], ts[1])
    if t1 - t0 < MINW:
        return None
    return dict(along=round((t0 + t1) / 2, 3), width=round(t1 - t0, 3), measured=measured, jambs=(round(t0, 3), round(t1, 3)),
                moved=moved if measured else [])


def norm(mark) -> str | None:
    """A printed mark as it is compared: letters and digits only, upper case ("1 W-01" and "1W_01" are one mark)."""
    if not isinstance(mark, str):
        return None
    m = re.sub(r"[^A-Z0-9]", "", mark.upper())
    return m or None


def match(saved: list[dict], plan: list[dict]) -> tuple[list[tuple], list, list]:
    """Pair the saved openings with the plan openings. Each is a dict with id, mark, storey, key (its wall, or None),
    along (its middle along that wall, or None), width, kind. Returns (pairs, saved left, plan left): pairs are
    (saved id, plan id, how) with how one of "mark", "wall and mark", "wall and place", "storey and mark",
    "size alone"."""
    S = {s["id"]: s for s in saved}
    P = {p["id"]: p for p in plan}
    pairs = []

    def take(sid, pid, how):
        pairs.append((sid, pid, how))
        del S[sid], P[pid]

    def by_mark(items):
        out = {}
        for x in items:
            m = norm(x.get("mark"))
            if m:
                out.setdefault(m, []).append(x["id"])
        return out

    sm, pm = by_mark(S.values()), by_mark(P.values())           # 1. a mark printed once on each side
    for m in sorted(set(sm) & set(pm)):
        if len(sm[m]) == 1 and len(pm[m]) == 1:
            take(sm[m][0], pm[m][0], "mark")
    keys = sorted({str(s["key"]) for s in S.values() if s.get("key") is not None})
    for k in keys:                                              # 2. the same wall: the same mark in order, then by place
        sk = sorted((s for s in S.values() if str(s.get("key")) == k and s.get("along") is not None), key=lambda s: s["along"])
        pk = sorted((p for p in P.values() if str(p.get("key")) == k), key=lambda p: p["along"])
        for m in sorted({norm(s.get("mark")) for s in sk} - {None}):
            a = [s for s in sk if norm(s.get("mark")) == m and s["id"] in S]
            b = [p for p in pk if norm(p.get("mark")) == m and p["id"] in P]
            if len(a) == len(b):
                for s, p in zip(a, b):
                    take(s["id"], p["id"], "wall and mark")
        cand = sorted((abs(s["along"] - p["along"]), s["id"], p["id"]) for s in sk for p in pk
                      if s["id"] in S and p["id"] in P and abs(s["along"] - p["along"]) <= POS)
        for _, sid, pid in cand:
            if sid in S and pid in P:
                take(sid, pid, "wall and place")
    sm = {}                                                     # 3. the same mark on the same storey, one of each left
    for s in S.values():
        if norm(s.get("mark")):
            sm.setdefault((s.get("storey"), norm(s["mark"])), []).append(s["id"])
    pm = {}
    for p in P.values():
        if norm(p.get("mark")):
            pm.setdefault((p.get("storey"), norm(p["mark"])), []).append(p["id"])
    for k in sorted(set(sm) & set(pm), key=str):
        if len(sm[k]) == 1 and len(pm[k]) == 1:
            take(sm[k][0], pm[k][0], "storey and mark")
    for sid in sorted(S):                                       # 4. last: one of a kind, storey and width on each side
        s = S[sid]
        fit = [p for p in P.values() if p.get("storey") == s.get("storey") and p.get("kind") == s.get("kind")
               and s.get("width") and abs(p["width"] - s["width"]) <= WTOL]
        if len(fit) == 1:
            p = fit[0]
            back = [x for x in S.values() if x.get("storey") == p.get("storey") and x.get("kind") == p.get("kind")
                    and x.get("width") and abs(p["width"] - x["width"]) <= WTOL]
            if len(back) == 1:
                take(sid, p["id"], "size alone")
    return pairs, sorted(S), sorted(P)


def width_for(saved_width: float, saved_basis: str, plan_width: float, plan_measured: bool) -> tuple[float, str, bool]:
    """(width for the BIM model, its basis, the two widths disagree). A printed or measured saved width stays; the
    AI's own reading of a width gives way to a width code measured on the plan. Disagree: the saved width is
    printed or measured, the plan width is measured, and they are more than WTOL apart: a question, both kept."""
    if saved_basis in ("printed", "scaled"):
        return saved_width, saved_basis, plan_measured and abs(saved_width - plan_width) > WTOL
    if plan_measured:
        return plan_width, "scaled", False
    return saved_width, "assumed", False
