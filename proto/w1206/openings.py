"""W1.210 (scratch): outside-wall openings, plain code only, no files and no AI here.

The AI finds each opening (window or outside door) on an elevation and names the fixed wall it sits in. This module
does the rest:

- `size`: the opening's width and height. A printed size that code finds in the sheet's own text comes first
  (PRINTED); else the size code measures on the elevation's vector lines around the AI's box (SCALED), unless the
  view shows the wall at an angle (`skew`); else the AI's read size is kept as ASSUMED with a question.
- `check`: what the BIM model validator would check once it has an add for windows and doors (it has none yet, so in
  this scratch step the deduction happens beside the BIM model): the opening is in a wall the BIM model holds, it is
  narrower than the wall is long, it sits between the wall's foot and its head, and two openings in one wall do not
  overlap. One that fails is refused with a reason, never dropped silently.
- `net`: net wall area = the BIM model's face area less the accepted openings in that wall.

All lengths in metres. Tolerances are named below; they are loose on purpose where a position is the AI's judgement.
"""
import re

SNAP = 0.20        # an opening's drawn edge is looked for this far either side of the AI's box edge
END = 0.30         # a drawn edge may run this far past the box at either end (a longer line is a course or a sill band)
COVER = 0.80       # and must cover this share of the box side
EDGE = 0.30        # slack on the wall's ends, foot and head: the position along the wall is the AI's judgement
LAP = 0.30         # two openings overlap when they share more than this in both directions
SKEW = 0.15        # a box this much narrower than the read width is a foreshortened view: not measured there
ANGLE = 0.02       # a line this close to upright or level (dy/dx) counts as an edge


def snap(box, lines):
    """The opening's size from the elevation's vector lines. `box` is the AI's (x0, y0, x1, y1), `lines` are
    ((x, y), (x, y)) segments in the same metres. Each box edge takes the outermost drawn line that lies within SNAP
    of it, covers COVER of that side and does not run more than END past it. All four found: (width, height); else
    None (the size is then not measured by code)."""
    x0, y0, x1, y1 = min(box[0], box[2]), min(box[1], box[3]), max(box[0], box[2]), max(box[1], box[3])
    w, h = x1 - x0, y1 - y0
    if w <= 0 or h <= 0:
        return None
    ups, levels = [], []
    for (ax, ay), (bx, by) in lines:
        dx, dy = abs(bx - ax), abs(by - ay)
        if dy > 0 and dx <= ANGLE * dy:
            lo, hi = min(ay, by), max(ay, by)
            if lo >= y0 - END and hi <= y1 + END and min(hi, y1) - max(lo, y0) >= COVER * h:
                ups.append((ax + bx) / 2)
        elif dx > 0 and dy <= ANGLE * dx:
            lo, hi = min(ax, bx), max(ax, bx)
            if lo >= x0 - END and hi <= x1 + END and min(hi, x1) - max(lo, x0) >= COVER * w:
                levels.append((ay + by) / 2)
    left = [x for x in ups if abs(x - x0) <= SNAP]
    right = [x for x in ups if abs(x - x1) <= SNAP]
    top = [y for y in levels if abs(y - y0) <= SNAP]
    bottom = [y for y in levels if abs(y - y1) <= SNAP]
    if not (left and right and top and bottom):
        return None
    return round(max(right) - min(left), 3), round(max(bottom) - min(top), 3)


def printed_ok(text, w_mm, h_mm):
    """True when both numbers of a printed size stand in the sheet's own text as whole numbers."""
    if not w_mm or not h_mm:
        return False
    nums = set(re.findall(r"(?<![\d.])\d{3,5}(?![\d.])", text or ""))
    return str(int(w_mm)) in nums and str(int(h_mm)) in nums


def skew(o):
    """True when the AI's box is much narrower than the width it read: the wall stands at an angle to the view (a
    splayed bay face), so the elevation shows the opening foreshortened and its width cannot be measured there."""
    b, w = o.get("box"), o.get("width_mm")
    return bool(b and w and abs(b[2] - b[0]) < (1 - SKEW) * w / 1000)


