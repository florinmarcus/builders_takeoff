"""What was said of a floor's height at the second stop, as the answer to a question of the third: whether its inside walls stop at the ceiling (W1.518; design:
architecture/design/run-questions.md, "How high the ceiling is")."""
from __future__ import annotations

from collections.abc import Iterable, Sequence

from bim.joblist import questions as qs
from bim.joblist.answers import Answer, Work
from bim.run import how_high, listing
from bim.run.gates import Floor


def on_the_walls(storeys: Sequence[listing.Storey], works: list[Work], answers: list[list[Answer]], given: dict[str, str],
                 floors: Iterable[Floor]) -> list[Work]:
    """The list with what was said of the inside walls as the answer to its own question, so that nobody is asked twice. It adds that to `answers` and
    `given`. With no height given: the list as it is."""
    word = {f.name: "yes" if x.stops else how_high.UNKNOWN for f in floors if (x := f.told.get("height")) and x.is_of_a_ceiling and x.stops is not False}
    said = {}
    for w, mine in zip(works, answers, strict=True):
        for q in (q for q in w.open if q.id in qs.SAME_FACT):
            if on := {s.place: word[s.storey] for s in q.spots if s.storey in word}:
                mine.append(Answer(q.id, on))
                said |= on
    given |= said
    return listing.works(storeys, given) if said else works


__all__ = ["on_the_walls"]
