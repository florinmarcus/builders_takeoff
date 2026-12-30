"""The BIM model's rules on what is behind an outside wall, one function each (design: architecture/design/roof-space.md, "In the BIM model").

Each returns a `Refused` when it is broken, else None. A stretch is judged against its wall, that wall's windows and its other stretches.
"""
from __future__ import annotations

import math
from collections.abc import Sequence

from bim.bimmodel.elements import (
    BEHIND,
    Backing,
    BackingIn,
    Basis,
    Opening,
    OpeningIn,
    Refused,
    Wall,
)
from bim.bimmodel.rules import EPS, bad_geometry


def bad_backing(b: BackingIn) -> Refused | None:
    if b.behind not in BEHIND:
        return bad_geometry(f"What is behind a wall is one of three words, not '{b.behind}'.", {}, f"Behind: {', '.join(BEHIND)}.")
    if not (math.isfinite(b.start) and math.isfinite(b.end) and b.end > b.start + EPS):
        return bad_geometry("A stretch of a wall has no length.", {}, "Give where it starts and where it ends, in metres along the wall.")
    return None


def behind_on_outside(w: Wall) -> Refused | None:
    if w.external:
        return None
    return Refused("behind-on-outside", f"{w.id} is an inside wall: what is behind it is a room.", {}, (w.id,), "Say it of a wall that shuts its floor.")


def behind_in_wall(b: BackingIn, w: Wall, others: Sequence[Backing]) -> Refused | None:
    """Within the wall's axis, and over no other stretch of it."""
    if b.start < -EPS or b.end > w.length + EPS:
        return Refused("behind-in-wall", f"The stretch runs past the ends of {w.id}.", {"start": b.start, "end": b.end, "length": w.length}, (w.id,), "Measure it along the wall's axis, from its start.")
    for o in others:
        shared = min(b.end, o.end) - max(b.start, o.start)
        if shared > EPS:
            return Refused("behind-in-wall", f"The stretch and {o.id} share {shared:.3f} m of {w.id}.", {"shared": shared}, (o.id,), "One stretch, one word: end the one where the other starts.")
    return None


def behind_window(b: BackingIn, openings: Sequence[Opening]) -> Refused | None:
    """No roof space behind a window held."""
    for o in (o for o in openings if _window_in(o, b)):
        return Refused("behind-window", f"The window {o.id} stands in a stretch said to have the roof space behind it.", _ends(o), (o.id,), "Ask which it is.")
    return None


def window_behind(o: OpeningIn, backings: Sequence[Backing]) -> Refused | None:
    """The same rule for a window that comes after the stretch."""
    for b in (b for b in backings if _window_in(o, b)):
        return Refused("behind-window", f"The window stands in {b.id}, a stretch said to have the roof space behind it.", _ends(o), (b.id,), "Ask which it is.")
    return None


def _ends(o: OpeningIn | Opening) -> dict[str, float]:
    return {"start": o.offset.number, "end": o.offset.number + (o.width.number or 0.0)}


def _window_in(o: OpeningIn | Opening, b: BackingIn) -> bool:
    if o.kind != "window" or b.behind != "roof space" or o.offset.number is None:
        return False
    at = _ends(o)
    return at["start"] < b.end - EPS and at["end"] > b.start + EPS


def behind_not_said(b: BackingIn) -> Refused | None:
    """Not said is missing, and only that is; `basis-unanswered` then wants its question."""
    if (b.behind == "not said") == (b.basis is Basis.MISSING):
        return None
    return Refused("behind-not-said", f"What is behind the stretch is '{b.behind}', with the basis {b.basis.value}.", {}, (), "Not said is missing, with a question; what was seen is read by eye.")
