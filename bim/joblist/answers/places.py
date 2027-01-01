"""Where a question is asked, and what an answer leaves open there
(design: architecture/design/questions.md). Cut out of one file as it was (W1.550)."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace

from bim.joblist import lines as li
from bim.joblist import openings as op
from bim.joblist import places as pl
from bim.joblist import questions as qs
from bim.joblist.answers.names import Name
from bim.joblist.answers.state import _put
from bim.joblist.answers.walls import _walls_left_open
from bim.joblist.compare import doors_apart
from bim.joblist.doubts import Doubt, text, told
from bim.joblist.held import Held


def _spots(h: Held) -> dict[tuple, str]:
    """The places that lie at a point of the plan, by that point; not where two doubts of a kind share it."""
    out: dict[tuple, set[str]] = {}
    for d in h.doubts:
        if d.at and not d.waits:
            out.setdefault((d.asks, d.storey, d.at), set()).add(d.place)
    return {k: next(iter(v)) for k, v in out.items() if len(v) == 1}


def _place_all(both: Sequence[Held], names: Sequence[Mapping[str, Name]], before: Sequence[Mapping[tuple, str]], says: dict[str, str]) -> None:
    """The doubts of each reading first, then the doors that differ: a new difference never takes the place of a doubt that was asked there before."""
    for h, n, at in zip(both, names, before, strict=True):
        _placed(h, n, at, says)
    doors_apart(*both)
    op.windows_apart(*both)
    _placed(both[0], names[0], before[0], says)


def _placed(h: Held, names: Mapping[str, Name], before: Mapping[tuple, str], says: dict[str, str]) -> None:
    """Each doubt's place. One at a point of the plan keeps the name the run with no answers gave it: words with a number in them count anew when another goes.
    `says`: the words asked at each place. A doubt there in other words has a place of its own: no answer settles what its question did not say."""
    for n, d in enumerate(h.doubts):
        if d.waits is None and not d.place:
            place, words = before.get((d.asks, d.storey, d.at)) or qs.place(d, lambda i: names[i][1] if i in names else i), qs.bare(d)
            if says.setdefault(place, words) != words:
                place = f"{place}|{words}"
            h.doubts[n] = replace(d, place=place)


def _naming(h: Held, d: Doubt) -> Doubt:
    """An answer only written down about a room with no line of its own, as its ceiling is all open: the total says which room it is of (W1.540)."""
    of = {"all_open": "ceiling", "all_hole": "floor"}.get(d.kind)
    rooms = [li.called(h, h.model.rooms[i]) for i in d.about if i in h.model.rooms] if of and d.is_kept else []
    return replace(d, found=f"of the {of} of {', '.join(rooms)} {d.found}") if rooms else d


def _settle(both: Sequence[Held], names: Sequence[Mapping[str, Name]], chosen: Mapping[str, qs.Choice], said: Mapping[str, str] | None = None) -> None:
    """The answers onto the doubts of both readings, and what they change: in both, whichever of them had the doubt."""
    bare, more, pairs = set(), [], _said_two(both, names, chosen)
    for h, n in zip(both, names, strict=True):
        for d in h.doubts:
            c, on = chosen.get(d.place) if d.waits is None else None, {n[i] for i in d.about if i in n}
            if c and c.does == qs.NAMES:
                h.names.update(dict.fromkeys(d.about, c.name))
            if c and c.does == qs.SHORTER:
                bare |= on
            more += [(c, on)] if c and c.settles and not d.answer else []             # spaces that are one now have the names of both, and need no more
    for h, n in zip(both, names, strict=True):
        h.bare |= {i for i in h.model.rooms if n.get(i) in bare}
        h.two |= {i for i in h.model.openings if n.get(i) in pairs}
        out = [d if d.waits or d.answer else _naming(h, _put(d, chosen, {})[0]) for d in h.doubts]
        out = [next((told(d, c.words, True, c.then) for c, rooms in more if d.asks in c.settles and rooms & {n.get(i) for i in d.about} and not d.answer), d) for d in out]
        h.doubts = _walls_left_open(h, n, [*out, *_widths_left_open(h, n)], said or {})


def _said_two(both: Sequence[Held], names: Sequence[Mapping[str, Name]], chosen: Mapping[str, qs.Choice]) -> set[Name]:
    """The doors that a person said are two side by side (W1.495)."""
    return {n[i] for h, n in zip(both, names, strict=True) for d in h.doubts if d.place in chosen and chosen[d.place].does == qs.TWO
            for i in d.about if i in n and i in h.model.openings}


def _widths_left_open(h: Held, names: Mapping[str, Name]) -> list[Doubt]:
    """Two doors side by side, by an answer: the count is settled, and how wide each is nobody has read (W1.495)."""
    out = []
    for o in (h.model.openings[i] for i in sorted(h.two)):
        about = o.id, *pl.doorway(h.model, o)
        h.question(text("two_wide"), o.storey, *about)
        out.append(Doubt("two_wide", o.storey, text("two_wide"), about, place=f"two_wide|{o.storey}|{names[o.id][1]}"))
    return out
