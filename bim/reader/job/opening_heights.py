"""Heights of windows and outside doors off an elevation: where each stands on it, which openings share a strip, and the checks
on what two blind looks named (design: architecture/design/heights-off-elevations.md). Plain numbers in metres, no pixels, no AI.

Along the drawing x runs to the right, up it y runs up from any level the drawing's own. Nothing here is sure: a height that
comes out is assumed, and has its question.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

Pt = tuple[float, float]

AGREE_M = 0.025              # two looks, two distances, a printed size: apart by no more
TICKS_M = 0.2                # a frame's side stands this near its tick
ONE_STRIP_M = 0.12           # openings over each other share a strip when both jambs are this near
NEAR_GROUND_M = 0.3          # on the lowest storey, a foot this low needs the floor line, whatever the opening is
OVER_FLOOR_M, UNDER_FLOOR_M = 0.1, 0.3
HEIGHT_M = (0.3, 4.5)
NEARER_M = 0.5               # a wall this much nearer to who looks stands before an opening


@dataclass(frozen=True)
class Side:
    """One side of the house as an elevation shows it. `out`: the way its walls face on plan, of any length. `shift` is added
    to a place along it. Left and right follow from `out`, as seen from outside."""
    out: Pt
    shift: float

    def at(self, p: Pt) -> float:
        x, y = self.out
        return self.shift + (-y * p[0] + x * p[1]) / (x * x + y * y) ** 0.5


@dataclass(frozen=True)
class Opening:
    """An opening held on plan: its two jambs, and `storey`, counted from 0 at the lowest."""
    id: str
    storey: int
    door: bool
    jambs: tuple[Pt, Pt]


def covered(o: Opening, side: Side, walls: Sequence[tuple[Pt, Pt]]) -> bool:
    """An outside wall of its own storey stands before some of it, so the elevation cannot show it whole: it has no strip, it is listed."""
    x, y = side.out
    far = (x * x + y * y) ** 0.5
    left, right = sorted(side.at(p) for p in o.jambs)
    near = max((x * p[0] + y * p[1]) / far for p in o.jambs) + NEARER_M
    for a, b in walls:
        (u, d), (v, e) = sorted((side.at(p), (x * p[0] + y * p[1]) / far) for p in (a, b))
        lo, hi = max(u, left), min(v, right)
        if hi - lo > AGREE_M and max(d + (e - d) * (t - u) / (v - u) for t in (lo, hi)) > near:
            return True
    return False


@dataclass(frozen=True)
class Strip:
    """A stretch of the elevation, from the ground up. `openings`: those the plans have there, from the bottom up."""
    id: str
    left: float
    right: float
    openings: tuple[Opening, ...]


@dataclass(frozen=True)
class Seen:
    """What a look named for one opening: numbers of lines, 1 the topmost. `part`: some of it is hidden. `door`: it looks like one."""
    head: int | None
    foot: int | None
    part: bool = False
    arched: bool = False
    door: bool = False


@dataclass(frozen=True)
class Height:
    """`sill`: the foot above the floor line, None where no floor line is known."""
    opening: str
    height: float
    sill: float | None
    arched: bool
    why: str = "read by eye off an elevation: is it right?"


@dataclass(frozen=True)
class Asked:
    openings: tuple[str, ...]
    rule: str
    why: str


@dataclass(frozen=True)
class Settled:
    heights: tuple[Height, ...]
    asked: tuple[Asked, ...]


def strips(openings: Sequence[Opening], side: Side) -> tuple[Strip, ...]:
    """Every opening is in one strip, from left to right along the drawing."""
    groups: list[tuple[float, float, list[Opening]]] = []
    for o in sorted(openings, key=lambda o: (o.storey, o.id)):
        left, right = sorted(side.at(p) for p in o.jambs)
        for a, b, group in groups:
            if abs(a - left) <= ONE_STRIP_M and abs(b - right) <= ONE_STRIP_M and all(x.storey != o.storey for x in group):
                group.append(o)
                break
        else:
            groups.append((left, right, [o]))
    return tuple(Strip(f"S{n}", a, b, tuple(group)) for n, (a, b, group) in enumerate(sorted(groups, key=lambda g: g[:2]), 1))


def carried(floor: float, section: Mapping[str, float], elevation: Mapping[str, float]) -> float | None:
    """The floor line of a section, on an elevation. Both name levels drawn on them, `ground` among them. None: fewer than two
    distances from the ground are drawn on both, or one differs."""
    both = sorted((section.keys() & elevation.keys()) - {"ground"})
    if len(both) < 2 or "ground" not in section or "ground" not in elevation:
        return None
    if any(abs((section[k] - section["ground"]) - (elevation[k] - elevation["ground"])) > AGREE_M for k in both):
        return None
    return elevation["ground"] + floor - section["ground"]


def beside(printed: float, read: float) -> str | None:
    """A question where a printed height and the one read differ. The printed one stays."""
    return f"printed {printed:.3f} m, drawn {read:.3f} m: which is right?" if abs(printed - read) > AGREE_M else None


@dataclass(frozen=True)
class _Found:
    """An opening whose two lines hold: `sides` are its frame's, along the drawing; an arch with no frame seen (`seen`) has the plan's own."""
    opening: Opening
    head: float
    foot: float
    sides: tuple[float, float]
    arched: bool
    door: bool                   # by the plan or by either look
    seen: bool


Sides = Mapping[tuple[str, int, int], tuple[float, float] | None]


def settle(strip_list: Sequence[Strip], levels: Mapping[str, Sequence[float]], looks: tuple[Mapping[str, Sequence[Seen]], Mapping[str, Sequence[Seen]]],
           sides: Sides, floors: Mapping[int, float], ground: float,
           own: Mapping[str, float] | None = None) -> Settled:
    """`levels`: by strip, the height of each numbered line. `sides`: by strip, head and foot, the frame's two sides, or None
    where the ring does not close. `floors`: by storey, its floor line on this elevation, where known; `own`: by opening, where its room has another level,
    such as a garage. All of one elevation."""
    asked: list[Asked] = []
    found: list[_Found] = []
    for s in strip_list:
        got = _strip(s, levels[s.id], looks[0].get(s.id), looks[1].get(s.id), sides)
        for x in [got] if isinstance(got, Asked) else got:
            (asked if isinstance(x, Asked) else found).append(x)  # type: ignore[arg-type]
    if missing := [i for a in asked if a.rule == "not-found" for i in a.openings]:
        if not _only_here([f for f in found if f.seen], strip_list):
            every = tuple(o.id for x in strip_list for o in x.openings)
            return Settled((), (Asked(every, "side", f"No opening is drawn where the plans have {', '.join(missing)}: is this the right side of the house?"),))
    twice = {f.opening.id for f in found for h in found if f is not h and _same_frame(f, h)}
    heights: list[Height] = []
    for f in found:
        got2 = Asked((f.opening.id,), "one-frame", "One frame is drawn where the plans have two openings.") if f.opening.id in twice else _height(f, floors, ground, own or {})
        (asked if isinstance(got2, Asked) else heights).append(got2)  # type: ignore[arg-type]
    return Settled(tuple(heights), tuple(asked))


def _strip(s: Strip, levels: Sequence[float], a: Sequence[Seen] | None, b: Sequence[Seen] | None, sides: Sides) -> Asked | list[_Found | Asked]:
    ids = tuple(o.id for o in s.openings)
    if a is None or b is None:
        return Asked(ids, "not-looked", "A look gave no answer.")
    if not a and not b:
        return Asked(ids, "not-found", "No opening is drawn where the plans have it.")
    if len(a) != len(ids) or len(b) != len(ids):
        return Asked(ids, "number", f"The plans have {len(ids)} here, the looks saw {len(a)} and {len(b)}.")
    out: list[_Found | Asked] = []
    under = float("-inf")
    for o, x, y in zip(s.openings, a, b, strict=True):
        got = _one(s, o, levels, x, y, sides)
        if isinstance(got, _Found):
            if got.foot < under:
                return Asked(ids, "order", "The openings named lie over each other.")
            under = got.head
        out.append(got)
    return out


def _one(s: Strip, o: Opening, levels: Sequence[float], a: Seen, b: Seen, sides: Sides) -> _Found | Asked:
    def no(rule: str, why: str) -> Asked:
        return Asked((o.id,), rule, why)

    if a.part or b.part:
        return no("hidden", "Its head or its foot is behind something.")
    if a.head is None or a.foot is None or b.head is None or b.foot is None:
        return no("no-line", "No line stands at its head or its foot.")
    if not all(1 <= x.head < x.foot <= len(levels) for x in (a, b)):  # type: ignore[operator]
        return no("no-line", "A look named a line that is not there, or a foot over its head.")
    at = [(levels[a.head - 1], levels[b.head - 1]), (levels[a.foot - 1], levels[b.foot - 1])]
    if any(abs(p - q) > AGREE_M for p, q in at):
        return no("looks-apart", "The two looks named different lines.")
    if a.arched != b.arched:
        return no("arch", "One look saw an arch, the other did not.")
    rings = [sides.get((s.id, x.head, x.foot)) for x in (a, b)]  # type: ignore[arg-type]
    if any(r is None for r in rings) and not a.arched:            # an arch has no uprights up to its crown
        return no("ring", "The frame's sides do not run from the head named to the foot named: a sill or a lintel?")
    ring = next((r for r in rings if r), (s.left, s.right))
    if abs(ring[0] - s.left) > TICKS_M or abs(ring[1] - s.right) > TICKS_M:
        return no("place", "The frame drawn does not stand where the plan has it.")
    (h1, h2), (f1, f2) = at
    return _Found(o, (h1 + h2) / 2, (f1 + f2) / 2, ring, a.arched, o.door or a.door or b.door, any(rings))


def _only_here(found: Sequence[_Found], strip_list: Sequence[Strip]) -> bool:
    """The frames found, two at least, stand on the plan's openings in this place only: the whole side slid along fits nowhere else."""
    plan = [(o.storey, s.left, s.right) for s in strip_list for o in s.openings]
    if len(found) < 2:
        return False
    first = found[0]
    for storey, left, _ in plan:
        by = left - first.sides[0]
        if storey != first.opening.storey or abs(by) <= TICKS_M:
            continue
        if all(any(n == f.opening.storey and abs(f.sides[0] + by - a) <= TICKS_M and abs(f.sides[1] + by - b) <= TICKS_M for n, a, b in plan) for f in found):
            return False
    return True


