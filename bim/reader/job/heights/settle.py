"""Two blind looks at one storey, settled: a height where both say the same, else a question (design: architecture/design/heights.md,
"The sums, and two looks")."""
from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace

from bim.bimmodel import Basis
from bim.reader.job.heights.labels import (
    CANNOT_TELL,
    CEILINGS,
    FLAT,
    NO_CEILING,
    SLOPES,
)
from bim.reader.job.heights.printed import PrintedNumber, plain
from bim.reader.job.heights.sheets import storeys_in
from bim.reader.job.heights.sums import Sum, floor_to_floor, level, work_out

SAME_M = 0.010                # two looks
AGAINST_M = 0.025             # two sheets
ONLY_ITS_FLOOR = "its floor level"
NOT_SURE, DISAGREE, NOT_PRINTED = CAUSES = ("not sure", "sheets disagree", "not printed")


@dataclass(frozen=True)
class Room:
    id: str                   # RM1
    name: str                 # as printed
    at: tuple[float, float]   # paper mm on the storey's plan


@dataclass(frozen=True)
class Height:
    rooms: tuple[str, ...]    # ids; none: the rest of the storey
    metres: float
    basis: Basis
    how: str
    sheet: str
    page: int


@dataclass(frozen=True)
class Asked:
    cause: str
    rooms: tuple[str, ...]    # ids; none: the storey's own levels
    says: str                 # the numbers in question and their sheets


@dataclass
class Settled:
    storey: str
    heights: list[Height] = field(default_factory=list)
    assumed: list[Height] = field(default_factory=list)      # a sum from a number of another room: asked about, never sure
    printed: list[str] = field(default_factory=list)         # rooms whose height is one printed number, no sum, in both looks
    rest: Height | None = None
    sloping: list[str] = field(default_factory=list)
    no_ceiling: list[str] = field(default_factory=list)      # a stair, a lift, a void: both looks say so
    floor: Height | None = None
    floor_to_floor: Height | None = None
    asked: list[Asked] = field(default_factory=list)
    floor_picks: tuple[PrintedNumber, ...] = ()               # every level a look calls this storey's finished floor
    above_picks: tuple[PrintedNumber, ...] = ()               # and the floor's above, where its floor to floor ends
    span_picks: tuple[PrintedNumber, ...] = ()                # the levels its floor to floor stands on


@dataclass(frozen=True)
class _Said:
    word: str                 # "height", or what the ceiling is
    sum: Sum | None = None
    against: tuple[Sum, ...] = ()


def settle(storey: str, rooms: Sequence[Room], looks: Sequence[dict], numbers: Mapping[str, PrintedNumber], others: Sequence[Room] = ()) -> Settled:
    """`others`: the rooms of the house's other storeys, for a name may stand on two."""
    out = Settled(storey)
    names = Counter(plain(r.name) for r in (*rooms, *others))
    assumed: dict[Sum, list[str]] = {}
    given: dict[Sum, list[str]] = {}
    asked: dict[tuple[str, str], list[str]] = {}
    for r in rooms:
        a, b = (_of_room(x, r.id, numbers) for x in looks)
        cause, says = _question(a, b)
        if cause:
            asked.setdefault((cause, says), []).append(r.id)
        elif a.word == "height" and (why := _not_sure(a.sum, b.sum, storey, r.name, names)):
            assumed.setdefault(a.sum, []).append(r.id)
            asked.setdefault((NOT_PRINTED, why), []).append(r.id)
        elif a.word == "height":
            given.setdefault(a.sum, []).append(r.id)
            if a.sum.basis is b.sum.basis is Basis.DIMENSIONED:
                out.printed.append(r.id)
        elif a.word == SLOPES:
            out.sloping.append(r.id)
        elif a.word == NO_CEILING:
            out.no_ceiling.append(r.id)
    out.heights = [_height(s, ids) for s, ids in given.items()]
    out.assumed = [replace(_height(s, ids), basis=Basis.ASSUMED) for s, ids in assumed.items()]
    out.asked = [Asked(cause, tuple(ids), says) for (cause, says), ids in asked.items()]
    rest = [_sum(x, x["rest_of_storey"], numbers) for x in looks]
    out.rest = _agreed(*rest) if all(x is None or (_stands(x, storey) and not x.doubt) for x in rest) else None
    out.floor = _agreed(*(level(i, numbers) if (i := x["storey"].get("floor")) else None for x in looks))
    ups = [floor_to_floor(k, numbers) if (k := x["storey"].get("floor_to_floor") or {}).get("id") else None for x in looks]
    out.floor_to_floor = _agreed(*ups)
    out.floor_picks, out.above_picks, out.span_picks = _picked_levels(looks, numbers)
    if not out.floor_to_floor and any(ups):
        out.asked.append(Asked(NOT_SURE, (), "its floor level, or the height from floor to floor"))
    elif not out.floor and any(x["storey"].get("floor") for x in looks):
        out.asked.append(Asked(NOT_SURE, (), ONLY_ITS_FLOOR))
    return out


