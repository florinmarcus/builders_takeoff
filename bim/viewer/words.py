"""Plain words for the viewer: how a number is known, what a room is used for (design: architecture/design/viewer.md). A word here moves no number."""
from __future__ import annotations

import json
import re
from collections.abc import Iterable
from functools import cache
from pathlib import Path

from bim.bimmodel import Basis, Value
from bim.joblist import height_said as hs
from bim.joblist.held import Held

FROM = {
    Basis.DIMENSIONED: "printed on the drawing", Basis.SCALED: "scaled off the drawing", Basis.CALCULATED: "worked out from other numbers on the drawings",
    Basis.SCHEDULE: "printed in the schedule", Basis.INFERRED: "read from something else on the drawing", Basis.BY_EYE: "read by eye on a sheet",
    Basis.SAID: "you said it", Basis.ASSUMED: "a guess, on no drawing", Basis.MISSING: "not known",
}
WORD = re.compile(r"[a-z][a-z'’]*")


@cache
def _uses() -> dict[str, str]:
    """Each word, and the use it speaks for; "" for one that says nothing."""
    of = json.loads((Path(__file__).parent / "use.json").read_text(encoding="utf-8"))
    return {w: "" if use == "says_nothing" else use for use, words in of.items() if use != "_doc" for w in words}


def use(names: Iterable[str]) -> str | None:
    """What the printed names say a room is used for. None: nothing, two things that do not agree, or a word we do not know."""
    words = [w.replace("’", "'") for name in names for w in WORD.findall(name.casefold())]
    found = {_uses().get(w, "?") for w in words} - {""}
    if "kitchen" in found and found <= {"kitchen", "living"}:
        return "kitchen"
    return next(iter(found)) if len(found) == 1 and "?" not in found else None


def size(what: str, number: float | None, unit: str, whence: str) -> dict:
    """One size of one thing, to the mm. A number nobody has is null."""
    return {"what": what, "number": None if number is None else round(number, 3), "unit": unit, "from": "not known" if number is None else whence}


def size_of(what: str, v: Value | None) -> dict:
    return size(what, v.number, "m", FROM[v.basis]) if v else size(what, None, "m", "")


def level(metres: float, whence: str) -> dict:
    return {"m": round(metres, 3), "from": whence}


def height_from(h: Held, i: str, v: Value) -> str:
    """Where the height of a room or an inside wall is from: typed by a person, or the sheets it was read on."""
    if not h.high.get(i):
        return FROM[v.basis]
    if hs.known(h, (i,))[0] is Basis.SAID:
        return "you typed it"
    return f"read by eye on {' and '.join(dict.fromkeys(f'{s.drawing}, page {s.page}' for s in h.high[i]))}"


def is_known(*of: Value | None) -> bool:
    """A number that somebody read or said: never a usual one put in its place."""
    return all(v is not None and v.number is not None and v.basis is not Basis.ASSUMED for v in of)


__all__ = ["FROM", "height_from", "is_known", "level", "size", "size_of", "use"]
