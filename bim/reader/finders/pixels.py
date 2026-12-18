"""PixelFinder: walls drawn in a picture on the page (design: bim-reader.md, "Picture pages: walls found from pixels").

Plain code, no AI. Reads only `Drawing.pixels` (the page's pictures; vectors are the other finders' job). Ink ->
closed (hatch and grey fill become solid) -> opened by the least wall thickness (thin lines and text strokes go) ->
for each main angle: the solid area turned so the angle runs across, then scanned down columns and across rows for
runs a wall thick -> two faces, each with ink drawn along it. Faces come back in paper mm, the vectors' frame.
"""
from __future__ import annotations

import math

from bim.reader.candidates import Drawing, WallCandidate
from bim.reader.tolerances import TOL


def _shift(m, s: int, axis: int):
    """out[i] = m[i + s] along `axis`, False beyond the edge."""
    import numpy as np
    out = np.zeros_like(m)
    n = m.shape[axis]
    if abs(s) >= n:
        return out
    src = [slice(None)] * m.ndim
    dst = [slice(None)] * m.ndim
    if s >= 0:
        src[axis], dst[axis] = slice(s, n), slice(0, n - s)
    else:
        src[axis], dst[axis] = slice(0, n + s), slice(-s, n)
    out[tuple(dst)] = m[tuple(src)]
    return out


def _grow(m, r: int):
    """Grow a boolean picture by a square of half-side r pixels: out[j] = any(m[j - r .. j + r]) on each axis, by
    doubling; beyond the edge counts as no ink."""
    if r <= 0:
        return m
    import numpy as np
    k = 2 * r + 1
    for axis in (0, 1):
        pad = [(0, 0), (0, 0)]
        pad[axis] = (r, r)
        out, span = np.pad(m, pad), 1
        while span * 2 <= k:
            out = out | _shift(out, span, axis)
            span *= 2
        if span < k:
            out = out | _shift(out, k - span, axis)
        keep = [slice(None), slice(None)]
        keep[axis] = slice(0, m.shape[axis])
        m = out[tuple(keep)]
    return m


def _shrink(m, r: int):
    return ~_grow(~m, r)


def _angles(solid) -> list[float]:
    """The main directions of the solid area's edges, degrees 0-90 (paper frame, y down)."""
    import numpy as np
    f = solid.astype(np.float32)
    for axis in (0, 1):                                     # smooth over 5 pixels: a turned edge's steps blur out
        f = sum(np.roll(f, k, axis) for k in range(-2, 3)) / 5.0
    gy, gx = np.gradient(f)
    mag = np.hypot(gx, gy)
    on = mag > 0
    if not on.any():
        return []
    a = (np.degrees(np.arctan2(gy[on], gx[on])) % 90.0)
    w = mag[on]
    hist = np.bincount(np.round(a).astype(int) % 90, weights=w, minlength=90)
    total = hist.sum()
    out, used = [], np.zeros(90, bool)
    for b in np.argsort(-hist):
        if hist[b] < TOL["pixel_angle_share"] * total:
            break
        if used[[(b + d) % 90 for d in range(-3, 4)]].any():
            continue
        used[[(b + d) % 90 for d in range(-3, 4)]] = True
        near = np.abs(((a - b + 45) % 90) - 45) <= 3
        z = np.sum(w[near] * np.exp(4j * np.radians(a[near])))      # mean on the 90 degree circle
        out.append(_sharpest(solid, float(np.degrees(np.angle(z)) / 4)) % 90)
    return out


def _sharpest(solid, near: float) -> float:
    """The angle within 1 degree of `near` (0.05 steps) at which the solid area's edge pixels line up best: their
    positions across the angle, and across the angle plus 90, fall on the fewest rows (most squared counts). Edge
    directions alone cannot see a small turn; this can (a scan's usual straightening)."""
    import numpy as np
    edge = solid & ~_shrink(solid, 1)
    ys, xs = np.nonzero(edge)
    if len(xs) < 2:
        return near
    best, at = -1.0, near
    for k in range(-20, 21):
        t = math.radians(near + k * 0.05)
        ct, st = math.cos(t), math.sin(t)
        score = 0.0
        for v in (-xs * st + ys * ct, xs * ct + ys * st):
            h = np.bincount(np.round(v - v.min()).astype(np.int64))
            score += float((h.astype(np.float64) ** 2).sum())
        if score > best:
            best, at = score, near + k * 0.05
    return at


