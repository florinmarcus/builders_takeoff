"""What our tool refused as not supported, over many jobs, the largest first (W1.579; design: architecture/design/evals-by-house.md, "What was refused").

    uv run python -m evals.refused P-009=RUN [P-010=RUN ...]

It reads the status files of runs that are done, and prints ids of houses, floors by number, names of our own list and m2: no word of a drawing."""
from __future__ import annotations

import json
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from evals.net_gross import Stopped, last_facts


@dataclass(frozen=True)
class Floor:
    house: str
    number: int                           # the lowest first
    name: str                             # in our list of what is not supported
    found_m2: float                       # in its rooms
    no_room_m2: float                     # in no room: rough


def of_run(house: str, run: Path) -> list[Floor]:
    """The floors of a run that its last start refused. One with no draft, as it waits at a stop or broke off, tells nothing: it is never "none refused"."""
    from bim.run.refusals import KEY
    from bim.run.run import READING
    first, facts = run / "gate1" / "answer.json", last_facts(run)
    if not first.exists() or ("draft", "") not in facts:      # told last of all, when the draft is there
        raise Stopped(f"{house}: its folder has no run that came to a draft: it waits at a stop, broke off, or is none")
    order = [f["name"].strip() for f in json.loads(first.read_text(encoding="utf-8"))["floors"]]
    no = {st: x[KEY] for (step, st), x in facts.items() if step == READING and KEY in x}
    if any(not {"name", "found_m2", "in_no_room_m2"} <= set(x) for x in no.values()):
        raise Stopped(f"{house}: its status file does not say how many m2 were refused")
    return [Floor(house, n, x["name"], x["found_m2"], sum(x["in_no_room_m2"])) for n, st in enumerate(order, 1) if (x := no.get(st))]


def table(of: Sequence[Floor], houses: int) -> list[str]:
    out = [f"{len(of)} floors refused, on {len({x.house for x in of})} of {houses} houses."]
    for name in sorted({x.name for x in of}, key=lambda name: -sum(x.found_m2 + x.no_room_m2 for x in of if x.name == name)):
        mine = sorted((x for x in of if x.name == name), key=lambda x: -(x.found_m2 + x.no_room_m2))
        out += [f"\n{name}: {len(mine)} floors", "| House | Floor | m2 in rooms | about m2 in no room |", "|---|---|---|---|",
                *(f"| {x.house} | {x.number} | {x.found_m2:.1f} | {x.no_room_m2:.1f} |" for x in mine)]
    return out


def main(argv: Sequence[str] | None = None) -> int:
    runs = [x.partition("=")[::2] for x in (sys.argv[1:] if argv is None else argv)]
    if not runs or any(not re.fullmatch(r"[A-Z]-\d{3}", h) for h, _ in runs) or len(dict(runs)) < len(runs):
        raise SystemExit("Stopped: give each house once, by its id, as P-009=RUN")
    try:
        print("\n".join(table([x for h, run in runs for x in of_run(h, Path(run))], len(runs))))
    except Stopped as e:
        raise SystemExit(f"Stopped: {e}") from e
    return 0


if __name__ == "__main__":
    sys.exit(main())
