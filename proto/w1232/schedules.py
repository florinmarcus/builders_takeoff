"""Scratch (W1.415): which pages of a job print the sizes of its doors and windows. Code only, once a job, before doors.py and openings.py
(design: reader-windows.md, "Which sheets print the sizes").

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

import pymupdf

sys.path[:0] = [str(Path(__file__).resolve().parents[2])]
from bim.reader.job import door_schedule as ds
from bim.reader.job.door_sheet import read_words_and_rules
from bim.reader.job.plan_words import plan_numbers, plan_tags
from bim.reader.job.schedule_sheets import (
    Bands,
    Page,
    Sheet,
    empty,
    find,
    left_out,
    one_of_each,
    read_found,
    read_sheet,
    rest_of,
)

NEVER = "never_open.txt"


def never(folder: Path) -> list[str]:
    """The names a person wrote in this folder's list of files nobody may open."""
    said = folder / NEVER
    return [x.strip() for x in said.read_text(encoding="utf-8-sig").splitlines() if x.strip()] if said.exists() else []


def closed(file: str) -> bool:
    return Path(file).name.casefold() in {x.casefold() for x in never(Path(file).parent)}          # a disk may take "A.PDF" and "a.pdf" for one file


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
    return [empty(p) if (p.file, p.number) in out else p for p in pages]


def by_hand(more: Mapping) -> dict[str, list] | None:
    """The words and rules of every page a person listed, file by file, when nothing was searched for: they are read as before there was a search (W1.446), as one
    sheet. None where the finder's list is given: then its rules hold, for the sheets listed by hand too."""
    if more.get("found"):
        return None
    out: dict[str, list] = {}
    for f in _open(more):
        out[_named(f, out)] = list(read_words_and_rules(Path(f)))
    return out


def _open(more: Mapping) -> list[str]:
    """The files listed by hand, once, without those nobody may open: these are named."""
    files = list(dict.fromkeys(more.get("schedules", [])))
    for f in filter(closed, files):
        print(f"{f}: not opened, as {NEVER} says")
    return [f for f in files if not closed(f)]


def _named(file: str, had: Mapping) -> str:
    """A file's name; its whole path where another file has that name."""
    return Path(file).name if Path(file).name not in had else _whole(file)


def _found(more: Mapping) -> dict:
    return json.loads(Path(more["found"]).read_text(encoding="utf-8")) if more.get("found") else {}


def sheets_of(more: Mapping) -> list[Sheet]:
    """The sheets listed by hand, then those found, and the pages that only doubt a tag; the same sheet once."""
    return one_of_each(s for s, _ in _sheets(more) if s.rows)


def besides(more: Mapping, bands: Bands) -> list[Sheet]:
    """The same, for the inside doors: without the rows the door schedules' reader has read, wherever the same sheet is. `bands`: by file as listed, and page."""
    bands = {(_whole(f), n): b for (f, n), b in bands.items()}
    every = _sheets(more)
    pages = {(_whole(p.file), p.number): p for _, p in every}
    home = {(_whole(f), n): s for s in one_of_each(s for s, _ in every) for f, n in s.places}
    out = []
    for s, p in every:
        of = [(_whole(f), n) for x in (s, home[_whole(s.file), s.page]) for f, n in x.places]
        read = next((x for x in of if x in bands), None)                       # here first, else the copy that was read as a door schedule
        if read:
            p = pages.get(read) or next(iter(pages_of(read[0], {read[1]})), p)
            rest = rest_of(p, bands[read])
            s = replace(rest, rows={k: r for k, r in rest.rows.items() if k in s.rows})
        out.append(s)
    return one_of_each(s for s in out if s.rows)


def _whole(file: str) -> str:
    return str(Path(file).absolute())


def _sheets(more: Mapping) -> list[tuple[Sheet, Page]]:
    out = [(read_sheet(p), p) for f in _open(more) for p in _good(f)]
    seen = {(_whole(p.file), p.number) for _, p in out}
    for f in dict.fromkeys(p.file for _, p in out):
        if gone := [str(p.number) for _, p in out if p.file == f and not p.words]:
            print(f"{f}: page {', '.join(gone)}: nothing read, as it prints no words, or a price")
    for kind in ("sheets", "doubted"):
        listed: dict[str, dict[int, dict]] = {}
        for x in _found(more).get(kind, []):
            listed.setdefault(x["file"], {})[x["page"]] = x
        for f, of in listed.items():
            for p in pages_of(f, set(of)):
                if (_whole(f), p.number) not in seen:
                    s = replace(read_found(p), copies=tuple((c[0], c[1]) for c in of[p.number]["copies"]))
                    if kind == "doubted":
                        s = replace(s, rows={k: r for k, r in s.rows.items() if r.mark in of[p.number]["tags"]})
                    out.append((s, p))
    return out