def _turned(m, turn: float, px: float):
    """The picture turned by -turn degrees (nearest pixel), with the map back to paper mm.
    Returns (picture, to_paper) where to_paper(column, row) -> paper mm."""
    import numpy as np
    if turn % 180 == 0:
        return m, (lambda c, r: (c * px, r * px))
    if turn % 180 == 90:                                     # across rows: the transpose, mapped back
        return m.T, (lambda c, r: (r * px, c * px))
    t = math.radians(turn)
    ct, st = math.cos(t), math.sin(t)
    h, w = m.shape
    xs = np.array([0, w, 0, w]) * px
    ys = np.array([0, 0, h, h]) * px
    us, vs = xs * ct + ys * st, -xs * st + ys * ct          # paper -> turned frame
    u0, v0 = us.min(), vs.min()
    W, H = int(math.ceil((us.max() - u0) / px)), int(math.ceil((vs.max() - v0) / px))
    out = np.zeros((H, W), bool)
    cols = (np.arange(W) + 0.5) * px + u0
    for r0 in range(0, H, 256):
        rows = (np.arange(r0, min(H, r0 + 256)) + 0.5) * px + v0
        U, V = np.meshgrid(cols, rows)
        X, Y = U * ct - V * st, U * st + V * ct
        c, r = np.floor(X / px).astype(int), np.floor(Y / px).astype(int)
        ok = (c >= 0) & (c < w) & (r >= 0) & (r < h)
        part = np.zeros(U.shape, bool)
        part[ok] = m[r[ok], c[ok]]
        out[r0:r0 + part.shape[0]] = part

    def to_paper(c, r):
        u, v = c * px + u0, r * px + v0
        return (u * ct - v * st, u * st + v * ct)
    return out, to_paper


def _runs(col):
    """(start, end exclusive) of each run of True in a 1-d boolean array."""
    import numpy as np
    d = np.diff(np.concatenate(([0], col.astype(np.int8), [0])))
    return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)))


def _bands(solid, lo: float, hi: float, tol: float):
    """Horizontal bands in a picture: per column the runs lo..hi pixels long; a run joins the band of the column
    before when both edges agree within tol (both); a run agreeing at one edge and running on past the other carries
    the band on (one: a crossing wall or a corner). Returns [(c0, c1, [(c, top, bottom, both)])]."""
    open_: list[dict] = []
    done = []
    for c in range(solid.shape[1]):
        runs = _runs(solid[:, c])
        nxt = []
        for b in open_:
            t, e = b["top"], b["bottom"]
            got = None
            for r0, r1 in runs:
                if abs(r0 - t) <= tol and abs(r1 - e) <= tol:
                    got = (r0, r1, True)
                    break
            if got is None:
                for r0, r1 in runs:
                    if (abs(r0 - t) <= tol and r1 > e + tol) or (abs(r1 - e) <= tol and r0 < t - tol):
                        got = (r0, r1, False)
                        break
            if got is None:
                done.append(b)
                continue
            r0, r1, both = got                              # edges compared with the band's first column: no drift
            b["cols"].append((c, r0, r1, both))
            nxt.append(b)
        for r0, r1 in runs:
            if lo <= r1 - r0 <= hi and not any(b["cols"][-1][0] == c and abs(b["top"] - r0) <= tol
                                               and abs(b["bottom"] - r1) <= tol for b in nxt):
                nxt.append({"top": r0, "bottom": r1, "cols": [(c, r0, r1, True)]})
        open_ = nxt
    done += open_
    out = []
    for b in done:
        cols = b["cols"]
        while cols and not cols[-1][3]:                     # trailing one-edge columns: keep only if they reach on
            break
        out.append(b)
    return [_back(solid, b, tol) for b in out]


def _back(solid, b, tol):
    """Carry a band back over the one-edge columns before its first column (a corner it starts from)."""
    cols = list(b["cols"])
    c, t, e = cols[0][0], b["cols"][0][1], b["cols"][0][2]
    while c - 1 >= 0:
        runs = _runs(solid[:, c - 1])
        hit = [(r0, r1) for r0, r1 in runs if (abs(r0 - t) <= tol and r1 >= e - tol)
               or (abs(r1 - e) <= tol and r0 <= t + tol)]
        if not hit:
            break
        c -= 1
        r0, r1 = hit[0]
        cols.insert(0, (c, r0, r1, abs(r0 - t) <= tol and abs(r1 - e) <= tol))
    return cols


