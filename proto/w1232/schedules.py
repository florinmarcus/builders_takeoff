"""Scratch (W1.415): which pages of a job print the sizes of its doors and windows. Code only, once a job, before doors.py and openings.py
(design: bim-reader-job.md, "Which sheets print the sizes").

    python proto/w1232/schedules.py OUT.json --floors CONFIG.json ... --files PDF ...

`--floors`: the config of every plan of the job; a schedule whose tags are on none of them is only named. `--files`: every file of the job. Writes OUT.json: the
sheets, the files with a door schedule, what was left out and why. A file named in `never_open.txt`, in its own folder, one name a line, is never opened, by this
step or by the two that read its list; the run names it. Put its path in a floor's SHEETS.json as "found"; "schedules" there may still list files by hand.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Iterator, Mapping
from dataclasses import replace
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2])]
from bim.reader.job import door_schedule as ds
from bim.reader.job.door_sheet import read_words_and_rules
from bim.reader.job.opening_sheet import read_printed
from bim.reader.job.opening_tags import tags_on
from bim.reader.job.schedule_sheets import (
    Page,
    Sheet,
    find,
    left_out,
    one_of_each,
    read_found,
    read_sheet,
)

ROUND_MM = 30.0               # a tag of the plan is printed no further outside its box


NEVER = "never_open.txt"


def never(folder: Path) -> list[str]:
    """The names a person wrote in this folder's list of files nobody may open."""
    said = folder / NEVER
    return [x.strip() for x in said.read_text().splitlines() if x.strip()] if said.exists() else []


def closed(file: str) -> bool:
    return Path(file).name in never(Path(file).parent)


def pages_of(file: str, only: set[int] | None = None) -> list[Page]:
    """The pages of a file, or some of them, from 1; none of a file that is not to be opened."""
    if closed(file):
        return []
    numbers = sorted(only) if only else None
    return [Page(file, n, *p) for n, p in zip(numbers or iter(range(1, 10**6)), read_words_and_rules(Path(file), [n - 1 for n in numbers] if numbers else None), strict=False)]


def _good(file: str) -> list[Page]:
    """A file's pages; one that prints prices is emptied, so that no size comes from it."""
    pages = pages_of(file)
    out = left_out(pages)
    return [Page(p.file, p.number, (), ()) if (p.file, p.number) in out else p for p in pages]


def by_hand(more: Mapping) -> dict[str, list] | None:
    """The words and rules of every page a person listed, file by file, when nothing was searched for: they are read as before there was a search (W1.446), as one
    sheet. None where the finder's list is given: then its rules hold, for the sheets listed by hand too."""
    return None if more.get("found") else {f: list(read_words_and_rules(Path(f))) for f in dict.fromkeys(more.get("schedules", []))}


def _found(more: Mapping) -> dict:
    return json.loads(Path(more["found"]).read_text()) if more.get("found") else {}


def sheets_of(more: Mapping) -> list[Sheet]:
    """The sheets listed by hand, then those found; the same sheet once."""
    hand = [read_sheet(p) for f in dict.fromkeys(more.get("schedules", [])) for p in _good(f)]
    copies: dict[str, dict[int, tuple[str, ...]]] = {}                    # by file and page: where else the same sheet is, as the finder says
    for s in _found(more).get("sheets", []):
        copies.setdefault(s["file"], {})[s["page"]] = tuple(s["copies"])
    seen = {(s.file, s.page) for s in hand}
    found = [replace(read_found(p), copies=of[p.number]) for f, of in copies.items() for p in pages_of(f, set(of)) if (f, p.number) not in seen]
    return one_of_each(s for s in [*hand, *found] if s.rows)


def door_files(more: Mapping) -> dict[str, list]:
    """The words and rules of each file with door schedules, by its name: those listed by hand, then those found that print anything new."""
    out: dict[str, list] = {}
    had = []
    hand = list(dict.fromkeys(more.get("schedules", [])))
    for f in dict.fromkeys([*hand, *_found(more).get("doors", [])]):
        pages = [(p.words, p.rules) for p in _good(f)]
        rows = ds.read_pages(pages)
        if f in hand or rows not in had:
            out[Path(f).name if Path(f).name not in out else f] = pages
            had.append(rows)
    return out


def plan_tags(config: Path) -> set[str]:
    """The keys of the tags printed on one plan, in its box or just outside it."""
    cfg = json.loads(config.read_text())
    x0, y0, x1, y1 = cfg["plan_box_mm"]
    return {t.key for t in tags_on(read_printed(Path(cfg["plan"]))) if x0 - ROUND_MM <= t.at[0] <= x1 + ROUND_MM and y0 - ROUND_MM <= t.at[1] <= y1 + ROUND_MM}


def _every(files: list[str]) -> Iterator[Page]:
    for f in files:
        yield from pages_of(f)


def main(out: Path, floors: list[Path], files: list[str]) -> None:
    start = time.time()
    tags = {str(c): plan_tags(c) for c in floors}
    files = list(dict.fromkeys(str(Path(f).absolute()) for f in files))                  # the list is read from other folders too
    got = find(_every(files), set().union(*tags.values()))
    shut = list(dict.fromkeys(Path(f).name for f in files if closed(f)))                  # once, also when its folder is given twice
    gone = list(dict.fromkeys(x for d in dict.fromkeys(Path(f).parent for f in files) for x in never(d) if not (d / x).exists()))
    said = [*got.said(), *([f"{NEVER} names what is not there: {'; '.join(gone)}. Is the name right?"] if gone else []), *([f"not opened, as {NEVER} says: {'; '.join(shut)}"] if shut else []), *(f"the plan of {json.loads(Path(c).read_text())['storey']} prints no tag: a schedule of its openings cannot be told" for c, t in tags.items() if not t)]
    out.write_text(json.dumps({
        "sheets": [{"file": s.file, "page": s.page, "title": s.title, "tags": [r.mark for r in s.rows.values()], "copies": s.copies} for s in got.sheets],
        "doors": got.doors, "not_ours": got.not_ours, "priced": got.priced, "something_else": got.something_else, "looked": got.looked, "no_words": got.no_words, "said": said, "never_opened": shut, "never_open_not_there": gone, "seconds": round(time.time() - start, 1)}, indent=1))
    print("\n".join(said))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--floors", type=Path, nargs="+", required=True)
    ap.add_argument("--files", nargs="+", required=True)
    a = ap.parse_args()
    main(a.out, a.floors, a.files)
