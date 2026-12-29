"""What a found door is offered to the BIM model with: its size, and every reason it is not sure (design:
architecture/design/bim-reader-job.md, "Inside doors").
"""
from __future__ import annotations

from bim.bimmodel.elements import Basis, LeafSize, Value
from bim.bimmodel.leaf import hole_height_from_leaf
from bim.reader.job.door_tags import Size

# what the AI may say of a place that is an inside door: the leaf, and how many leaves its curves would show (0: any)
DOORS = {"single door": ("single", 1), "pair of doors": ("pair", 2), "sliding door": ("sliding", 0), "cannot tell": ("not said", 0)}
OPEN = "opening with no door"
WHAT = frozenset({*DOORS, OPEN, "outside door or window", "lift door", "not a door"})
SHIFT_M = 0.15                # a printed hole wider than the break is moved along by no more than this to stay in its wall


def doubts(what: str, curves: int, broken: bool, mark: str | None, *, second_sheet: bool = False, rooms: str = "cannot be read",
           no_tag: str = "", size: Size | None = None) -> tuple[str, ...]:
    """Why this door, or opening, is not sure; none: it is. `rooms`: what `rooms_agree` says of its schedule row; `no_tag`: why it has no tag."""
    out = []
    if what == "cannot tell":
        out.append("the drawing does not show clearly what stands here")
    if not broken:
        out.append("the wall is drawn right through")
    if what == OPEN:
        return tuple(out)
    leaf, leaves = DOORS[what]
    if leaves and curves and leaves != curves:
        out.append(f"the AI says {leaf}, the curves show {curves}")
    if mark is None:
        if not curves:
            out.append("no swing is drawn and no tag stands by it")
        out.append(no_tag or "no size is printed for it")
        return tuple(out)
    if rooms == "disagree" or (rooms != "agree" and second_sheet):      # on the door's own sheet a schedule may name no rooms
        out.append(f"the schedule's rooms for tag {mark} and the plan's {rooms}")
    return (*out, *(size.doubts if size else ()))


def sizes(size: Size | None, question: str | None, drawn: float | None, no_height: str, frame: str) -> tuple[Value, Value, LeafSize | None]:
    """The hole's width and height and the leaf. A printed size is the schedule's; under a doubt (`question`) it is assumed, so no count by size
    takes it for sure. With none printed the hole's width is the `drawn` one, and there is no leaf size; `drawn` None (a door laid at its tag: nothing was
    measured): it is taken as wide as the printed leaf, with the leaf's basis. `no_height`, `frame`: the storey's
    questions that a height is not printed, and that a hole is taken 50 mm higher than its leaf."""
    def printed(v: float | None) -> Value:
        if v is None:
            return Value(None, Basis.MISSING, no_height)
        return Value(v, Basis.SCHEDULE) if question is None else Value(v, Basis.ASSUMED, question)
    if size is None:
        return Value(drawn, Basis.SCALED), Value(None, Basis.MISSING, no_height), None
    leaf = LeafSize(printed(size.leaf_w), printed(size.leaf_h)) if size.leaf_w is not None else None
    width = printed(size.hole_w) if size.hole_w is not None else printed(size.leaf_w) if drawn is None else Value(drawn, Basis.SCALED)
    height = hole_height_from_leaf(leaf.height, frame) if size.hole_h is None and leaf else printed(size.hole_h)
    return width, height, leaf


def offset(length: float, middle: float, width: float) -> float:
    """Where the opening starts along a wall this long: centred on what is drawn, moved a little to stay in the wall; further is left as it is,
    for the BIM model to refuse."""
    at = middle - width / 2
    inside = max(0.0, min(length - width, at))
    return inside if abs(inside - at) <= SHIFT_M else at


def kind_and_leaf(what: str, curves: int) -> tuple[str, str, int]:
    """The opening's kind, its leaf, and how many leaves its size covers."""
    if what == OPEN:
        return "opening", "not said", 0
    leaf = DOORS[what][0]
    return "door", leaf, 2 if leaf == "pair" or (leaf == "not said" and curves == 2) else 1


__all__ = ["DOORS", "OPEN", "WHAT", "doubts", "kind_and_leaf", "offset", "sizes"]