def door_files(more: Mapping) -> tuple[dict[str, list], dict[str, str], Bands]:
    """The words and rules of each file with door schedules, by its name: those listed by hand, then those found whose rows print anything else, word for word; where each file is; and where
    the rows stand in a file left out because it prints the same rows."""
    out: dict[str, list] = {}
    where: dict[str, str] = {}
    same: Bands = {}
    had = []
    hand = list(dict.fromkeys(more.get("schedules", [])))
    for f in dict.fromkeys([*hand, *_found(more).get("doors", [])]):
        if _whole(f) in map(_whole, where.values()):
            continue
        pages = [(p.words, p.rules) for p in _good(f)]
        taken: list[list[ds.Box]] = []
        asked: dict[str, dict] = {}
        rows = ds.read_pages(pages, taken=taken, asked=asked)
        prints = [[w for w, at in p[0] if any(b[0] <= (at[0] + at[2]) / 2 <= b[2] and b[1] <= (at[1] + at[3]) / 2 <= b[3] for b in boxes)] for p, boxes in zip(pages, taken, strict=True) if boxes]
        rows = rows, asked, prints                                             # what is not read yet too: the AI may say what a heading means, and two files differ under it
        if f in hand or rows not in had:
            name = _named(f, out)
            out[name], where[name] = pages, f
            had.append(rows)
        else:
            same |= {(f, n): boxes for n, boxes in enumerate(taken, 1) if boxes}
    return out, where, same


def _is_locked(file: str) -> bool:
    with pymupdf.open(file) as pdf:
        return bool(pdf.needs_pass)


def _every(files: list[str], broken: list[str]) -> Iterator[Page]:
    """The pages of every file; `broken` gets the name of each that cannot be read: it does not stop the search of the others."""
    for f in files:
        try:
            if not closed(f) and _is_locked(f):
                broken.append(Path(f).name)
                continue
            pages = pages_of(f)
        except (OSError, RuntimeError):                       # damaged or not there: RuntimeError is what PyMuPDF raises of it
            broken.append(Path(f).name)
            continue
        yield from pages


def main(out: Path, floors: list[Path], files: list[str]) -> None:
    start = time.time()
    tags = {str(c): plan_tags(c) for c in floors}
    files = list(dict.fromkeys(str(Path(f).absolute()) for f in files))                  # the list is read from other folders too
    broken: list[str] = []
    got = find(_every(files, broken), set().union(*tags.values()), set().union(*map(plan_numbers, floors)))
    shut = list(dict.fromkeys(Path(f).name for f in files if closed(f)))                  # once, also when its folder is given twice
    gone = list(dict.fromkeys(x for d in dict.fromkeys(Path(f).parent for f in files) for x in never(d) if x.casefold() not in {p.name.casefold() for p in d.iterdir()}))
    said = [*got.said(), *([f"could not be read (damaged, not there, or behind a password): {'; '.join(broken)}"] if broken else []), *([f"{NEVER} names what is not there: {'; '.join(gone)}. Is the name right?"] if gone else []), *([f"not opened, as {NEVER} says: {'; '.join(shut)}"] if shut else []), *(f"the plan of {json.loads(Path(c).read_text(encoding='utf-8'))['storey']} prints no tag: a schedule of its openings cannot be told" for c, t in tags.items() if not t)]
    out.write_text(
        json.dumps(
            {
                "sheets": [
                    {"file": s.file, "page": s.page, "title": s.title, "tags": [r.mark for r in s.rows.values()], "copies": s.copies} for s in got.sheets
                ],
                "doubted": [{"file": s.file, "page": s.page, "tags": [r.mark for r in s.rows.values()], "copies": s.copies} for s in got.doubted],
                "doors": got.doors,
                "not_ours": got.not_ours,
                "priced": got.priced,
                "left_out": [vars(x) for x in got.left_out],
                "headless": got.headless,
                "numbered": got.numbered,
                "bare_no": got.bare_no,
                "something_else": got.something_else,
                "looked": got.looked,
                "no_words": got.no_words,
                "said": said,
                "not_read": broken,
                "never_opened": shut,
                "never_open_not_there": gone,
                "seconds": round(time.time() - start, 1),
            },
            indent=1,
        ),
        encoding="utf-8",
    )
    print("\n".join(said))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--floors", type=Path, nargs="+", required=True)
    ap.add_argument("--files", nargs="+", required=True)
    a = ap.parse_args()
    main(a.out, a.floors, a.files)
