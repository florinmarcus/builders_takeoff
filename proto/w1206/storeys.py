"""W1.213 (scratch, not product): one set of outside walls per storey, in ONE BIM model. Plain code, no files, no AI.

Before, the ground floor's traced walls were stretched to their part's full height. Here each storey that has a
traced floor plan brings its own walls: a ground-floor wall is one storey high, an upper wall stands on its own
storey with that storey's height. A storey of a part that has no traced plan is still carried by the walls of the
traced storey below it (the old stretch, kept only there). Parts and their storey heights are the saved stage 1
reading; a part with no height read keeps the building's one height as a stand-in (ASSUMED, a question, counted).

The BIM model (design: architecture/design/bim-model.md, "Parts of a building"): a storey names its part, each part
has its own stack, a wall is checked against its own part's storey, and one floor closes across the parts.

Also here, all plain geometry in metres:
- `register`: an upper plan sits on its own page, so its walls are moved onto the ground floor's frame by the one
  shift that lays most upper wall length on ground-floor wall lines;
- `stands_on`: which ground-floor wall each upper wall stands on, and how much of it;
- `hang`: the saved openings put on the storey they belong to (by their height above the ground floor).
"""
from __future__ import annotations

import math

from bim.bimmodel import quantities as q
from bim.bimmodel.bimmodel import BimModel
from bim.bimmodel.elements import Basis, Source, StoreyIn, Value, WallIn

try:
    from . import heights as H
except ImportError:          # run as a script from this folder
    import heights as H

NO_PART = "(no part)"
MIN_STOREY = 1.0            # a storey read under this (a roof storey measured to the eaves) has no outside wall to trace
Q_UP = "upper wall's part or its storey height not read: the main part's storey height stands in, a marked guess"
Q_GROUP = "opening placed on the storey's set-back walls as a group, not on one wall"
Q_ABOVE = "a storey above this wall has no height read and no traced plan: the wall above it is not measured"
ON = 0.30                   # an upper wall stands on a ground-floor wall when their outer faces are this close in plan
EDGE = 0.30                 # slack along a wall and at its foot and head: the position is the AI's judgement
FREE = 0.50                 # a stretch of upper wall this long on no ground-floor wall is a set-back stretch
SRC = {0: "ground floor plan (plan.pdf)"}
HOW = ("outer face traced by the AI on the grid, measured by code from the vector lines; inner face = outer face "
       "offset by the wall thickness; height = its storey's height from the section")


def heights_of(part: dict | None) -> list[dict]:
    return H._heights(part) if part else []


def reaches(part: dict, s: int) -> bool:
    """True when the part has a storey number `s` (ground is 0) with a height read of at least MIN_STOREY."""
    hs = heights_of(part)
    return len(hs) > s and hs[s]["height_mm"] / 1000 >= MIN_STOREY


def carried(part: dict | None, s: int, traced: set[int]) -> tuple[float, Basis, int] | None:
    """Height of a wall traced on storey `s` of `part`: that storey's height plus the heights of the storeys above
    it that have no traced plan (up to the next traced one). Returns (metres, basis, storeys carried), or None when
    the part has no height read for storey `s`."""
    hs = heights_of(part)
    if len(hs) <= s:
        return None
    take = [hs[s]]
    for i in range(s + 1, len(hs)):
        if i in traced and hs[i]["height_mm"] / 1000 >= MIN_STOREY:
            break
        take.append(hs[i])
    bases = {H._basis(h) for h in take}
    basis = Basis.ASSUMED if Basis.ASSUMED in bases else (bases.pop() if len(take) == 1 else Basis.CALCULATED)
    return sum(h["height_mm"] for h in take) / 1000, basis, len(take)


def level(part: dict | None, s: int) -> float | None:
    """Storey `s`'s floor above the part's ground floor, metres: the sum of the heights below it."""
    hs = heights_of(part)
    return sum(h["height_mm"] for h in hs[:s]) / 1000 if len(hs) >= s else None


def storey_name(pid: str, s: int) -> str:
    return f"{pid} ground" if s == 0 else f"{pid} storey {s + 1}"