def _edge_line(both, dark, apart: float, gap: int = 2) -> float:
    """Pixels from a band's edge to the middle of the dark line drawn along its face (median over its columns, both
    faces; the line may start up to `gap` pixels in). 0 when the band is dark right through (a solid fill with no
    line of its own) or shows no line."""
    offsets, solid = [], 0
    for c, t, e, _ in both:
        if not 0 <= c < dark.shape[1]:
            continue
        col = dark[:, c]
        for start, step in ((t, 1), (e - 1, -1)):
            r, skip = start, 0
            while 0 <= r < len(col) and not col[r] and skip < gap:
                r += step
                skip += 1
            n = 0
            while 0 <= r < len(col) and col[r] and n <= apart:
                n += 1
                r += step
            if n == 0:
                continue
            if n >= apart / 2:                              # dark right through here (a fill, or a line across)
                solid += 1
                continue
            offsets.append(skip + n / 2)
    if solid >= len(offsets) or len(offsets) < len(both) / 2:   # mostly dark through, or no line along: no shift
        return 0.0
    offsets.sort()
    return float(offsets[len(offsets) // 2])


def _fit(points):
    """The face line along the scan: r = a + 0 * c, a the median edge (the band is scanned along its own angle, so a
    tilt would only be pixel noise); None with fewer than 2 points."""
    if len(points) < 2:
        return None
    rows = sorted(p[1] for p in points)
    return (float(rows[len(rows) // 2]), 0.0)


class PixelFinder:
    id = "pixels"

    def find(self, d: Drawing) -> list[WallCandidate]:
        px_pic = d.pixels
        if px_pic.grey is None:
            return []
        import numpy as np
        px = px_pic.mm_per_px
        ink = px_pic.grey < TOL["pixel_ink"] * 255
        close = max(1, round(TOL["pixel_close_mm"] / px))
        lo_m, hi_m = TOL["thickness_m"]
        lo, hi = d.mm(lo_m) / px, d.mm(hi_m) / px
        thin = max(1, int(lo // 2))
        solid = self._clean(ink, close, thin)
        if not solid.any():
            return []
        ys, xs = np.nonzero(solid)
        pad = close + thin + 2
        r0, c0 = max(0, ys.min() - pad), max(0, xs.min() - pad)
        r1, c1 = min(solid.shape[0], ys.max() + pad + 1), min(solid.shape[1], xs.max() + pad + 1)
        solid, ink = solid[r0:r1, c0:c1], ink[r0:r1, c0:c1]
        near_ink = _grow(ink, max(1, round(TOL["pixel_face_mm"] / px)))
        dark = (px_pic.grey < TOL["pixel_line"] * 255)[r0:r1, c0:c1]       # the drawn edge lines, darker than fill
        least = d.mm(TOL["min_wall_m"]) / px
        tol = TOL["pixel_edge_px"]
        same = d.mm(TOL["same_line_m"]) / px
        out = []
        for turn in _angles(solid):
            for across in (0.0, 90.0):
                ink_r, to_paper = _turned(ink, turn + across, px)
                raw_t = ink_r
                pic = solid.T if (turn + across) % 180 == 90 else (
                    solid if (turn + across) % 180 == 0 else self._clean(ink_r, close, thin))   # cleaned as turned
                ink_t, _ = _turned(near_ink, turn + across, px)
                dark_t, _ = _turned(dark, turn + across, px)
                line_of = lambda both, apart, dark_t=dark_t: _edge_line(both, dark_t, apart)
                for k, cols in enumerate(_bands(pic, lo, hi, tol)):
                    got = self._candidate(cols, ink_t, lo, hi, same, least, line_of, raw_t)
                    if got is None:
                        continue
                    (ca, ra, cb, rb), (cc, rc, cd, rd), region = got
                    shift = lambda p: (p[0] + c0 * px, p[1] + r0 * px)
                    fa = (shift(to_paper(ca, ra)), shift(to_paper(cb, rb)))
                    fb = (shift(to_paper(cc, rc)), shift(to_paper(cd, rd)))
                    out.append(WallCandidate(f"pixels:{round(turn + across)}:{k}", self.id, "unknown", fa, fb,
                                             (region,), f"pixels {px_pic.dpi} dpi"))
                    out += _end_squares(out[-1], k, turn + across)
        return _distinct(out)

    @staticmethod
    def _clean(ink, close: int, thin: int):
        """Closed (hatch and grey fill become solid), then opened by the least wall thickness (thin lines go)."""
        solid = _shrink(_grow(ink, close), close)
        return _grow(_shrink(solid, thin), thin)

    @staticmethod
    def _candidate(cols, ink_t, lo, hi, same, least, line_of, raw_t):
        both = [c for c in cols if c[3]]
        if not both or len(cols) < least:                   # shorter than a wall can be: a letter, a mark
            return None
        top = _fit([(c + 0.5, t) for c, t, e, ok in cols if ok or abs(t - both[0][1]) <= 2])
        bot = _fit([(c + 0.5, e) for c, t, e, ok in cols if ok or abs(e - both[0][2]) <= 2])
        if top is None or bot is None:
            return None
        a0, b0 = cols[0][0], cols[-1][0] + 1
        mid = (a0 + b0) / 2
        apart = (bot[0] + bot[1] * mid) - (top[0] + top[1] * mid)
        if not lo <= apart <= hi:
            return None
        if len(both) < apart - same:                        # as long as it is thick, as FillFinder
            return None
        for line in (top, bot):                             # both faces drawn
            hits = n = 0
            for c in range(a0, b0):
                r = int(round(line[0] + line[1] * (c + 0.5)))
                for rr in (r - 1, r):
                    if 0 <= rr < ink_t.shape[0] and 0 <= c < ink_t.shape[1]:
                        n += 1
                        hits += bool(ink_t[rr, c])
                        break
            if n == 0 or hits < TOL["pixel_face_share"] * n:
                return None
        # the face is the middle of the line drawn along it, not its outer edge: half that line in at each side
        # and each end (a band filled solid to its edge has no such line: nothing moves)
        k = line_of(both, apart)
        inside = n_in = 0                                   # filled: ink inside, between the two edge lines
        for c, t, e, _ in both:
            a_, b_ = int(t + k + k + 1), int(e - k - k - 1)
            if 0 <= c < raw_t.shape[1] and b_ > a_:
                inside += int(raw_t[a_:b_, c].sum())
                n_in += b_ - a_
        if n_in == 0 or inside < TOL["pixel_fill_share"] * n_in:   # two lines with white between: not this style
            return None
        top = (top[0] + k, top[1])
        bot = (bot[0] - k, bot[1])
        a, b = a0 + k, b0 - k
        y = lambda line, c: line[0] + line[1] * c
        return ((a, y(top, a), b, y(top, b)), (a, y(bot, a), b, y(bot, b)), int(cols[0][0]) * 100000 + int(cols[0][1]))


def _end_squares(c: WallCandidate, k: int, turn: float) -> list[WallCandidate]:
    """Each end of a band, one thickness long, also as a near-square piece: a corner drawn as its own square on a
    vector sheet; in a picture it runs into the wall it meets. The resolver joins a near-square piece to every band it
    fits (design: bim-reader.md, "Row 1 as built", bands), so a wall broken by an opening at its corner still reaches
    the corner, as on the vector sheet."""
    (a0, a1), (b0, b1) = c.face_a, c.face_b
    n = math.dist(a0, a1)
    dx, dy = b1[0] - b0[0], b1[1] - b0[1]
    apart = abs(((a0[0] + a1[0]) / 2 - b0[0]) * dy - ((a0[1] + a1[1]) / 2 - b0[1]) * dx) / (math.hypot(dx, dy) or 1)
    if n < 1.5 * apart:                                     # already near-square: it is its own piece
        return []
    f = apart / n
    at = lambda p, q, t: (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
    return [WallCandidate(f"{c.id}:end0", c.finder, c.kind, (a0, at(a0, a1, f)), (b0, at(b0, b1, f)), c.primitives,
                          c.style + " end"),
            WallCandidate(f"{c.id}:end1", c.finder, c.kind, (at(a0, a1, 1 - f), a1), (at(b0, b1, 1 - f), b1),
                          c.primitives, c.style + " end")]


def _distinct(cands: list[WallCandidate]) -> list[WallCandidate]:
    """A band seen from two angles that are one (e.g. 0 and 90 scanned twice) is kept once."""
    out, seen = [], set()
    for c in cands:
        key = frozenset((round(p[0], 1), round(p[1], 1)) for p in (*c.face_a, *c.face_b))
        if key in seen:
            continue
        seen.add(key)
        out.append(c)
    return out
