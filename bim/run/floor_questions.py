"""The questions that the second stop asks of a floor beside its scale and outline (W1.559; design: architecture/design/run-questions.md, "To add a question").
**The order here is the order on the screen and in the answer file.** To add one: its own file, and its line here."""
from __future__ import annotations

from collections.abc import Mapping

from bim.run import by_type, how_high, old_work, part, refusals, shared
from bim.run.question import AtFloor, FloorQuestion, Said

QUESTIONS: tuple[FloorQuestion, ...] = (
    refusals.QUESTION,
    how_high.QUESTION,
    shared.QUESTION,
    by_type.QUESTION,
    part.QUESTION,
    old_work.QUESTION,
)


# ---- what the run does with all of them ------------------------------------------------------------------------------------------------------------

def asked_here(seen: Mapping, at: AtFloor) -> dict[str, dict]:
    """By its key, what the question file holds for each that is asked of this floor."""
    return {q.key: its for q in QUESTIONS if (its := q.asked(seen, at))}


def words(asked: Mapping[str, dict], at: AtFloor, first: bool) -> str:
    """What the stop says of those that come first, or of the others."""
    return "".join(q.words(asked[q.key], at) for q in QUESTIONS if q.key in asked and q.is_first == first)


def on_the_picture(seen: Mapping, asked: Mapping[str, dict]) -> dict:
    """What was seen of the floor, and no number of what is not asked about."""
    given = {x: v for its in asked.values() for x, v in its.items()}                # one thing, as the rooms, may be of two questions
    return {**seen, **{x: given.get(x, ()) for q in QUESTIONS for x in q.holds}}


def rest_of(seen: Mapping) -> dict:
    """What was seen of the floor that is of none of them."""
    return {k: v for k, v in seen.items() if k not in {x for q in QUESTIONS for x in q.holds}}


def taken(got: Mapping, asked: Mapping[str, dict], at: AtFloor) -> dict[str, Said | None]:
    """What was said of each, by its key; None: nothing."""
    return {q.key: q.taken(got, asked.get(q.key, {}), at) for q in QUESTIONS}


def typed(got: Mapping, told: Mapping[str, Said | None], asked: Mapping[str, dict]) -> str:
    """What the draft's first sheet says of them all."""
    return "".join(q.typed(got, told[q.key], asked.get(q.key, {})) for q in QUESTIONS)