def add_part_storeys(bm: BimModel, pid: str, part: dict | None) -> dict[int, str]:
    """The part's own stack of storeys into the BIM model, ground first, each naming its part. A height the BIM
    model refuses (a top storey measured to the eaves under 2.0 m) is added as missing with a question, not forced.
    A part with no height read gets its ground storey with a missing height. Returns {storey number: what happened}."""
    out, lvl = {}, None
    hs = heights_of(part)
    for i, h in enumerate(hs or [None]):
        name = storey_name(pid, i)
        if h is not None:
            b = H._basis(h)
            ask = bm.ask(H.Q_HEIGHT, name, (name,)).id if b is Basis.ASSUMED else None
            lv = h.get("floor_level_mm")
            lv = lv / 1000 if isinstance(lv, (int, float)) else (lvl if lvl is not None else 0.0)
            r = bm.add_storey(StoreyIn(name, Value(lv, Basis.CALCULATED if i else b, None if i else ask),
                                       Value(h["height_mm"] / 1000, b, ask), H.SECTION, pid))
            lvl = lv + h["height_mm"] / 1000
            if r.accepted:
                out[i] = "added"
                continue
            why = f"{r.rule}: {r.message}"
        else:
            why, lv = "no height read", 0.0
        ask = bm.ask(H.Q_STOREY, name, (name,)).id
        r = bm.add_storey(StoreyIn(name, Value(lv, Basis.ASSUMED, ask), Value(None, Basis.MISSING, ask), H.SECTION, pid))
        out[i] = f"height missing ({why})" if r.accepted else f"refused {r.rule}: {r.message}"
    return out


