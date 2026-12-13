"""T-L2-W: a ground floor plan drawn by code, as `extract.wallpic.read` would leave it, with its known wall runs.

Tech golden L2 (architecture/design/tech-golden.md): an invented plan, every answer known, so a wrong number is a bug.
The plan is a flattened 1:50 export (no CAD layers): solid black lines in paper mm, hatch strokes, a key, a title.
The known runs are computed here from the same numbers that draw the plan, so drawing and answer cannot drift.

```
  y (m, inside face 0)          x: 0 ............ 3 ........... 6 ............. 10
  6 ┌──────────────────────────────────────────────────────────────────────────┐  300 hatched external wall
    │               A║                    C┆   separating: cross leaf + hatch   │
  5 │                ║                     ┆══════════════════════════════════  │  (a cavity wall inside the
    │  fitting ////  ║                     ┆                                    │   outline: integral garage)
  3 │                ╠═══════ B ═══════════┆                                    │
    │  dim |-/-/-/-| ║   (one-way hatch)   ┆   E ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄  │  E, D: stud walls 200 apart,
  1 │  furniture ─── ║                     ┆   D ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄  │  a radiator in the gap
  0 └──────────────────────────────────────────────────────────────────────────┘
     A: crossed hatch block   B: one-way hatch block   C, D, E: stud (board lines 12.5 mm inside both faces)
```

Each trap is a bug the reader had on a real plan (W1.34, house v14):

| Trap | Bug it catches |
|---|---|
| C's faces broken in three, its board lines one long line each | a line judged by its midpoint: long board lines missed, a stud wall read as empty |
| D and E 200 apart, a radiator drawn by D's face | a wide pair over two walls kept as one wall (two walls counted once) |
| a dimension line with ticks across it, beside a furniture edge | ticks that cross a line read as hatch |
| extension lines square across from the dimension to the furniture | lines square across a band read as hatch |
| three diagonals bunched at one end of a fitting | a fitting's few strokes read as hatch |
| two masonry leaves side by side inside the outline | a cavity wall's leaves counted as two partitions |
"""
from __future__ import annotations

SCALE = 50
K = 1000 / SCALE                # paper mm per real metre
X0, Y0 = 30.0, 40.0             # paper mm of the inside face's corner
EXT = 0.3                       # external wall, m
IN_W, IN_H = 10.0, 6.0          # inside, m
T = 0.1                         # partition, m
BOARD = 0.0125                  # board line inside a stud face, m


def P(x, y):
    """Real metres from the inside corner to paper mm."""
    return X0 + x * K, Y0 + y * K


def L(x0, y0, x1, y1, solid=True):
    a, b = P(x0, y0), P(x1, y1)
    return (a[0], a[1], b[0], b[1], solid)


def rect(x0, y0, x1, y1):
    return [L(x0, y0, x1, y0), L(x1, y0, x1, y1), L(x1, y1, x0, y1), L(x0, y1, x0, y0)]


def hatch_h(y0, y1, x0, x1, step=0.15, back=False):
    """45 degree strokes face to face across a horizontal band, every `step` m; `back` the other way."""
    out, w, x = [], y1 - y0, x0
    while x + w <= x1:
        out.append(L(x, y0 + 0.002, x + w, y1 - 0.002, False) if not back else
                   L(x + w, y0 + 0.002, x, y1 - 0.002, False))
        x += step
    return out


def hatch_v(x0, x1, y0, y1, step=0.15, back=False):
    out, w, y = [], x1 - x0, y0
    while y + w <= y1:
        out.append(L(x0 + 0.002, y, x1 - 0.002, y + w, False) if not back else
                   L(x0 + 0.002, y + w, x1 - 0.002, y, False))
        y += step
    return out


def stud_h(y, x0, x1):
    """A horizontal stud wall centred on y: two faces and a board line just inside each."""
    a, b = y - T / 2, y + T / 2
    return [L(x0, a, x1, a), L(x0, b, x1, b), L(x0, a + BOARD, x1, a + BOARD), L(x0, b - BOARD, x1, b - BOARD)]


def text(t, x, y):
    """A text line at real metres (x, y), as read() gives it."""
    px, py = P(x, y)
    return {"text": t, "bbox": (px, py - 1.5, px + 2.0 * len(t), py + 1.5), "dir": (1, 0)}