def _same_frame(a: _Found, b: _Found) -> bool:
    return all(abs(p - q) <= 2 * AGREE_M for p, q in ((a.head, b.head), (a.foot, b.foot), *zip(a.sides, b.sides, strict=True)))


def _height(f: _Found, floors: Mapping[int, float], ground: float, own: Mapping[str, float]) -> Height | Asked:
    o = f.opening

    def no(rule: str, why: str) -> Asked:
        return Asked((o.id,), rule, why)

    floor, above = own.get(o.id, floors.get(o.storey)), floors.get(o.storey + 1)
    if floor is None and (f.door or (o.storey == 0 and f.foot - ground < NEAR_GROUND_M)):
        return no("floor-line", "It reaches down to the floor, and no floor line is known on this elevation.")
    if (above is not None and f.head > above) or (floor is not None and f.head <= floor):
        return no("storey", "It is not drawn between its own floor and the next.")
    if floor is not None and (f.foot < floor - UNDER_FLOOR_M or (f.door and f.foot > floor + OVER_FLOOR_M)):
        return no("foot", "Its foot is far from its floor line.")
    foot = f.foot if floor is None or (not f.door and f.foot > floor) else floor
    height = f.head - foot
    if not HEIGHT_M[0] <= height <= HEIGHT_M[1]:
        return no("size", f"{height:.2f} m is no height of an opening.")
    why = "read by eye off an elevation, to the crown of its arch: how much is the arch?" if f.arched else Height.why
    return Height(o.id, height, None if floor is None else foot - floor, f.arched, why)
