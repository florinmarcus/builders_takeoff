"""A large part of a floor in no room: said first on the draft's first sheet, and at the second stop with the way on (W1.519; design:
architecture/design/run.md, "A large part is missing"). It names what `not_counted` has, and works out no quantity."""
from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence

from bim.joblist import lines as li
from bim.joblist import nrm
from bim.joblist.answers import Work
from bim.joblist.held import Held
from bim.joblist.not_counted import Space, about, not_counted
from bim.run.gates import Floor
from bim.run.theirs import WHOLE

LARGE = 0.25                              # of what the floor lists (a guess: rules-register.md)
WAY_ON = " If a part of the house is missing, this floor can be read again before you go on, once: it may or may not find it."
MAY_BE_OUT = " These may be rooms, or outside the house: look at the {}."


def _sums(lines: Sequence[li.Line], spaces: Iterable[Space], st: str) -> tuple[float, list[float], bool]:
    """The floor that a storey lists, m2, the rough size of each space in no room there, and if the walls show that all of them are inside."""
    listed = next((x.quantity for x in lines if (x.storey, x.item, x.what) == (st, li.FLOOR, li.TOTAL)), 0.0)
    there = [s for s in spaces if s.storey == st and s.at and s.m2]
    return listed, [s.m2 for s in there], all(s.is_inside for s in there)


def _is_large(listed: float, rough: Sequence[float]) -> bool:
    return sum(rough) > LARGE * listed


def sizes(h: Held, floor: str) -> dict:
    """Of a floor with a large part in no room: what its rooms have, and the rough size of each such space. Empty: it has no large one."""
    listed, rough, _ = _of(h, floor)
    return {"found_m2": round(listed, 2), "in_no_room_m2": rough} if _is_large(listed, rough) else {}


def _said(listed: float, rough: Sequence[float], is_inside: bool, st: str, look_at: str = "plan") -> str:
    """The sentence on one floor; empty: what is in no room there is no large part of it. Sizes that are rough are named one by one, never as a sum.
    `look_at`: what shows where they are, for when the walls do not say that they are inside."""
    if not _is_large(listed, rough):
        return ""
    has = f"{listed:.2f} m2 of" if listed else "no"
    outside = "" if is_inside else MAY_BE_OUT.format(look_at)
    return f"{st}: {' and '.join(map(about, rough))} is in no room, and the list has {has} floor there. It is in no number.{outside}"


def notes(works: Iterable[Work], in_part: Collection[str] = ()) -> list[str]:
    """For the first sheet, floor by floor. `in_part`: the floors with rooms that are not their work, as what is listed is of the whole floor."""
    found = [(st, x) for w in works for st in w.both[0].model.storeys if (x := _said(*_sums(w.lines, not_counted(w.both[0]), st), st))]
    return [x.replace(" floor there.", f" floor there, {WHOLE}.") if st in in_part else x for st, x in found]


def rough(works: Iterable[Work]) -> dict[str, str]:
    """By floor, the sizes of all that is there in no room, in words; a floor with none is not among them."""
    of = {st: _sums(w.lines, not_counted(w.both[0]), st)[1] for w in works for st in w.both[0].model.storeys}
    return {st: " and ".join(map(about, its)) for st, its in of.items() if its}


def lacking(works: Iterable[Work]) -> list[str]:
    """The floors that are counted though a large part of them is in no room."""
    return [st for w in works for st in w.both[0].model.storeys if _is_large(*_sums(w.lines, not_counted(w.both[0]), st)[:2])]


def _of(h: Held, floor: str) -> tuple[float, list[float], bool]:
    return _sums(li.lines(h, nrm.HOLES), not_counted(h), floor)


def seen(h: Held, floor: str, first: Held | None = None, offer: bool = True, on_picture: bool = False) -> dict:
    """What the second stop's question holds of it, for a floor just read; nothing where no large part is missing and it was read once. `first`: the first
    reading, where this is the second; `offer`: it can be read anew; `on_picture`: the stop's picture marks each of them."""
    said = _said(*_of(h, floor), floor, "picture" if on_picture else "plan")
    out = {"large_gap": said} if said else {}
    if said and offer:
        out["read_again"] = f"start the same run again with --read-again '{floor}'"
    if first:
        out["read_twice"] = f"This floor was read twice. {_both(_of(first, floor), _of(h, floor))} Which one stands? \"Yes\" is to this one."
    return out


def _both(first: tuple[float, list[float], bool], now: tuple[float, list[float], bool]) -> str:
    a, b = (f"{listed:.2f} m2 of floor listed and {' and '.join(map(about, rough)) or 'nothing'} in no room" for listed, rough, _ in (first, now))
    return f"The first reading: {a}. This one: {b}."


def words(at_stop: Mapping, in_short: bool = False) -> str:
    """The same as the second stop says it. `in_short`: the sizes are said before it."""
    gap = at_stop.get("large_gap", "")
    to_look = next((x for x in map(MAY_BE_OUT.format, ("picture", "plan")) if gap.endswith(x)), "")                # comes first
    way = WAY_ON.replace(" If a", " Only if a") if to_look else WAY_ON
    said = [at_stop.get("read_twice", ""), (to_look.strip() if in_short else gap) + (way if "read_again" in at_stop else "")]
    return "".join(f" {x.strip()}" for x in said if x)


def which(f: Floor, twice: bool) -> str:
    """For the draft's first sheet: which of two readings of a floor it stands on."""
    return f" It was read twice, and the draft stands on the {'second' if f.again else 'first'} reading; the other is kept." if twice else ""


__all__ = ["LARGE", "lacking", "notes", "rough", "seen", "sizes", "which", "words"]
