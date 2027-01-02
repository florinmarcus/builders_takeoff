"""One total of the new inside walls, whatever their type and the section their lines stand in (W1.589; design: architecture/design/wall-types.md, "The new
walls together"). It adds up finished lines and measures nothing. It is an item of its own: who adds up the lines of inside walls counts no wall twice."""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence

from bim.joblist import doubts as db
from bim.joblist import lines as li
from bim.joblist import spans as sp
from bim.joblist.doubts import NEW_WALLS, PART_OF
from bim.joblist.held import Held
from bim.joblist.old_walls import CLEAR_M
from bim.joblist.wall_types import SCREEN, STANDS, WORDS

ASIDE = ((SCREEN, "of glazed screen"), (STANDS, "that stand already"))
NOBODY = "nobody said there which walls are new"
NO_HEIGHT = "no new wall there has a height"


def spoken(lines: Iterable[li.Line], of: Mapping[str, Held]) -> set[str]:
    """The floors with inside walls where a person gave a type, a screen or what stands, or said that none stands."""
    return {x.storey for x in lines if x.item == li.INSIDE_WALL and (x.typed or STANDS in of[x.storey].spoken_of.get(x.storey, ()))}


def silent(lines: Iterable[li.Line], of: Mapping[str, Held]) -> set[str]:
    """Those of which nobody said so much."""
    return {x.storey for x in lines if x.item == li.INSIDE_WALL} - spoken(lines, of)


def lacking(lines: Sequence[li.Line], of: Mapping[str, Held], item: str) -> dict[str, str]:
    """The floors that the house's total of this item has nothing of, and why: nobody said what is new there, or no new wall there has a height."""
    quiet, new = silent(lines, of), [x for x in lines if x.made not in WORDS]
    has, long = ({x.storey for x in new if x.item == y} for y in (PART_OF[item], li.INSIDE_WALL))
    return {st: NOBODY if st in quiet else NO_HEIGHT for st in of if st in quiet or st in long - has}


def settled(lines: Iterable[li.Line], of: Mapping[str, Held]) -> set[str]:
    """The floors where none may stand unsaid: a person said that none does; or said which do, and left no metre without a word. A type alone does not say that
    a wall is new; nor is a floor settled where the old plan says other, or is not clear."""
    left = {x.storey for x in lines if x.item == li.INSIDE_WALL and not x.typed}
    some = {h.model.walls[i].storey for h in of.values() for i, its in h.typed.items() for *_, name, _ in its if name == STANDS}
    other = {x.storey for x in lines if x.item == li.INSIDE_WALL and x.made not in WORDS and x.of_it and x.of_it.stands + x.of_it.unclear > CLEAR_M}
    return {st for st, h in of.items() if STANDS in h.spoken_of.get(st, ()) and st not in (left & some) | other}


def added(lines: Sequence[li.Line], of: Mapping[str, Held]) -> list[li.Line]:
    """The lines, and the totals: the length and both areas of each floor where a person spoke of types, and of the house where more than one floor has
    inside walls. `of`: the floors as held."""
    on, out = spoken(lines, of), list(lines)
    for st in (st for st in of if st in on):
        out += _totals([x for x in lines if x.storey == st], of, st)
    return out + (_totals([x for x in lines if x.storey in on], of, li.HOUSE) if on and len(on | silent(lines, of)) > 1 else [])


def _totals(here: Sequence[li.Line], of: Mapping[str, Held], name: str) -> list[li.Line]:
    """`here`: the lines of the floors that are added up."""
    length, aside = [x for x in here if x.item == li.INSIDE_WALL], ""
    if much := [f"{m:.2f} m {words}" for word, words in ASIDE if (m := sum(x.quantity for x in length if x.made == word))]:
        aside = f"; not in it, as you said: {' and '.join(much)}"
    glass = li.MAY_BE_GLASS * any(SCREEN not in of[x.storey].spoken_of[x.storey] for x in here)
    out, own = [], _by_the_old_plan(length)
    for item in NEW_WALLS:
        if new := [x for x in here if x.item == item and x.made not in WORDS]:
            low = 0.0 if item == li.INSIDE_WALL else _with_no_area([x for x in length if x.made not in WORDS], new, of)
            high = f"; {low:.2f} m of new wall have no height, so they are in no area" * bool(low)
            how = f"the new inside walls of {'the house' if name == li.HOUSE else 'this floor'} added up, every type and what has none"
            out.append(_line(name, item, new, how + _untyped(new) + aside + glass + high, own))
    return out


def _line(name: str, item: str, new: Sequence[li.Line], how: str, own: tuple[db.Doubt, ...]) -> li.Line:
    basis = next((b for b in li.WEAKEST if any(x.known is b for x in new)), new[0].known)
    how += "".join(f"; {d.found}" for d in own)
    doubts = _once((*(d for x in new for d in x.doubts), *own))
    return li.Line(name, NEW_WALLS[item], li.TOTAL, sum(x.quantity for x in new), new[0].unit, basis, _once(e for x in new for e in x.elements),
                   _once(s for x in new for s in x.sources), how, doubts=doubts, own=own, doors=_once(y for x in new for y in x.doors))


def _untyped(new: Sequence[li.Line]) -> str:
    """How much of it nobody spoke of. In a job that is not all new some of that may stand."""
    if not (left := sum(x.quantity for x in new if not x.typed)):
        return ""
    say = ": if some of that stands already, say so at the second stop" * any(d.kind == "some_there" for x in new for d in x.doubts)
    return f"; {left:.2f} {new[0].unit} of it {'have' if new[0].unit == 'm' else 'has'} no type given{say}"


def _by_the_old_plan(length: Sequence[li.Line]) -> tuple[db.Doubt, ...]:
    """What counts as new, and stands by the old plan of its floor: a doubt of the total, as the line of a type says nothing of new or old."""
    much: dict[str, float] = {}
    for x in (x for x in length if x.made not in WORDS and x.of_it and x.of_it.stands > CLEAR_M):
        much[x.storey] = much.get(x.storey, 0.0) + x.of_it.stands
    return tuple(db.Doubt("new_by_you", st, db.text("new_by_you"), (st,), found=f"by the old plan {m:.2f} m of it on the {st} stand already")
                 for st, m in much.items())


def _with_no_area(long: Sequence[li.Line], areas: Sequence[li.Line], of: Mapping[str, Held]) -> float:
    """How many metres of these walls no area holds, as their height is not known."""
    def much(lines: Sequence[li.Line]) -> float:
        return sum(sp.length(sp.of_line(of[x.storey].model, x)) for x in lines)
    return left if (left := much(long) - much(areas)) > sp.POINT_M else 0.0


def _once(x: Iterable) -> tuple:
    return tuple(dict.fromkeys(x))


__all__ = ["NOBODY", "NO_HEIGHT", "added", "lacking", "settled", "silent", "spoken"]