def to_storey_model(parts: list[dict], floors: dict[int, dict], fallback_m: float | None, t_judged: bool = False,
                    stand_in: bool = True, before_close=None) -> dict:
    """All traced storeys into one BIM model. `floors[s]` is one storey's outline (ground is 0): `outer`, `inner`
    (corners, metres, wall i runs corner i to i + 1), `basis` ("measured" or "ai_point" per wall) and `parts` (the
    part id per wall). Returns the areas read back from the BIM model, per wall (`faces[(s, i)]`), per storey and in
    total, with what was refused and what is a marked guess. `stand_in` False (W1.215): a wall whose part or storey
    has no height read takes no height from the building or from another part; its height is missing, it has no
    area, and it is listed in `not_measured` with its length. And where a part has storeys left off above its last
    known one (`missing_above`, from levels.parts_for_model) with no traced plan of their own, the wall below keeps
    its own area but gets a question, and the wall above it is listed in `above_not_measured` with its length.
    `before_close` (W1.217): called as before_close(bm, faces) once every wall is in and before the floor closes (a
    closed storey takes no more elements, so openings go in here); what it returns comes back as `extra`, and the
    BIM model itself as `model`."""
    by_id = {p.get("id"): p for p in parts}
    traced = set(floors)
    main = H.main_part(parts)
    bm, storeys = BimModel(), {}

    def stack(pid):
        if pid not in storeys:
            storeys[pid] = add_part_storeys(bm, pid, by_id.get(pid))
        return storeys[pid]

    faces, refused, per_storey, not_measured, above = {}, [], {}, [], []
    total = fallback_area = axis0 = 0.0
    fallback_walls = no_area = ai_point = skipped = 0
    worst = Basis.CALCULATED
    for s in sorted(floors):
        f = floors[s]
        outer, inner, n = f["outer"], f["inner"], len(f["outer"])
        st = per_storey[s] = dict(walls=0, accepted=0, area=0.0, length=0.0, fallback_walls=0, ai_point=0, refused=0, refused_m=0.0)
        for i in range(n):
            a, b = outer[i], outer[(i + 1) % n]
            if math.dist(a, b) < 0.01:
                skipped += 1
                continue
            st["walls"] += 1
            pid = f["parts"][i] if f["parts"][i] in by_id else NO_PART
            cand = f"s{s}cand{i}"
            c = carried(by_id.get(pid), s, traced)
            where = s if c is not None else 0                 # a wall with no storey of its own sits on its part's ground storey
            done = stack(pid)
            if where not in done:                             # an upper wall of a part with no such storey: the ground one
                where = 0
            name = storey_name(pid, where)
            basis, ask = Basis.SCALED, None
            if t_judged:
                basis, ask = Basis.ASSUMED, bm.ask(H.Q_THICK, name, (cand,)).id
            if f["basis"][i] == "ai_point":
                basis, ask = Basis.ASSUMED, bm.ask(H.Q_FACE, name, (cand,)).id
            guess = c is None
            if c is not None:
                metres, hb, k = c
                hask = bm.ask(H.Q_HEIGHT, name, (cand,)).id if hb is Basis.ASSUMED else None
                top = len(heights_of(by_id.get(pid)))             # the first storey of this part with no height
                if not stand_in and by_id[pid].get("missing_above") and s + k == top and top not in traced:
                    bm.ask(Q_ABOVE, name, (cand,))
                    above.append(dict(storey=top, below=(s, i), part=pid, length=round(math.dist(a, b), 3)))
                height, spans = Value(metres, hb, hask), ("storeys" if k > 1 else None)
            elif stand_in and s == 0 and fallback_m is not None:   # the stand-in, as before: the building's one height
                height, spans = Value(fallback_m, Basis.ASSUMED, bm.ask(H.Q_FALLBACK, name, (cand,)).id), None
            elif stand_in and s > 0 and main is not None and carried(main, s, traced) is not None:
                height, spans = Value(carried(main, s, traced)[0], Basis.ASSUMED, bm.ask(Q_UP, name, (cand,)).id), None
            else:
                height, spans = Value(None, Basis.MISSING, bm.ask(H.Q_PART, name, (cand,)).id), None
            src = Source(SRC.get(s, f"floor plan of storey {s + 1}"), 1, HOW)
            r = bm.add_wall(WallIn(name, (a, b), (inner[i], inner[(i + 1) % n]), True, src, basis, None, ask, height, spans))
            if not r.accepted:
                refused.append(f"storey {s} {pid} {cand}: {r.rule}: {r.message}")
                st["refused"] += 1                                # left out of the areas: said, with its length
                st["refused_m"] = round(st["refused_m"] + math.dist(a, b), 2)
                continue
            st["accepted"] += 1
            w = bm.walls[r.id]
            if s == 0:
                axis0 += (math.dist(*w.face_a) + math.dist(*w.face_b)) / 2
            v = q.face_areas(bm, r.id)[0]
            faces[(s, i)] = dict(part=pid, length=round(math.dist(a, b), 3), height=q.wall_height(bm, r.id).number,
                                 area=v.number, guess=guess, ai_point=f["basis"][i] == "ai_point", id=r.id)
            if f["basis"][i] == "ai_point":
                ai_point += 1
                st["ai_point"] += 1
            if v.number is None:
                no_area += 1
                not_measured.append(dict(storey=s, wall=i, part=pid, length=round(math.dist(a, b), 3)))
                continue
            total += v.number
            st["area"] += v.number
            st["length"] += math.dist(a, b)
            if v.basis is Basis.ASSUMED:
                worst = Basis.ASSUMED
            if guess:
                fallback_walls += 1
                fallback_area += v.number
                st["fallback_walls"] += 1
    extra = before_close(bm, faces) if before_close else None
    grounds = [storey_name(pid, 0) for pid in storeys
               if any(w.storey == storey_name(pid, 0) for w in bm.walls.values())]
    close = bm.close_storey(grounds[0], tuple(grounds[1:])) if grounds else None
    closed = bool(close and close.accepted)
    centre = q.centre_line(bm, grounds[0]) if closed else None
    girth = q.outer_girth(bm, grounds[0]) if closed else None
    for st in per_storey.values():
        st["area"], st["length"] = round(st["area"], 2), round(st["length"], 2)
    return dict(faces=faces, per_storey=per_storey, storeys=storeys, refused=refused, skipped=skipped,
                gross=round(total, 2), gross_basis=worst.value, fallback_walls=fallback_walls,
                fallback_area=round(fallback_area, 2), walls_without_area=no_area, not_measured=not_measured,
                not_measured_m=round(sum(w["length"] for w in not_measured), 2), above_not_measured=above,
                above_not_measured_m=round(sum(w["length"] for w in above), 2), ai_point_walls=ai_point,
                axis_sum=round(axis0, 2), closed=closed,
                close_reason=None if closed or close is None else f"{close.rule}: {close.message}",
                centre_from_model=centre and centre.number and round(centre.number, 2),
                girth_from_model=girth and girth.number and round(girth.number, 2),
                questions=[(x.cause, x.storey, len(x.elements)) for x in bm.questions.values()], model=bm, extra=extra)


# ---- plan geometry: an upper plan onto the ground floor's frame -------------------------------------------------

def _walls(outer):
    n = len(outer)
    return [(outer[i], outer[(i + 1) % n]) for i in range(n) if math.dist(outer[i], outer[(i + 1) % n]) >= 0.05]


def _unit(a, b):
    L = math.dist(a, b)
    return (b[0] - a[0]) / L, (b[1] - a[1]) / L


def _overlap(u, g, tol=ON):
    """Length of wall `u` that lies on wall `g`'s line (parallel within 2 degrees, faces within `tol`), metres, and
    the stretch of `g` (from g's start) it covers."""
    du, dg = _unit(*u), _unit(*g)
    if abs(du[0] * dg[1] - du[1] * dg[0]) > 0.035:
        return 0.0, None
    off = [(p[0] - g[0][0]) * -dg[1] + (p[1] - g[0][1]) * dg[0] for p in u]
    if max(abs(o) for o in off) > tol:
        return 0.0, None
    t = sorted((p[0] - g[0][0]) * dg[0] + (p[1] - g[0][1]) * dg[1] for p in u)
    lo, hi = max(t[0], 0.0), min(t[1], math.dist(*g))
    return (hi - lo, (lo, hi)) if hi > lo else (0.0, None)