def plan() -> dict:
    """The plan as read() leaves it: segs (paper mm, solid flag), words, text lines."""
    segs = []
    # external wall, 300 hatched, round the 10 x 6 m inside
    segs += rect(0, 0, IN_W, IN_H) + rect(-EXT, -EXT, IN_W + EXT, IN_H + EXT)
    segs += hatch_h(-EXT, 0, 0, IN_W) + hatch_h(IN_H, IN_H + EXT, 0, IN_W)
    segs += hatch_v(-EXT, 0, 0, IN_H) + hatch_v(IN_W, IN_W + EXT, 0, IN_H)
    # A: crossed hatch block at x = 3, inside face to inside face
    segs += [L(3 - T / 2, 0, 3 - T / 2, IN_H), L(3 + T / 2, 0, 3 + T / 2, IN_H)]
    segs += hatch_v(3 - T / 2, 3 + T / 2, 0, IN_H) + hatch_v(3 - T / 2, 3 + T / 2, 0, IN_H, back=True)
    # B: one-way hatch block at y = 3, A's face to C's face
    segs += [L(3 + T / 2, 3 - T / 2, 6 - T / 2, 3 - T / 2), L(3 + T / 2, 3 + T / 2, 6 - T / 2, 3 + T / 2)]
    segs += hatch_h(3 - T / 2, 3 + T / 2, 3 + T / 2, 6 - T / 2)
    # C: stud at x = 6, faces broken in three (at 1.5 and 4.5 m), board lines one long line each
    for y0, y1 in ((0, 1.5), (1.5, 4.5), (4.5, IN_H)):
        segs += [L(6 - T / 2, y0, 6 - T / 2, y1), L(6 + T / 2, y0, 6 + T / 2, y1)]
    segs += [L(6 - T / 2 + BOARD, 0, 6 - T / 2 + BOARD, IN_H), L(6 + T / 2 - BOARD, 0, 6 + T / 2 - BOARD, IN_H)]
    # D, E: stud walls at y = 1.0 and 1.3 (200 between faces), C's face to the inside face; a radiator by D's face
    segs += stud_h(1.0, 6 + T / 2, IN_W) + stud_h(1.3, 6 + T / 2, IN_W)
    segs += rect(7.0, 1.0 + T / 2 + 0.02, 8.0, 1.0 + T / 2 + 0.08)
    # separating: a cavity wall at y = 5, cross leaf and hatch leaf with a 150 cavity, C's face to the inside face
    for yc, back in ((4.9, False), (5.15, True)):
        segs += [L(6 + T / 2, yc - T / 2, IN_W, yc - T / 2), L(6 + T / 2, yc + T / 2, IN_W, yc + T / 2)]
        segs += hatch_h(yc - T / 2, yc + T / 2, 6 + T / 2, IN_W)
        if not back:
            segs += hatch_h(yc - T / 2, yc + T / 2, 6 + T / 2, IN_W, back=True)
    # not walls: a dimension line with ticks across it, extension lines square across, beside a furniture edge
    segs += [L(0.5, 1.0, 2.5, 1.0), L(0.5, 1.2, 2.5, 1.2)]
    for i in range(7):
        x = 0.5 + i * 0.3
        segs += [L(x - 0.05, 1.0 - 0.05, x + 0.05, 1.0 + 0.05), L(x, 1.0, x, 1.2)]
    # not a wall: a fitting, two lines 300 apart, three diagonals bunched at one end
    segs += [L(0.5, 4.0, 2.5, 4.0), L(0.5, 4.3, 2.5, 4.3)]
    segs += [L(0.6 + i * 0.1, 4.0, 0.9 + i * 0.1, 4.3) for i in range(3)]
    # the key: a swatch before each row's words
    kx, ky = IN_W + 2.0, 0.0
    lines = [text("KEY - Internal Partitions", kx, ky)]
    rows = (("100mm dense block (7.3N)", "cross"), ("100mm aircrete block (3.6N)", "hatch"),
            ("70 metal studs lined each side with 12.5 board", "board"))
    for i, (t, kind) in enumerate(rows):
        y = ky + 0.8 + i * 0.8
        x0s, x1s = kx, kx + 0.8
        ys0, ys1 = y - 0.06, y + 0.06
        segs += [L(x0s, ys0, x1s, ys0), L(x0s, ys1, x1s, ys1)]
        if kind == "board":
            segs += [L(x0s, ys0 + 0.02, x1s, ys0 + 0.02), L(x0s, ys1 - 0.02, x1s, ys1 - 0.02)]
        else:
            segs += hatch_h(ys0, ys1, x0s, x1s, step=0.1)
            if kind == "cross":
                segs += hatch_h(ys0, ys1, x0s, x1s, step=0.1, back=True)
        lines.append(text(t, x1s + 0.4, y))
    lines += [text("Ground Floor Plan", 4.0, IN_H + 1.5), text("Scale 1:50 @ A1", 4.0, IN_H + 2.0)]
    words = [((ln["bbox"][0] + ln["bbox"][2]) / 2, (ln["bbox"][1] + ln["bbox"][3]) / 2, ln["text"]) for ln in lines]
    return {"segs": segs, "words": words, "lines": lines}


# Known runs (m), from the numbers above: (side, kind) -> length
KNOWN = {
    ("internal", "cross"): IN_H,                                # A
    ("internal", "hatch"): (6 - T / 2) - (3 + T / 2),           # B: 2.9
    ("internal", "board"): IN_H + 2 * (IN_W - (6 + T / 2)),     # C + D + E: 6 + 2 x 3.95
    ("separating", "cross"): IN_W - (6 + T / 2),                # the cavity wall's cross leaf: 3.95
    ("separating", "hatch"): IN_W - (6 + T / 2),                # its hatch leaf: 3.95
}
KEY_ROWS = {"cross": ["100mm dense block (7.3N)"], "hatch": ["100mm aircrete block (3.6N)"],
            "board": ["70 metal studs lined each side with 12.5 board"]}
TOL_M = 0.05                    # a run is read between its faces' ends: within half a partition
