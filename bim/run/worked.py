"""What a run took in time and questions, in words for the draft's first sheet (design: architecture/design/run.md, "Minutes and calls"). The AI's time on a
floor and the time the house took are two things: two floors are read side by side. No money."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

from bim.reader.floor import asked
from bim.run.clock import Clock


def said(clock: Clock, others: Sequence[Path], floors: Mapping[str, Sequence[Path]]) -> list[str]:
    """`floors`: for each floor of this draft the folders of its readings, one for each scale; `others`: where else the run asked, which counts for the house
    alone: what the job is, and a floor that was called by another name or left out since."""
    of = {name: [x for at in folders for x in asked.questions(at)] for name, folders in floors.items()}
    untold = {name for name, folders in floors.items() if any(map(asked.is_short, folders))}
    out = [_floor(name, its, name in untold) for name, its in of.items() if its or name in untold]
    took, whole = clock.worked()
    calls = [x for its in (*of.values(), *map(asked.questions, others)) for x in its]
    readings = [*others, *(at for folders in floors.values() for at in folders)]
    short = bool(untold) or any(map(asked.is_short, others))
    if short and not calls:                                   # read before any of it was kept: the minutes of this start alone would pass for the house's
        return [*out, *_carried(readings)]
    return [*out, f"The house took {_minutes(took, not whole)}, waiting at the stops left out. "
            f"The AI was asked {_least(short)}{_times(len(calls))}.", *_carried(readings)]


def _carried(readings: Sequence[Path]) -> list[str]:
    """One line where a house was read through more than one version of the program: an answer may be another one by that alone (W1.548)."""
    its = [x for x in asked.programs(readings) if x != asked.NOT_TOLD]
    if len(its) < 2:
        return []
    return ["The AI's answers came through more than one version of the program that carries our questions: "
            f"{', '.join(its[:-1])} and {its[-1]}. That alone may make an answer another one."]


def _floor(name: str, its: Sequence[Mapping], untold: bool) -> str:
    if untold and not its:
        return f"{name}: how long the AI worked on this floor was not kept."
    short = untold or any("how" not in x for x in its)        # put when a run was stopped: nobody knows how long it took
    known = [x["seconds"] for x in its if "seconds" in x]
    return f"{name}: the AI worked {_minutes(sum(known) / 60 if known else None, short)} on this floor, and was asked {_least(untold)}{_times(len(its))}."


def _least(short: bool) -> str:
    return "at least " if short else ""


def _minutes(x: float | None, short: bool) -> str:
    """`short`: more time passed than is known."""
    if x is None:
        return "a time that was not kept"
    if x <= 0.5:                                              # half a minute rounds to none
        return "a time that was not kept in full" if short else "less than a minute"
    return f"{_least(short)}{'1 minute' if round(x) == 1 else f'{x:.0f} minutes'}"


def _times(n: int) -> str:
    return "once" if n == 1 else f"{n} times"


__all__ = ["said"]