def cover(upper, ground, tol=ON):
    """Total length of the upper walls that stands on ground-floor walls. One upper wall may stand on several
    ground-floor walls in line (piers and steps break the ground floor's face); never more than its own length."""
    return sum(min(math.dist(*u), sum(_overlap(u, g, tol)[0] for g in ground)) for u in upper)


def register(upper_outer, ground_outer):
    """The shift (dx, dy) that lays most upper wall length on ground-floor wall lines, and the share of the upper
    length it covers. Each pair of parallel walls votes for the shift across their direction; the best shifts of two
    directions that are not parallel are combined and the fullest cover wins. (0, 0) is always tried."""
    up, gr = _walls(upper_outer), _walls(ground_outer)
    total = sum(math.dist(*u) for u in up)
    if not up or not gr or total == 0:
        return (0.0, 0.0), 0.0
    votes = {}                                        # direction (degrees, 0..180) -> {offset across it: weight}
    for u in up:
        du = _unit(*u)
        for g in gr:
            dg = _unit(*g)
            if abs(du[0] * dg[1] - du[1] * dg[0]) > 0.035:
                continue
            ang = round(math.degrees(math.atan2(dg[1], dg[0])) % 180 / 3) * 3 % 180
            nrm = (-math.sin(math.radians(ang)), math.cos(math.radians(ang)))
            d = (g[0][0] - u[0][0]) * nrm[0] + (g[0][1] - u[0][1]) * nrm[1]
            k = round(d / 0.05) * 0.05
            votes.setdefault(ang, {})
            votes[ang][k] = votes[ang].get(k, 0.0) + min(math.dist(*u), math.dist(*g))
    dirs = sorted(votes, key=lambda a: -sum(votes[a].values()))
    best, best_cover = (0.0, 0.0), cover(up, gr)
    for i, a in enumerate(dirs[:3]):
        for b in dirs[i + 1:4]:
            sin = math.sin(math.radians(b - a))
            if abs(sin) < 0.3:
                continue
            na = (-math.sin(math.radians(a)), math.cos(math.radians(a)))
            nb = (-math.sin(math.radians(b)), math.cos(math.radians(b)))
            for da in sorted(votes[a], key=lambda k: -votes[a][k])[:8]:
                for db in sorted(votes[b], key=lambda k: -votes[b][k])[:8]:
                    det = na[0] * nb[1] - na[1] * nb[0]       # solve shift . na = da, shift . nb = db
                    sx = (da * nb[1] - db * na[1]) / det
                    sy = (na[0] * db - nb[0] * da) / det
                    c = cover([((p[0] + sx, p[1] + sy), (r[0] + sx, r[1] + sy)) for p, r in up], gr)
                    if c > best_cover + 1e-6:
                        best, best_cover = (round(sx, 3), round(sy, 3)), c
    return best, round(best_cover / total, 3)


def shifted(outline, shift):
    return [(p[0] + shift[0], p[1] + shift[1]) for p in outline]


def stands_on(upper_outer, ground_outer):
    """Per upper wall i: (ground wall index it mostly stands on or None, metres of it that stand on any ground wall)."""
    n, m, out = len(upper_outer), len(ground_outer), {}
    for i in range(n):
        u = (upper_outer[i], upper_outer[(i + 1) % n])
        if math.dist(*u) < 0.05:
            continue
        best, most, on = None, 0.0, 0.0
        for j in range(m):
            g = (ground_outer[j], ground_outer[(j + 1) % m])
            if math.dist(*g) < 0.05:
                continue
            c = _overlap(u, g)[0]
            on += c
            if c > most:
                best, most = j, c
        out[i] = (best, round(min(on, math.dist(*u)), 3))
    return out


# ---- openings on the storey they belong to ----------------------------------------------------------------------

def storey_of(part: dict | None, mid: float) -> int:
    """The storey (ground 0) whose height range holds a point `mid` metres above the part's ground floor."""
    hs, lv = heights_of(part), 0.0
    for i, h in enumerate(hs):
        lv += h["height_mm"] / 1000
        if mid < lv:
            return i
    return max(len(hs) - 1, 0)


