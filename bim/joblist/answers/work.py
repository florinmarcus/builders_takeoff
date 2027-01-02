"""The list worked out again with answers, by a run of the same code and never by hand
(design: architecture/design/questions.md)."""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace

from bim.joblist import asks as ak
from bim.joblist import lines as li
from bim.joblist import no_floor as nf
from bim.joblist import nrm
from bim.joblist import openings as op
from bim.joblist import questions as qs
from bim.joblist import spans as sp
from bim.joblist.answers.names import Name, _called, _held, _names
from bim.joblist.answers.places import _place_all, _settle, _spots
from bim.joblist.answers.said import (
    _carried,
    _chosen,
    _do_not_meet,
    _doors_out,
    _needless,
    _room_told,
    _said_of_rooms,
    _taken_out,
    _written_down,
)
from bim.joblist.answers.state import ASK, Seen, Work, _put, _told, told_from
from bim.joblist.answers.walls import _walls_needless, _walls_reached
from bim.joblist.compare import compare, doorways_apart, pair_rooms
from bim.joblist.doubts import ANY_WALL, AREAS, Doubt, spares_the_walls, text
from bim.joblist.held import Held, Reading, RoomSaid, Taken, hold


def work(pair: Sequence[Sequence[Reading]], asks: Sequence[ak.Ask] = (), seen: Sequence[Seen] = (), said: Mapping[str, str] | None = None,
         m2: Mapping[str, nf.M2] | None = None) -> Work:
    """The list, start to end, with these answers: `said` holds a choice for each place, and for each question by number ("ask 3").
    `m2`: by place, how many m2 have no floor; of several rooms by room, as `Spot.rooms_m2` names them."""
    said, m2 = dict(said or {}), dict(m2 or {})
    if any(a.storey == b.storey and a.openings != b.openings for a, b in zip(*pair, strict=False)):
        raise ValueError("two looks at the openings of one storey: only one, given to both readings, can be used (P892)")
    base = tuple(hold(r, asks) for r in pair)                 # with no answers: what names every element and place
    lasting, says = _names(base), {}
    names = _called(base, lasting)
    _place_all(base, names, ({}, {}), says)
    spots = [_spots(h) for h in base]
    apart = _do_not_meet(said)

    def run(without: Sequence[Iterable[Name]] = ((), ()), taken: Sequence[Sequence[Taken]] = ((), ()), rooms: Sequence[Sequence[RoomSaid]] = ((), ())) -> tuple[tuple[Held, Held], tuple[dict[str, Name], dict[str, Name]]]:
        both = tuple(hold(r, asks, x, t, s, apart) for r, x, t, s in zip(pair, without, taken, rooms, strict=True))
        names = _called(both, lasting)
        _place_all(both, names, spots, says)
        return both, names
    both, own = base, {k.removeprefix(ASK): v for k, v in said.items() if k.startswith(ASK)}
    if any((own, apart)):
        asks = ak.answered(asks, own)
        both, names = run()
    gone, taken, of_rooms = ([], []), ([], []), {}
    chosen, asked = _chosen(both, said, m2), {d.place: d for h in both for d in h.doubts}
    reached = [_walls_reached(h, n, {}) for h, n in zip(both, names, strict=True)]
    while True:                                               # a space found again has questions of its own, and they may be answered already
        new = [[x for x in of if x.key not in {y.key for y in had}] for of, had in zip(_taken_out(both, names, chosen), gone, strict=True)]
        rooms = {k: v for k, v in _said_of_rooms(both, names, chosen, m2).items() if k not in of_rooms}
        if not any(new) and not rooms:
            break
        for h, of, had, out in zip(both, new, gone, taken, strict=True):
            out += _doors_out(h, of)
            had += of
        of_rooms |= rooms
        both, names = run([[x.key for x in of] for of in gone], taken, [[v[3][n] for v in of_rooms.values()] for n in (0, 1)])
        asked = {d.place: d for h in both for d in h.doubts} | asked
        reached = [_walls_reached(h, n, had) for h, n, had in zip(both, names, reached, strict=True)]
        said = _carried(both, said, says)
        chosen = _chosen(both, said, m2) | chosen
    for n, (h, of) in enumerate(zip(both, gone, strict=True)):
        h.doubts += dict.fromkeys(x.said(h, names[n]) for x in of)
        for place, (c, asks_, _, x) in of_rooms.items():
            if d := _room_told(h, names[n], place, c, asks_, x[n]):          # a line says it once, though each reading may call the rooms otherwise
                h.doubts.append(replace(d, found="") if any((y.kind, y.about) == (d.kind, d.about) for y in h.doubts) else d)
    chosen |= _written_down(both, of_rooms)
    if gone[0] or gone[1] or of_rooms:
        both[0].doubts += _needless(both, said, asked)
    _settle(both, names, chosen, said)
    if gone[0] or gone[1] or of_rooms:
        _walls_needless(both, names, said, reached)

    def put(d: Doubt) -> tuple[Doubt, bool]:
        d, c = _put(d, chosen, said)
        return d, c is not None and c.does == qs.OTHER
    lines, rows, extra = compare(*(li.lines(h, nrm.HOLES) for h in both), pairs := pair_rooms(*(h.model for h in both)) | op.pair_windows(*both), put, lambda i: names[0][i][1] if i in names[0] else i,
                                doorways_apart(*(h.model for h in both), pairs))
    for x in seen:
        lines = _looked(both[0], names[0], lines, x, said)
    return Work(both, asks, said, tuple(seen), names, lines, rows, extra, m2)


