"""Which tag is whose, and the size a door gets from it: a tag goes to a door only when that door is clearly the nearest, and every doubt is a question
(design: architecture/design/bim-reader-job.md, "Inside doors").
"""
from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass

from bim.bimmodel.elements import Pt
from bim.bimmodel.geometry import point_in
from bim.reader.job.door_schedule import Row, Word

REACH_M = 1.2                 # a tag stands this near the middle of its door
CLEAR_M = 0.3                 # and the next door is at least this much further,
CLEAR = 2.0                   # and this many times as far
DRAWN = 0.15                  # a printed width this far off the drawn door, or off the break in the wall where no leaf is drawn, is another door's
LEAF_M = 1.4                  # no one leaf is wider, where the plan draws no leaf to compare with
ROOM_M = 0.2                  # a hole wider than its leaves by more than this has more in it than the frame
HOLE_M = 0.010                # leaves are never wider than their hole by more than this
SPLIT = 1.5                   # the two parts of one tag stand this near each other, in heights of its letters


@dataclass(frozen=True)
class Tag:
    mark: str
    at: Pt
    own: bool = False                     # printed on the sheet the doors were found on


@dataclass(frozen=True)
class Named:
    """The names the sheet prints in the space on one side of a door."""
    names: tuple[str, ...]


@dataclass(frozen=True)
class Given:
    given: dict[str, str]                 # door: mark
    doubts: dict[str, str]                # door: why no tag was given to it
    no_door: tuple[str, ...]              # tags that stand by no door


@dataclass(frozen=True)
class Size:
    """What the schedule row says of a door, metres; a pair's leaf is both leaves together. `doubts`: why it may be wrong."""
    leaf_w: float | None
    leaf_h: float | None
    hole_w: float | None
    hole_h: float | None
    doubts: tuple[str, ...]
    how: str = ""                         # what settled whether the printed width is one leaf or both, where the heading does not say


def tags_on(words: Sequence[Word], marks: Collection[str]) -> list[Tag]:
    """Every place a mark of the schedule is printed, whole or in two parts, side by side or one under the other."""
    want: dict[str, list[str]] = defaultdict(list)
    for m in marks:
        want[_key(m)].append(m)

    def mark(text: str) -> str | None:
        """The one mark this text is; where two marks differ only in their signs, the one printed exactly so, else none."""
        ways = want.get(_key(text), [])
        same = ways if len(ways) == 1 else [m for m in ways if "".join(m.split()) == "".join(text.split())]
        return same[0] if len(same) == 1 else None
    out = [Tag(m, _middle(b)) for t, b in words if (m := mark(t)) is not None]
    starts = [(t, b) for t, b in words if any(k.startswith(_key(t)) and k != _key(t) for k in want) and _key(t)]
    for t, b in starts:
        if _key(t) in want:
            continue
        beside = []
        for u, c in words:
            gap = c[0] - b[2]
            if (m := mark(t + u)) is not None and _key(u) and abs(_middle(c)[1] - _middle(b)[1]) < 0.5 * (b[3] - b[1]) and (
                    -0.5 * (b[3] - b[1]) <= gap <= SPLIT * (b[3] - b[1])):
                beside.append(Tag(m, ((b[0] + c[2]) / 2, _middle(b)[1])))
        u, c = _below(b, words)
        m = mark(t + u) if _key(u) and _key(u) not in want else None
        if m is None or not beside:                           # a part beside and a part below: which is the tag's own is not told
            out += beside if m is None else [Tag(m, (_middle(b)[0], (b[1] + c[3]) / 2))]
    return out


def _below(b, words: Sequence[Word]) -> tuple[str, tuple]:
    """The word on the next line, right under this one and in letters as high; "" for none."""
    high = b[3] - b[1]
    near = [(c[1] - b[3], u, c) for u, c in words if -0.5 * high <= c[1] - b[3] <= SPLIT * high and _middle(c)[1] > b[3]
            and abs(_middle(c)[0] - _middle(b)[0]) <= 0.5 * high and high / SPLIT <= c[3] - c[1] <= SPLIT * high]
    return min(near)[1:] if near else ("", b)


def give_tags(tags: Sequence[Tag], doors: Mapping[str, Pt], swept: Mapping[str, Sequence[Sequence[Pt]]] | None = None) -> Given:
    """Each tag to the one door clearly nearest to it, when no other tag is as near to that door. A tag that fits two doors, two tags at one
    door, and one tag at two doors give nothing: each door in question is named with the reason. A tag that loses its door to one much nearer
    stands by no door. `swept`: the floor each door's leaves pass over; a tag marked `own` (printed on the doors' own sheet) that stands in one
    door's alone is that door's."""
    far = [{i: math.dist(t.at, p) for i, p in doors.items() if math.dist(t.at, p) <= REACH_M} for t in tags]
    for n, t in enumerate(tags):
        inside = [i for i in far[n] if any(point_in(t.at, [s]) for s in (swept or {}).get(i, ()))] if t.own else []
        if len(inside) == 1:
            far[n] = {inside[0]: 0.0}
    claims: dict[str, dict[int, float]] = defaultdict(dict)
    for n, near in enumerate(far):
        for i in _close(near):
            claims[i][n] = near[i]
    given, doubts, lost = {}, {}, {n for n, near in enumerate(far) if not near}
    for i, near in claims.items():
        here = _close(near)
        lost |= set(near) - set(here)
        marks = sorted({tags[n].mark for n in here})
        if len(marks) > 1:
            doubts[i] = f"tags {' and '.join(marks)} both stand at it"
        elif any(len(_close(far[n])) > 1 for n in here):
            doubts[i] = f"tag {marks[0]} stands as near to another door"
        else:
            given[i] = marks[0]
    times = Counter(given.values())
    for i, m in list(given.items()):
        if times[m] > 1:
            doubts[i] = f"tag {m} stands at {times[m]} doors"
            del given[i]
    held = set(given.values())
    return Given(given, doubts, tuple(dict.fromkeys(tags[n].mark for n in sorted(lost) if tags[n].mark not in held)))