def size(o, lines=None, text=None):
    """(width_m, height_m, basis, how) for one opening as the AI gave it. Basis: printed, scaled or assumed."""
    p = o.get("printed") or {}
    if text is not None and printed_ok(text, p.get("width_mm"), p.get("height_mm")):
        return p["width_mm"] / 1000, p["height_mm"] / 1000, "printed", "printed size, found by code in the sheet's text"
    s = snap(o["box"], lines) if lines is not None and o.get("box") and not skew(o) else None
    if s:
        return s[0], s[1], "scaled", "measured by code on the elevation's drawn lines"
    if o.get("width_mm") and o.get("height_mm"):
        return o["width_mm"] / 1000, o["height_mm"] / 1000, "assumed", "the AI's read size, not checked by code: a question"
    if o.get("box") and not skew(o):
        b = o["box"]
        return round(abs(b[2] - b[0]), 3), round(abs(b[3] - b[1]), 3), "assumed", "the AI's box on the elevation: a question"
    return None, None, "missing", "no size read"


def check(openings, walls):
    """Accept or refuse each opening. `openings`: dicts with id, wall, width, height (m), along (m, the opening's
    middle from the wall's start) and base (m, its foot above the wall's foot); `walls`: {number: {"length": m,
    "height": m or None, "in_model": bool}}. Returns (accepted, refused): refused is a list of (id, rule, reason)."""
    accepted, refused, placed = [], [], {}
    for o in openings:
        w = walls.get(o.get("wall"))
        why = None
        if o.get("width") is None or o.get("height") is None or o["width"] <= 0 or o["height"] <= 0:
            why = ("opening-no-size", "no width or height was read")
        elif w is None:
            why = ("opening-no-wall", f"wall {o.get('wall')} is not one of the fixed walls")
        elif not w.get("in_model"):
            why = ("opening-wall-refused", f"wall {o['wall']} is not in the BIM model (refused or not measured)")
        elif o["width"] > w["length"] + EDGE:
            why = ("opening-wider", f"{o['width']:.2f} m wide in a wall {w['length']:.2f} m long")
        elif w.get("height") is None:
            why = ("opening-wall-no-height", f"wall {o['wall']} has no height, so no area to take it from")
        elif o.get("base") is None or o.get("along") is None:
            why = ("opening-no-place", "no position in the wall was read")
        elif o["base"] < -EDGE:
            why = ("opening-below-wall", f"its foot is {-o['base']:.2f} m below the wall's foot")
        elif o["base"] + o["height"] > w["height"] + EDGE:
            why = ("opening-above-wall", f"its head is at {o['base'] + o['height']:.2f} m, the wall is {w['height']:.2f} m high "
                                         "(a roof window or a dormer is not in the wall)")
        elif o["along"] - o["width"] / 2 < -EDGE or o["along"] + o["width"] / 2 > w["length"] + EDGE:
            why = ("opening-off-wall", f"it runs past the end of wall {o['wall']} ({w['length']:.2f} m long)")
        else:
            box = (o["along"] - o["width"] / 2, o["base"], o["along"] + o["width"] / 2, o["base"] + o["height"])
            for other, b in placed.get(o["wall"], []):
                if min(box[2], b[2]) - max(box[0], b[0]) > LAP and min(box[3], b[3]) - max(box[1], b[1]) > LAP:
                    why = ("opening-overlap", f"it overlaps opening {other} in wall {o['wall']}")
                    break
            if why is None:
                placed.setdefault(o["wall"], []).append((o["id"], box))
        if why:
            refused.append((o.get("id"), *why))
        else:
            accepted.append(o)
    return accepted, refused


def net(wall_areas, accepted):
    """Net area per wall and in total: each wall's face area (from the BIM model) less its accepted openings. An
    opening is never taken from another wall; a wall cannot go below zero (the rest is reported as `over`)."""
    per, over = {}, 0.0
    for n, a in wall_areas.items():
        if a is None:
            continue
        cut = sum(o["width"] * o["height"] for o in accepted if o["wall"] == n)
        if cut > a:
            over += cut - a
            cut = a
        per[n] = round(a - cut, 3)
    opening = sum(o["width"] * o["height"] for o in accepted if wall_areas.get(o["wall"]) is not None) - over
    return dict(per_wall=per, net=round(sum(per.values()), 2), openings=round(opening, 2), over=round(over, 2))