def _looked(h: Held, names: Mapping[str, Name], lines: Sequence[li.Line], x: Seen, said: Mapping[str, str]) -> list[li.Line]:
    on = _held(names, x.storey, x.elements)
    d = Doubt("looked", x.storey, x.cause, on, place=x.place)
    c = told_from(x.place, x.choices or qs.choices(d), said)
    items = (*x.items, *(AREAS if li.INSIDE_WALL in x.items else ()), *((li.DOORWAY,) if li.INSIDE_DOOR in x.items else ()))      # a wall's areas go with its length, a door's floor with its count
    hit = {y.key for y in lines if y.storey == x.storey and y.what != li.TOTAL and y.item in items and set(on) & set(y.elements)}
    out, less = [], _held(names, x.storey, c.less) if c else ()
    for y in lines:
        off = [i for i in less if i in y.elements] if c and y.key in hit and y.item != li.DOORWAY else []
        whole = y.item == li.OUTSIDE_WALL and h.model.is_closed(x.storey)      # measured round the ring: no wall can come off it alone
        out.append(y if not off or whole else replace(y, quantity=y.quantity - _much(h, y, off), elements=tuple(e for e in y.elements if e not in off)))
        if off and whole:
            c = replace(c, does=qs.KEPT)
    d = _told(d, c) if c else d
    apart = {}
    if d.settled and not x.choices and any(i in h.model.rooms for i in on) and any(i in h.model.walls for i in on) and spares_the_walls(d, h.model.walls):          # a room and its walls marked together
        left = _put(Doubt("size_walls", x.storey, text("size_walls"), on, place=f"size_walls|{x.place}"), {}, said)[0]
        apart = {y.key: left for y in lines if y.key in hit and y.item in (*ANY_WALL, li.DOORWAY)}
    return li.doubted(out, lambda y: [apart.get(y.key, d)] if y.key in hit else ())


def _much(h: Held, y: li.Line, walls: Sequence[str]) -> float:
    """What these walls add to the line."""
    of = {i: s for i, s in sp.of_line(h.model, y).items() if i in walls}
    if y.item not in AREAS or not walls:
        return sp.length(of)
    x = li.parts_of_walls(h.model, of, y.elements)
    return x.gross - (x.off if y.item == li.WALL_NET else 0.0)
