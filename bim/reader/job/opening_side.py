"""Which side of the house an elevation shows, and where along the drawing it lies (design:
architecture/design/heights-off-elevations.md, "Which side it shows"). Plain numbers in metres, no pixels, no AI: one side, one
place, or it is asked.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from statistics import median

from bim.reader.job.opening_heights import TICKS_M, Opening, Pt, Side

LEAST = 3                # openings with a frame of their own
SHARE = 2 / 3            # of the side's openings
WIDTH_M = 0.2


@dataclass(frozen=True)
class Frame:
    """An upright frame on the drawing: along it and up it."""
    left: float
    right: float
    foot: float
    head: float


@dataclass(frozen=True)
class Fit:
    side: str
    shift: float
    mirror: bool
    openings: tuple[str, ...]


@dataclass(frozen=True)
class Where:
    """`side` None: asked, and `why`."""
    side: str | None
    shift: float | None
    fits: tuple[Fit, ...]
    why: str = ""


def where(frames: Sequence[Frame], sides: Mapping[str, tuple[Pt, Sequence[Opening]]]) -> Where:
    """`sides`: by name, the way its walls face and the openings an elevation of it can show, all storeys on one set of axes."""
    fits = tuple(f for name, (out, openings) in sides.items() for mirror in (False, True) for f in _fits(name, out, openings, mirror, frames))
    if len(fits) == 1 and not fits[0].mirror:
        return Where(fits[0].side, fits[0].shift, fits)
    if not fits:
        return Where(None, None, fits, "No side of the house has its openings where this drawing has frames.")
    if all(f.mirror for f in fits):
        return Where(None, None, fits, "Only a mirror image of the plan fits this drawing.")
    return Where(None, None, fits, "More than one side or place fits this drawing" + (", or a mirror image." if any(f.mirror for f in fits) else "."))


@dataclass(frozen=True)
class _Plan:
    id: str
    storey: int
    left: float
    right: float


def _fits(name: str, out: Pt, openings: Sequence[Opening], mirror: bool, frames: Sequence[Frame]) -> list[Fit]:
    """Every place where the side fits, the best first; of places that overlap, one."""
    side, plan = Side(out, 0.0), []
    for o in openings:
        a, b = sorted((-1 if mirror else 1) * side.at(p) for p in o.jambs)
        plan.append(_Plan(o.id, o.storey, a, b))
    need = max(LEAST, SHARE * len(plan))
    shifts = sorted({round((f.left + f.right - o.left - o.right) / 2, 2) for o in plan for f in frames if abs(f.right - f.left - o.right + o.left) <= WIDTH_M})
    found = []
    for shift in shifts:
        pairs = {o: [f for f in frames if _there(o, f, shift)] for o in plan}
        if sum(1 for x in pairs.values() if x) < need:
            continue
        got = _in_order(pairs)
        if len(got) >= need:
            off = [((f.left + f.right - o.left - o.right) / 2) - shift for o, f in got.items()]
            found.append((-len(got), median(map(abs, off)), shift + median(off), tuple(o.id for o in got)))
    kept: list[Fit] = []
    for _, _, shift, ids in sorted(found):
        if all(abs(shift - k.shift) >= 2 * TICKS_M for k in kept):
            kept.append(Fit(name, shift, mirror, ids))
    return kept


def _there(o: _Plan, f: Frame, shift: float) -> bool:
    a, b = f.left - o.left - shift, f.right - o.right - shift
    return abs(a) <= TICKS_M and abs(b) <= TICKS_M and abs(b - a) <= WIDTH_M


def _in_order(pairs: Mapping[_Plan, Sequence[Frame]]) -> dict[_Plan, Frame]:
    """The most openings that can have a frame when each storey's frames stand wholly over those of the storey below. Of an
    opening's frames, the one nearest its width."""
    cuts = [float("-inf"), *sorted({f.head for x in pairs.values() for f in x})]
    best: dict[float, dict[_Plan, Frame]] = {float("-inf"): {}}                  # by the height reached so far
    for storey in sorted({o.storey for o in pairs}):
        here = {o: x for o, x in pairs.items() if o.storey == storey}
        after = dict(best)
        for low, sofar in best.items():
            for high in cuts:
                if high <= low:
                    continue
                got = dict(sofar)
                for o, x in here.items():
                    if can := [f for f in x if f.foot >= low and f.head <= high]:
                        got[o] = min(can, key=lambda f, o=o: abs(f.right - f.left - o.right + o.left))   # type: ignore[misc]
                if len(got) > len(after.get(high, {})):
                    after[high] = got
        best = after
    return max(best.values(), key=len)


__all__ = ["Fit", "Frame", "Where", "where"]
