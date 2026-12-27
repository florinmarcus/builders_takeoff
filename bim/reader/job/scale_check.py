"""Is a plan drawn at the scale its sheet states? The page against the paper size, and the printed dimensions against the lines they stand on
(drawing reader, a whole job, step 2). Plain code, no AI. Design: architecture/design/bim-reader-job.md, "The drawing list as built".
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from bim.reader.job.level_finders.dimensions import dimension_marks
from bim.reader.job.level_finders.runs import ACROSS, UP
from bim.reader.job.level_sheet import LevelSheet
from bim.reader.job.titles import SCALES

FIT_PCT = 1.0
FEWEST = 3                     # dimensions that must agree
SHARE = 0.15                   # of all, and twice as many as agree on any other scale: levels, areas and notes are read as dimensions too
SHORT_MM = 10.0                # on paper: a shorter one cannot tell scales 1% apart
STRANGE = 5                    # so many must agree on a scale nobody uses, or on another than the sheet states, and half of all
STOPS_MM = 6.0                 # on paper: a dimension line may stop short of what it measures, the same bit each time
SAME_MM = 0.2


Dim = tuple[float, float]


@dataclass(frozen=True)
class ScaleSaid:
    scale: float | None         # what the reader measures at
    how: str                    # checked, stated, from the dimensions, none
    stated: int | None
    fit: int                    # dimensions that fit `scale`
    of: int                     # dimensions long enough to tell
    paper: str                  # what the page is
    doubts: tuple[str, ...] = ()


def dimensions(sheet: LevelSheet) -> list[Dim]:
    """Each printed dimension long enough to tell: its number, mm, and the length of its line on paper."""
    return [(m.metres * 1000, m.hi - m.lo) for axis in (ACROSS, UP) for m in dimension_marks(sheet, axis) if m.hi - m.lo >= SHORT_MM and m.metres > 0]


def _fitting(values: Sequence[Dim], scale: float) -> list[int]:
    """Which dimensions fit a scale: the line is as long as its number says; or, on a sheet whose lines stop short of the walls, too short by the
    same bit of paper on short and long ones alike, which only the true scale gives."""
    best = [i for i, (real, paper) in enumerate(values) if abs(real / paper / scale - 1) <= FIT_PCT / 100]
    short = [real / scale - paper for real, paper in values]
    for bit in short:
        if SAME_MM < bit <= STOPS_MM:
            same = [i for i, b in enumerate(short) if abs(b - bit) <= SAME_MM]
            long = [values[i][1] for i in same]
            if len(same) > len(best) and max(long) >= 2 * min(long) and 2 * len(same) >= len(values):
                best = same
    return best


def fits(values: Sequence[Dim], scale: float) -> int:
    """How many dimensions fit a scale."""
    return len(_fitting(values, scale))


def stated_for(scales: Sequence[tuple[int, str]], paper: str) -> int | None:
    """The one scale a sheet states; of '1:50 @ A1, 1:100 @ A3' the one for this page. None: none, or several."""
    here = {n for n, size in scales if size and size == paper} or {n for n, _ in scales}
    return next(iter(here)) if len(here) == 1 else None


def _clear(values: Sequence[Dim], scale: float, least: int, share: float) -> bool:
    """Whether the dimensions settle a scale: enough of them all fit it, and of the rest no more than half as many agree on another."""
    fit = set(_fitting(values, scale))
    rest = [v for i, v in enumerate(values) if i not in fit]
    others = max((sum(abs(real / paper / s - 1) <= FIT_PCT / 100 for real, paper in rest) for s in {*SCALES, *(real / paper for real, paper in rest)}), default=0)
    return len(fit) >= least and len(fit) >= share * len(values) and 2 * others <= len(fit)


def check(values: Sequence[Dim], scales: Sequence[tuple[int, str]], paper: str, size: str) -> ScaleSaid:
    """`size`: the paper size the sheet states. No doubts: the dimensions settle it, whatever the sheet and its paper say."""
    stated = stated_for(scales, paper)
    usual = max(SCALES, key=lambda s: (fits(values, s), s == stated, -s))
    odd, many = _most(values)
    best, count = (usual, fits(values, usual))
    if many >= STRANGE and 2 * many >= len(values) and many > 2 * count:
        best, count = (int(odd) if odd == int(odd) else round(odd, 1)), many
    if stated and _clear(values, stated, FEWEST, SHARE):
        return ScaleSaid(stated, "checked", stated, fits(values, stated), len(values), paper)
    against = bool(stated) or best not in SCALES
    if _clear(values, best, STRANGE if against else FEWEST, 0.5 if against else SHARE):
        return ScaleSaid(best, "from the dimensions", stated, count, len(values), paper)
    doubts = []
    if len({n for n, _ in scales}) > 1 and stated is None:
        doubts.append("the sheet states more than one scale for this drawing")
    sizes = {s for n, s in scales if n == stated and s} or ({size} if size else set())
    if sizes and paper not in sizes:
        doubts.append(f"the sheet says {' or '.join(sorted(sizes))} and the page is {paper or 'no A size'}")
    if not sizes and not paper:
        doubts.append("the page is no A size and the sheet does not say what size it was drawn for")
    if stated:
        doubts.append(f"the stated 1:{stated} could not be checked: {len(values)} dimensions read, {fits(values, stated)} agree" + (f"; {count} fit 1:{best}" if count >= FEWEST and best != stated else ""))
        return ScaleSaid(stated, "stated", stated, fits(values, stated), len(values), paper, tuple(doubts))
    if count >= FEWEST:
        doubts.append(f"{count} of {len(values)} printed dimensions fit 1:{best}, and the sheet states no one scale")
        return ScaleSaid(best, "from the dimensions", None, count, len(values), paper, tuple(doubts))
    doubts.append("no scale is stated that we can read, and the dimensions do not give one")
    return ScaleSaid(None, "none", None, 0, len(values), paper, tuple(doubts))


def _most(values: Sequence[Dim]) -> tuple[float, int]:
    """The scale most dimensions agree on, whatever it is."""
    ratios = [real / paper for real, paper in values]

    def near(s: float) -> int:
        return sum(abs(r / s - 1) <= FIT_PCT / 100 for r in ratios)
    best = max(ratios, key=near, default=0.0)
    return (best, near(best)) if best else (0.0, 0)


__all__ = ["ScaleSaid", "check", "dimensions", "fits", "stated_for"]
