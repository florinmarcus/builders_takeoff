"""The minutes a person spent, by gate and floor (design: architecture/design/run.md, rule 5), and apart from them
the minutes the run was at work, from start to stop. A time that is missing is "not timed", never a zero."""
from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

TIMES = ("shown", "answered", "pauses")
SET_UP = "set-up"                         # what a person did by hand before the run could start: boxes, scales


def whole(path: Path, words: str) -> None:
    """A file written whole or not at all. Two starts of a run may write the same one at once, so each has a passing file of its own."""
    (new := path.with_name(f"{path.stem} {os.getpid()}.new")).write_text(words, encoding="utf-8")
    new.replace(path)


def minutes(t: Mapping) -> float | None:
    """From shown to answered, less the breaks. None: a time is missing or cannot be."""
    a, b = _time(t.get("shown")), _time(t.get("answered"))
    breaks = [(_time(p.get("from")), _time(p.get("to"))) if isinstance(p, Mapping) else (None, None) for p in t.get("pauses") or ()]
    if a is None or b is None or b < a or any(x is None or y is None or y < x for x, y in breaks):
        return None
    off, last = 0.0, a
    for x, y in sorted(breaks):                               # two breaks that overlap are one, and only what lies inside counts
        x, y = max(x, last), min(y, b)
        if y > x:
            off, last = off + (y - x).total_seconds(), y
    return ((b - a).total_seconds() - off) / 60


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _time(x: object) -> datetime | None:
    """A date, a time and its offset; without the offset two times cannot be told apart."""
    try:
        t = datetime.fromisoformat(x) if isinstance(x, str) else None
    except ValueError:
        return None
    return t if t is not None and t.tzinfo is not None else None


@dataclass(frozen=True)
class Row:
    gate: str
    floor: str
    minutes: float | None                 # None: nothing here was timed
    timed: int
    not_timed: int


class Clock:
    """Every answer ever given to this run, in a file: an answer changed later keeps the minutes of the first one."""

    def __init__(self, path: Path) -> None:
        self.path = path
        had = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"answers": [], "starts": []}
        self.entries: list[dict] = had["answers"]
        self.starts: list[dict] = had.get("starts", [{"from": None, "to": None}])          # a run begun before its starts were kept: not timed

    def begin(self) -> None:
        """This start of the run, written at once: one that is killed leaves its beginning."""
        self.starts.append({"from": _now(), "to": None})
        self.save()

    def end(self) -> None:
        self.starts[-1]["to"] = _now()
        self.save()

    def worked(self) -> tuple[float | None, bool]:
        """The minutes the run was at work, this start's up to now; and whether that is all: a start that was killed has no end.
        The stops for a person fall between two starts."""
        *before, last = self.starts
        known = [minutes({"shown": x["from"], "answered": x["to"]}) for x in (*before, {**last, "to": last["to"] or _now()})]
        timed = [x for x in known if x is not None]
        return sum(timed) if timed else None, len(timed) == len(known)

    def add(self, gate: str, floor: str, at: str, answer: Mapping, times: Mapping | None = None) -> None:
        """`at`: where the answer stands; `times`: where its times do, if not in it. The last answer there read again counts once, and times put right in it take the
        place of the old ones. Another answer is one more; with the old times left in it, it is a change nobody timed."""
        t = {k: (answer if times is None else times).get(k) for k in TIMES}
        mark = hashlib.sha256(json.dumps({k: v for k, v in answer.items() if k not in TIMES}, sort_keys=True).encode()).hexdigest()[:12]
        had = [x for x in self.entries if (x["gate"], x["at"]) == (gate, at)]
        old = any((x["shown"], x["answered"]) == (t["shown"], t["answered"]) for x in had)
        if had and had[-1]["mark"] == mark:
            if not (old and minutes(had[-1]) is None and any(minutes(x) is not None for x in had)):           # else: a change nobody timed, read again
                had[-1].update(t)
            return
        if old and gate == SET_UP:
            return                                            # the sheets changed, and nobody set anything up again
        self.entries.append({"gate": gate, "floor": floor, "at": at, "mark": mark, **(dict.fromkeys(TIMES) if old else t)})

    def rows(self) -> list[Row]:
        out = []
        for gate, floor in dict.fromkeys((x["gate"], x["floor"]) for x in self.entries):
            of = [minutes(x) for x in self.entries if (x["gate"], x["floor"]) == (gate, floor)]
            timed = [x for x in of if x is not None]
            out.append(Row(gate, floor, sum(timed) if timed else None, len(timed), len(of) - len(timed)))
        return sorted(out, key=lambda r: (r.gate == SET_UP, r.gate))

    def save(self) -> None:
        its = {"answers": self.entries, "starts": self.starts, "rows": [vars(r) for r in self.rows()], "says": said(self.rows())}
        whole(self.path, json.dumps(its, indent=1))           # a run stopped here loses no minutes


def said(rows: Sequence[Row]) -> list[str]:
    """The clock in words: the gates, then their sum, then the set-up apart."""
    def much(of: Sequence[Row]) -> str:
        n = sum(r.not_timed for r in of)
        late = f"{n} answer{'s' if n > 1 else ''} not timed" if n else ""
        timed = [r.minutes for r in of if r.minutes is not None]
        return ", and ".join(x for x in (f"{sum(timed):.1f} minutes" if timed else "", late) if x) or "nothing answered yet"
    gates, by_hand = [r for r in rows if r.gate != SET_UP], [r for r in rows if r.gate == SET_UP]
    return [*(f"{_told(r.gate)}{f', {r.floor}' if r.floor else ''}: {much([r])}" for r in gates), f"All stops: {much(gates)}", *([f"Set-up by hand, apart from them: {much(by_hand)}"] if by_hand else [])]


def _told(gate: str) -> str:
    """A gate as a person is told of it: the file keeps its own name, so that a run begun before goes on."""
    for n, stop in (("1", "First"), ("2", "Second"), ("3", "Third")):
        gate = gate.replace(f"gate {n}, ", f"{stop} stop, ")
    return gate


__all__ = ["SET_UP", "TIMES", "Clock", "Row", "minutes", "said"]