def _stands(s: Sum, storey: str, room: str = "", names: Mapping[str, int] | None = None) -> bool:
    """One printed number, or a sum that starts from a number of this very room, or one whose own words name this storey and no other.
    A name that two rooms have does not say which of them the number is in."""
    if s.start is None:
        return True
    if (mine := storeys_in(storey)) and storeys_in(" ".join((s.start.text, *s.start.beside))) == mine:
        return True
    return bool(room) and plain(s.start.room) == plain(room) and names[plain(room)] == 1


def _not_sure(a: Sum, b: Sum, storey: str, room: str, names: Mapping[str, int]) -> str:
    """Why a height both looks give is only assumed, or "". One look is enough."""
    if doubt := a.doubt or b.doubt:
        return doubt
    far = next((x.start for x in (a, b) if not _stands(x, storey, room, names)), None)
    return _from(a, far) if far else ""


def _picked_levels(looks: Sequence[dict], numbers: Mapping[str, PrintedNumber]) -> tuple[tuple[PrintedNumber, ...], ...]:
    """Refused picks left out: this storey's floor, the floor above, and both ends of its floor to floor."""
    floors, above, span = [], [], []
    for x in looks:
        if (i := x["storey"].get("floor")) and level(i, numbers).metres is not None:
            floors.append(numbers[i])
        if (k := x["storey"].get("floor_to_floor") or {}).get("id") and floor_to_floor(k, numbers).metres is not None and k.get("less"):
            above.append(numbers[k["id"]])
            floors.append(numbers[k["less"][0]])
            span += [above[-1], floors[-1]]
    return tuple(tuple(dict.fromkeys(x)) for x in (floors, above, span))


def _from(s: Sum, far: PrintedNumber) -> str:
    where = f"in {far.room}" if far.room else "in no room we can name"
    return f"{s.metres:.3f} m is assumed, worked out from {far.metres:g} m printed {where} ({far.sheet}, page {far.page})"


def _sum(look: dict, name: str, numbers: Mapping[str, PrintedNumber]) -> Sum | None:
    return work_out(look["heights"][name], numbers) if name else None


def _of_room(look: dict, room: str, numbers: Mapping[str, PrintedNumber]) -> _Said:
    r = look["rooms"][room]
    if r["ceiling"] not in CEILINGS:
        raise ValueError(f"{r['ceiling']!r} is not one of the words for a ceiling")
    if r["ceiling"] != FLAT:
        return _Said(r["ceiling"])
    if not r["height"]:
        return _Said(CANNOT_TELL)                     # flat, and no height printed: the same to us as nothing found
    against = [_sum(look, k, numbers) for k in r.get("against", [])]
    return _Said("height", _sum(look, r["height"], numbers), tuple(x for x in against if _speaks(x) is not None))


def _speaks(s: Sum) -> float | None:
    """The number a height puts against another: also one that its own words refuse, where they name a ceiling."""
    return s.rival if s.metres is None else s.metres


def _question(a: _Said, b: _Said) -> tuple[str, str]:
    """The cause and what the sheets say, or two empty words."""
    if clash := next(((x.sum, y) for x in (a, b) if x.sum and x.sum.metres for y in x.against if abs(_speaks(y) - x.sum.metres) > AGAINST_M), None):
        return DISAGREE, " or ".join(map(_shown, clash))
    if a.word == b.word == CANNOT_TELL:
        return NOT_PRINTED, ""
    if a.word == b.word != "height":
        return "", ""
    if a.word == b.word and a.sum.metres and b.sum.metres and abs(a.sum.metres - b.sum.metres) <= SAME_M:
        return "", ""
    return NOT_SURE, " or ".join(dict.fromkeys(_shown(x.sum) if x.sum else {CANNOT_TELL: "none found"}.get(x.word, x.word) for x in (a, b)))


def _shown(s: Sum) -> str:
    return f"{s.metres:.3f} m ({s.sheet}, page {s.page})" if s.metres else f"{s.how} on {s.sheet}, page {s.page}, which cannot be it: {s.refused}"


def _height(s: Sum, rooms: Sequence[str] = ()) -> Height:
    return Height(tuple(rooms), s.metres, s.basis, s.how, s.sheet, s.page)


def _agreed(a: Sum | None, b: Sum | None) -> Height | None:
    if a is None or b is None or a.metres is None or b.metres is None or abs(a.metres - b.metres) > SAME_M:
        return None
    return _height(a)
