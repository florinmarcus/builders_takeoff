"""What a run took in time and questions, in words for the draft's first sheet (design: architecture/design/run.md, "Minutes and calls"). The AI's time on a
floor and the time the house took are two things: two floors are read side by side. No money."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

from bim.reader.floor import asked
from bim.run.clock import Clock


def said(clock: Clock, job: Path, floors: Mapping[str, Sequence[Path]]) -> list[str]:
    """`job`: where the question of what the job is keeps its record; `floors`: for each floor the folders of its readings, one for each scale."""
    of = {name: [x for at in folders for x in asked.questions(at)] for name, folders in floors.items()}
    untold = {name for name, folders in floors.items() if any(_before(at) for at in folders)}
    out = [_floor(name, its, name in untold) for name, its in of.items() if its or name in untold]
    took, whole = clock.worked()
    calls = [x for its in (*of.values(), asked.questions(job)) for x in its]
    return [*out, f"The house took {_least(took is not None and not whole)}{_minutes(took)}, waiting at the stops left out. "
            f"The AI was asked {_least(bool(untold))}{_times(len(calls))}."]


def _before(reading: Path) -> bool:
    """Whether some of it was asked before questions were counted: answers are there, and no record of them."""
    return (reading / asked.BEFORE).exists() or not (reading / asked.NAME).exists() and any(reading.rglob("*_raw.json"))


def _floor(name: str, its: Sequence[Mapping], untold: bool) -> str:
    if untold and not its:
        return f"{name}: how long the AI worked on this floor was not kept."
    short = untold or any("how" not in x for x in its)        # put when a run was stopped: nobody knows how long it took
    worked = _minutes(sum(x.get("seconds", 0) for x in its) / 60)
    return f"{name}: the AI worked {_least(short)}{worked} on this floor, and was asked {_least(untold)}{_times(len(its))}."


def _least(short: bool) -> str:
    return "at least " if short else ""


def _minutes(x: float | None) -> str:
    return "a time that was not kept" if x is None else "less than a minute" if x < 0.5 else "1 minute" if round(x) == 1 else f"{x:.0f} minutes"


def _times(n: int) -> str:
    return "once" if n == 1 else f"{n} times"


__all__ = ["said"]
