"""The schedules code found in a job, put to a person at gate 1, and what the answer gives each floor (design: architecture/design/run.md, "The schedules the run
proposes"). The search itself is handed in: this file opens no drawing."""
from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from bim.run import gates
from bim.run.gates import Floor, Page

SAY, NO_SIZE = "These pages print sizes for doors and windows on your plans", "no size there, but a doubt or a word of status"


@dataclass(frozen=True)
class Shown:
    """A page that prints the sizes. `also`: the pages that print the same; `sizes`: false where it prints only a doubt, or a word of status."""
    page: Page
    tags: tuple[str, ...] = ()
    also: tuple[Page, ...] = ()
    sizes: bool = True

    @property
    def places(self) -> tuple[Page, ...]:
        return self.page, *self.also


@dataclass(frozen=True)
class Search:
    """What came of the search. `says`: what a person is told of it, what was left out among it; `failed`: why there was none."""
    shown: tuple[Shown, ...] = ()
    says: tuple[str, ...] = ()
    failed: str = ""


def agreed(found: Search, floors: Sequence[Floor], pages: Sequence[Page], home: Path, key: str, show: Callable[[Sequence[Page], Path], None],
           timed: Callable[[str, Mapping], None]) -> Path | tuple[tuple[Floor, ...], list[str]]:
    """The question a person has not answered yet, or the floors with their schedules and what the draft says of them. `home`: gate 1's folder; `key`: the search's mark."""
    floors = tuple(floors)
    if found.failed:
        return floors, [f"The search for schedules did not work, so only the pages a person listed were used: {found.failed}."]
    listed = {p for f in floors for p in f.schedules}
    new = [s for s in found.shown if not listed & set(s.places)]
    if not new and any(f.listed for f in floors):
        return floors, []
    mark = hashlib.sha256(json.dumps([key, *sorted([p.file, p.page] for p in listed), "new", *([p.file, p.page] for s in new for p in s.places)]).encode()).hexdigest()[:10]
    folder, says = home / f"schedules-{mark}", (gates.YES, gates.NO, gates.CHANGED) if new else (gates.NO, gates.CHANGED)
    gates.ask(folder, {"gate": 1, "text": _text(new, bool(listed), found.says), "says": list(says), "search": list(found.says),
                       "pages": [{**vars(s.page), "tags": list(s.tags), "also": [vars(p) for p in s.also], "prints": "sizes" if s.sizes else NO_SIZE, "larger": f"pages/{n:02}.png"} for n, s in enumerate(new, 1)]},
              lambda to: show([s.page for s in new], to))
    if (got := gates.answered(folder)) is None:
        return folder
    a = gates.schedules(got, says, {p: s.page for s in new for p in s.places}, pages)
    timed(folder.name, got)
    used = [s for s in new if a.says != gates.NO and s.page not in a.take_off]
    if not used:
        return tuple(replace(f, schedules=_once(*f.schedules, *a.add)) for f in floors), []
    # the finder's rules hold now, so what it found of the listed pages is read by them too
    here = _once(*(p for s in found.shown if s in used or listed & set(s.places) for p in s.places))
    note = f"Schedules that code found, used as a person said at gate 1: {', '.join(f'{s.page.file} page {s.page.page}' for s in used)}."
    return tuple(replace(f, schedules=tuple(p for p in _once(*f.schedules, *a.add) if p not in here), found=here) for f in floors), [note]


def _once(*pages: Page) -> tuple[Page, ...]:
    return tuple(dict.fromkeys(pages))


def _text(new: Sequence[Shown], listed: bool, says: Sequence[str]) -> str:
    if new:
        return f"{SAY}{', and your list does not hold them' if listed else ''}. Shall we use them?"
    none = says[0] if says else "no schedule found"
    return f"{none[:1].upper()}{none[1:]}. Is there one? Without a schedule a door's size is the drawn one."


__all__ = ["Search", "Shown", "agreed"]