def at_no_door(tags: Sequence[Tag], saved: Collection[str | None]) -> list[Tag]:
    """The tags whose mark is on none of the doors saved: given to none, or to a place that turned out to be no door (a lift's, say)."""
    return [t for t in tags if t.mark not in saved]


def _close(near: Mapping) -> list:
    """The nearest, and those not clearly further."""
    least = min(near.values(), default=0.0)
    return [i for i, d in near.items() if d < max(least + CLEAR_M, least * CLEAR)]


def rooms_agree(printed: Sequence[str], sides: tuple[Named, Named]) -> str:
    """The rooms of the schedule row against the names on the door's two sides: `agree`, `disagree` or `cannot be read`."""
    here = [{_key(n) for n in s.names} for s in sides]
    if not printed or not any(here) or (len(printed) > 1 and not all(here)):
        return "cannot be read"
    want = [_key(p) for p in printed]
    if len(want) == 1:
        return "agree" if any(want[0] in h for h in here) else "disagree" if all(here) else "cannot be read"
    a, b = want[:2]
    return "agree" if (a in here[0] and b in here[1]) or (a in here[1] and b in here[0]) else "disagree"


def printed_size(row: Row, leaves: int, drawn: float | None, gap: float | None = None) -> Size:
    """The row's size for a door drawn with this many leaves and this shut width (both leaves together), metres. `gap`: with no leaf drawn, the break in
    the wall: the hole, to compare with the printed one, or with the leaf where no hole is printed."""
    doubts = [*([row.unread] if row.unread else []), *row.notes]
    w = h = None
    how = ""
    if row.leaves:
        widths = [x[0] for x in row.leaves]
        h = row.leaves[0][1]
        if len(widths) == 2:
            w = sum(widths)
            if leaves == 1:
                doubts.append("the schedule prints two leaves, the plan shows one")
        elif leaves == 2 and row.leaf_is == "one leaf":
            w = 2 * widths[0]
        elif leaves == 2 and row.leaf_is == "not told":
            w, how = _one_or_both(widths[0], row.hole_w, drawn)
            if not how:
                doubts.append("the schedule does not say whether its width is one leaf or both")
        else:
            w = widths[0]
        if len({x[1] for x in row.leaves}) > 1:
            doubts.append("the two leaves have different heights")
    if w is None and row.hole_w is None:
        doubts.append("the schedule row prints no size that can be read" if row.chosen else "the schedule row prints sizes that differ, and none is held")
    if w is not None and row.hole_w is not None and w > row.hole_w + HOLE_M:
        doubts.append("the printed leaf is wider than the printed hole")
    if w is not None and row.hole_w is not None and row.hole_w - w > ROOM_M:
        doubts.append("the printed hole is much wider than the printed leaf")
    if drawn is None and any(x[0] > LEAF_M for x in row.leaves):
        doubts.append("the printed leaf is wider than any one leaf, and the plan draws none to compare")
    size = w if w is not None else row.hole_w
    if size is not None and drawn is not None and abs(size - drawn) > DRAWN * drawn:
        doubts.append(f"the printed width is {size:.3f} m, the door drawn is {drawn:.2f} m")
    wide = row.hole_w if row.hole_w is not None else w
    if drawn is None and gap is not None and wide is not None and abs(wide - gap) > DRAWN * gap:
        doubts.append(f"the printed width is {wide:.3f} m, the break in the wall is {gap:.2f} m")
    return Size(w, h, row.hole_w, row.hole_h, tuple(doubts), how)


def _one_or_both(width: float, hole: float | None, drawn: float | None) -> tuple[float, str]:
    """A pair's whole width when its heading does not say whether `width` is one leaf or both, and what settled it: the reading that the printed
    hole and the pair as drawn both bear out. With one of them missing, or not agreeing, it stays as printed and nothing is settled."""
    if hole is not None and drawn is not None:
        for whole, says in ((width, "both leaves"), (2 * width, "one leaf")):
            if all(abs(whole - s) <= DRAWN * s for s in (hole, drawn)):
                return whole, f"the printed width is {says}, by the printed hole and the pair as drawn"
    return width, ""


def _key(text: str) -> str:
    """Small letters and digits. A sign between two digits counts, whichever it is: 5.66 is not 56.6."""
    return re.sub(r"[^a-z0-9.]+", "", re.sub(r"(?<=\d)[^a-z0-9]+(?=\d)", "@", text.lower()).replace(".", "").replace("@", "."))


def _middle(b) -> Pt:
    return (b[0] + b[2]) / 2, (b[1] + b[3]) / 2


__all__ = ["Given", "Named", "Size", "Tag", "at_no_door", "give_tags", "printed_size", "rooms_agree", "tags_on"]
