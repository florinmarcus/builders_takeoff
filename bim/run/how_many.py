"""The third stop asks how many m2 of a room have no floor, and takes the number (W1.508; design: architecture/design/run.md, "How many m2 have no
floor"). What may be given, and why not, the list says (`bim/joblist/no_floor.py`); nothing is worked out here."""
from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence

from bim.joblist import no_floor as nf
from bim.joblist import questions as qs
from bim.joblist.answers import Answer, Spot, Work
from bim.run.gates import Refused
from bim.run.money import Asked

LEAVE = " Leave it out if you do not know."                  # said once, however many rooms there are
# for the one who writes the answer file, never read out to a person
HOW = ('With that choice the answer may hold "m2": by its place, as in "places", a number; where "rooms" stand at the place, a number for each by its '
       'name there. What is left out stays in doubt.')


def _spots(x: Asked) -> Iterator[Spot]:
    """Its places where a person may give m2, each once."""
    return (s for s in {s.place: s for s in x.spots}.values() if s.most_m2 is not None or s.rooms_m2)


def words(x: Asked) -> str:
    """What the question says besides, for a person; empty: it takes no m2."""
    takes, of = next((c for c in x.choices if c.takes_m2), None), list(_spots(x))
    if not takes or not of:
        return ""

    def ask(asked: str, most: float, before: str = "") -> str:
        asked = asked.removesuffix(LEAVE)
        return f"{before}{asked[0].lower() if before else asked[0]}{asked[1:]} At most {most:.2f} m2."
    out = []
    for s in of:
        at = f"Place {x.places.index(s.place) + 1}: " if len(x.places) > 1 else ""
        out.append(ask(s.ask_m2, s.most_m2, at) if not s.rooms_m2 else at + " ".join(ask(r.ask_m2, r.most_m2, f"{r.called}: ") for r in s.rooms_m2))
    return f' If you say "{takes.words}": {" ".join(out)} Leave out what you do not know.'


def asked(x: Asked) -> dict:
    """The same for whoever writes the answer: by place the most that can be given, or that by room. Nothing where the question takes none.
    `asks`: the question alone, as the draft may name it."""
    if not words(x):
        return {}
    return {"how_to_answer": HOW, "asks": x.text, "m2": {
        s.place: {"rooms": {r.room: {"called": r.called, "most": r.most_m2} for r in s.rooms_m2}} if s.rooms_m2 else {"most": s.most_m2} for s in _spots(x)}}


def choices(x: Asked) -> list[dict]:
    """The choices, each with what is done with it; and with that once a number is given."""
    more = {"with_m2": qs.THEN[qs.NO_FLOOR]} if words(x) else {}
    return [{"key": c.key, "words": c.words, "then": qs.THEN[c.does], **(more if c.takes_m2 else {})} for c in x.choices]


def taken(m2: object, places: Sequence[str], on: Sequence[Mapping[str, str]], works: Sequence[Work]) -> dict[str, nf.M2]:
    """The m2 of an answer, by place. `places`: the question's; `on`: the choice at each, by part of the list, where it is still asked. What is not
    asked any more goes with its answer. One that cannot be taken is refused, and nothing of the answer is kept: the stop stays open."""
    if m2 is None:
        return {}
    if not isinstance(m2, Mapping) or set(m2) - set(places):
        raise Refused(f"the third stop: m2 are given for a place by its place, as {places[0]!r}")
    chosen = {p: c for a in on for p, c in a.items() if p in m2}
    at = {s.place: s for w in works for q in w.questions for s in q.spots if s.place in chosen}
    for place, key in chosen.items():
        numbers = x.values() if isinstance(x := m2[place], Mapping) else (x,)
        why = nf.NO_NUMBER if any(isinstance(n, bool) for n in numbers) else nf.refused(at[place], key, x)
        if why:
            raise Refused(f"the third stop, {at[place].text} {why}")
    return {p: m2[p] for p in chosen}


def answers(question: str, on: Sequence[Mapping[str, str]], m2: Mapping[str, nf.M2]) -> list[list[Answer]]:
    """The answer as each part of the list takes it: its own places, with their m2."""
    return [[Answer(question, a, m2={p: x for p, x in m2.items() if p in a})] if a else [] for a in on]


__all__ = ["HOW", "answers", "asked", "choices", "taken", "words"]
