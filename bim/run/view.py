"""The viewer's file at the end of a run, and which making of the draft this is (design: architecture/design/viewer.md, "On disk").
A fault in it never costs the draft."""
from __future__ import annotations

import json
import shutil
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from functools import partial
from pathlib import Path

from bim import faults
from bim.draft.takeoff import Draft
from bim.joblist.answers import Work
from bim.run import whole
from bim.run.status import DONE, FAILED, Status
from bim.viewer.scene import About, Floor, scene

FOLDER, NOW = "viewer", "the-house.js"
PAGE = Path(__file__).parents[1] / "viewer" / "page"         # what a person opens: `index.html` in the run's own folder
STEP = "the viewer's file"


@dataclass(frozen=True)
class Edition:
    """One making of the draft. The draft's first sheet and the viewer say the same."""
    number: int
    at: datetime

    @property
    def words(self) -> str:
        return f"Edition {self.number}, {self.at.day} {self.at:%b %Y, %H:%M}."


def edition(home: Path) -> Edition:
    """One more than the drafts made before, which every start moves aside, and than the files the viewer has: no number is given twice."""
    made = sum((p / "draft").exists() for p in (home / "earlier").glob("*"))
    files = [int(n) for p in (home / FOLDER).glob("house.*.js") if (n := p.name.split(".")[1]).isdigit()]
    return Edition(1 + max([made, *files]), datetime.now().astimezone())


Shown = tuple[Mapping[str, str], Sequence[Floor]]           # `made_by`, `job` and `run`, and the floors


def write(home: Path, e: Edition, shown: Callable[[], Shown], works: Sequence[Work], d: Draft, status: Status) -> Path | None:
    """The file of this edition, whole or not at all, a copy of it under the name that the page opens, and the page beside it.
    Whatever goes wrong here is told, and the draft, which is written by now, stands."""
    try:
        its, floors = shown()
        said = scene(About(its["made_by"], its["job"], its["run"], e.number, f"{e.at:%Y-%m-%dT%H:%M}"), floors, works, d)
        to = home / FOLDER / f"house.{e.number}.js"
        to.parent.mkdir(parents=True, exist_ok=True)
        whole.write(to, as_script(said))
        for p, name in (*((p, p.name) for p in PAGE.iterdir()), (to, NOW)):                   # the house last, when its page is there
            whole.by_way_of(to.with_name(name), partial(shutil.copyfile, p))
    except Exception as x:                                    # not one of its faults may cost a draft
        faults.log(x, faults.RUN, step=STEP, recovered="the draft has no viewer's file")
        status.tell(STEP, FAILED, why=f"a fault in the program: {type(x).__name__}")          # its words may hold a path or a name
        return None
    status.tell(STEP, DONE, at=to.relative_to(home).as_posix())
    return to


def as_script(said: Mapping) -> str:
    """Inside one call, as a page opened from a folder may load a script and no data. It may stand inside a page too, so no "<" is left in it."""
    return f"house({json.dumps(said, allow_nan=False, separators=(',', ':')).replace('<', chr(92) + 'u003c')});\n"


__all__ = ["FOLDER", "NOW", "Edition", "Floor", "as_script", "edition", "write"]