def hang(ops, ground, uppers, parts, main):
    """Put each sized opening on a wall of the storey it belongs to. Plain code; nothing is read again.

    `ops`: dicts with id, wall (the fixed ground-floor wall number, or None), width, height, along (m from that
    wall's start), base (m above the ground floor). `ground`: {fixed wall number: dict(key, a, b, part, height,
    in_model, top)} where a, b are the wall's ends in plan, `height` its own height in the BIM model and `top`
    True when no traced storey stands above its part. `uppers`: {s: {wall index: dict(key, a, b, height, in_model,
    on)}} with `on` the metres standing on a ground-floor wall. `parts`: {part id: part}; `main`: the main part.

    Returns (placed, group, refused): `placed` are openings with a wall `key`, their `along` and `base` in that
    wall, ready for openings.check; `group` are openings with no fixed wall, put on their storey's set-back
    stretches (upper wall that stands on no ground-floor wall) as a group, a marked guess; `refused` is (id, rule,
    reason)."""
    placed, group, refused = [], [], []
    for o in ops:
        if not o.get("width") or not o.get("height"):
            refused.append((o.get("id"), "opening-no-size", "no width or height was read"))
            continue
        base = o.get("base")
        g = ground.get(o.get("wall"))
        if o.get("wall") is not None and g is None:
            refused.append((o["id"], "opening-no-wall", f"wall {o['wall']} is not one of the fixed walls"))
            continue
        if g is not None:
            mid = None if base is None else base + o["height"] / 2
            if base is None or g["top"] or g["height"] is None or mid <= g["height"]:
                placed.append({**o, "wall": g["key"]})
                continue
            s = storey_of(parts.get(g["part"]), mid)
            if s not in uppers:
                placed.append({**o, "wall": g["key"]})          # no traced storey there: left on the wall below, to be checked
                continue
            d = _unit(g["a"], g["b"])
            p = (g["a"][0] + d[0] * (o.get("along") or 0.0), g["a"][1] + d[1] * (o.get("along") or 0.0))
            hit = None
            for i, u in uppers[s].items():
                du = _unit(u["a"], u["b"])
                if abs(du[0] * d[1] - du[1] * d[0]) > 0.035:
                    continue
                off = abs((p[0] - u["a"][0]) * -du[1] + (p[1] - u["a"][1]) * du[0])
                t = (p[0] - u["a"][0]) * du[0] + (p[1] - u["a"][1]) * du[1]
                if off <= ON and -EDGE <= t <= math.dist(u["a"], u["b"]) + EDGE and (hit is None or off < hit[0]):
                    hit = (off, i, t)
            if hit is None:
                refused.append((o["id"], "opening-no-wall-on-storey",
                                f"no traced wall of storey {s + 1} stands over wall {o['wall']} at {o.get('along')} m"))
                continue
            placed.append({**o, "wall": uppers[s][hit[1]]["key"], "along": round(hit[2], 3),
                           "base": round(base - (level(parts.get(g["part"]), s) or 0.0), 3)})
            continue
        s = storey_of(main, (base or 0.0) + o["height"] / 2) if base is not None else 0
        back = [u for u in uppers.get(s, {}).values() if u["in_model"] and u["height"] and free(u) >= FREE]
        if s == 0 or not back:
            refused.append((o["id"], "opening-no-wall", "no fixed wall named, and no set-back wall traced on its storey"))
            continue
        b2 = base - (level(main, s) or 0.0)
        if o["width"] > max(free(u) for u in back) + EDGE:
            refused.append((o["id"], "opening-wider", f"{o['width']:.2f} m wide: wider than any set-back stretch of storey {s + 1}"))
        elif b2 < -EDGE or b2 + o["height"] > max(u["height"] for u in back) + EDGE:
            refused.append((o["id"], "opening-above-wall", f"it does not fit between the foot and head of storey {s + 1}'s walls"))
        else:
            group.append({**o, "storey": s, "base": round(b2, 3), "question": Q_GROUP})
    return placed, group, refused


def free(u) -> float:
    """Metres of an upper wall that stand on no ground-floor wall: its set-back stretch."""
    return max(math.dist(u["a"], u["b"]) - u["on"], 0.0)


def group_net(areas: dict, group: list[dict]) -> tuple[float, list]:
    """Take the group-placed openings off their storey's set-back wall area: `areas` is {storey: area left on its
    set-back stretches}. An opening that no longer fits is refused. Returns (area taken off, refused)."""
    left, off, refused = dict(areas), 0.0, []
    for o in group:
        a = o["width"] * o["height"]
        if a > left.get(o["storey"], 0.0):
            refused.append((o["id"], "opening-overlap", f"no area left on storey {o['storey'] + 1}'s set-back walls"))
            continue
        left[o["storey"]] -= a
        off += a
    return round(off, 2), refused
