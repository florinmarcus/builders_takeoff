"""What an answer does to the walls beside a room, and what stays open there
(design: architecture/design/questions.md). Cut out of one file as it was (W1.550)."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace

from bim.joblist import questions as qs
from bim.joblist.answers.names import Name, _held
from bim.joblist.answers.state import _put, _told
from bim.joblist.doubts import Doubt, on_the_outside, spares_the_walls, text, told
from bim.joblist.held import Held

NEEDLESS = "Not used any more: another answer of yours changed what it was about. What is still open there is asked by itself."


def _every_part(place: str, said: Mapping[str, str]) -> bool:
    """Whether each part of the one space a place names has an answer of its own."""
    kind, st, on = place.split("|")[:3]
    return all(f"{kind}|{st}|{p}" in said for p in on.split("+"))


def _walls_needless(both: Sequence[Held], names: Sequence[Mapping[str, Name]], said: Mapping[str, str], reached: Sequence[Mapping[str, set[Name]]]) -> None:
    """What was said of the walls beside a part of a space that is one now, where no question on them is left, in either reading, that took it over. A "no" stays on the walls it was
    about (`reached`): that two spaces are one is no word on them. A yes has nothing left to settle: told as not used. A look at the marked plans has walls of its own (`_looked`)."""
    now = {d.place: d for h in both for d in h.doubts if d.asks == "size_walls"}
    used = {x for p, d in now.items() if d.answer for x in qs.asked_before(p, said) if qs.pick(qs.ASKED["size_walls"][1], said[x]).words == d.answer}
    for place, key in said.items():
        if not place.startswith("size_walls|") or place.startswith("size_walls|looked|") or place in now or place in used or not (c := qs.pick(qs.ASKED["size_walls"][1], key)).then:
            continue
        st, left = place.split("|")[1], False
        for h, n, of in zip(both, names, reached, strict=True):
            on = _held(n, st, {x for _, x in of.get(place, ())})
            if c.does == qs.KEPT and set(on) & set(h.model.walls):
                h.question(text("size_walls"), st, *on)
                h.doubts.append(_told(Doubt("size_walls", st, text("size_walls"), on, place=place), c))
                left = True
        if not left:
            both[0].doubts.append(told(Doubt("no_effect", st, text("size_walls"), of="size_walls", place=place), c.words, True, NEEDLESS))


def _walls_place(h: Held, names: Mapping[str, Name], d: Doubt) -> str:
    """The place of the question on the walls that a yes to this doubt leaves open."""
    rooms = sorted({names[i][1] for i in d.about if i in names and i in h.model.rooms} or {names[i][1] for i in d.about if i in names})
    return f"size_walls|{d.storey}|{','.join(rooms)}"


def _walls_reached(h: Held, names: Mapping[str, Name], had: Mapping[str, set[Name]]) -> dict[str, set[Name]]:
    """By that place, what each such doubt names, beside what is known already: a space found again may ask no more of it."""
    out = dict(had)
    for d in h.doubts:
        if spares_the_walls(d, h.model.walls):
            place = _walls_place(h, names, d)
            out[place] = out.get(place, set()) | {names[i] for i in d.about if i in names}
    return out


def _walls_left_open(h: Held, names: Mapping[str, Name], doubts: Sequence[Doubt], said: Mapping[str, str]) -> list[Doubt]:
    """A yes settles the walls only where the question is about one (`doubts.ABOUT_A_WALL`). Any other the question reached stay in doubt, in words of their own: nobody was asked about them (W1.474)."""
    out, left, outside = [], {}, set()
    for d in doubts:
        if not (d.settled and spares_the_walls(d, h.model.walls)):
            out.append(d)
            continue
        out.append(replace(d, kind="room_right", of=d.asks))
        left.setdefault((d.storey, _walls_place(h, names, d)), {}).update(dict.fromkeys(d.about))
        outside |= {(d.storey, _walls_place(h, names, d))} if on_the_outside(d, h.model.walls) else set()
    for (st, place), about in left.items():                   # two wordings of one room: one doubt on its walls
        h.question(text("size_walls"), st, *about)
        d = Doubt("size_walls", st, text("size_walls"), tuple(about), place=place)
        if place not in said and (of := {said[x]: x for x in qs.asked_before(place, said)}):                 # said of the walls of a part: a "no" holds for the whole, a yes only where every part has one
            key = next((k for k in of if k not in ("yes", qs.UNKNOWN)), None) or ("yes" if set(of) == {"yes"} and _every_part(place, said) else None)
            said = said | {place: key} if key else said
        # a length round the house that was in no doubt is in none by a yes; a "no" is a person's word on these walls
        d = _put(d, {}, said)[0]
        out.append(d if (st, place) in outside or d.is_kept else replace(d, kind="size_inside", of=d.asks))
    return out
