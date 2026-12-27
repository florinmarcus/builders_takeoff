"""Which of the sheets with one number stays: all their revisions put in order at once; no order, a question (drawing reader, a whole job, step 1).
Plain code. Design: architecture/design/bim-reader-job.md, "The drawing list as built", rule 5.
"""
from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import replace

import numpy as np

from bim.reader.job.drawing_list import Page, Question, one_a_cause
from bim.reader.job.page_view import thick
from bim.reader.job.titles import is_title, plain

ISSUES = {"S": 0, "P": 1, "T": 2, "C": 3}      # shared before any issue, preliminary, tender, construction
SAME_INK = 0.5                                  # two pages show one drawing when so much of their thick ink is in the same places
REVISION = re.compile(r"([A-Z]{0,2})(\d{0,3})(?:\.(\d+))?([A-Z]?)")


def later(a: str, b: str) -> bool | None:
    """Whether revision a comes after b; None when the two cannot be put in order. '' is no revision yet, the first of all."""
    if a == b:
        return None
    if not a or not b:
        return bool(a)
    x, y = REVISION.fullmatch(a), REVISION.fullmatch(b)
    if not x or not y or bool(x[2]) != bool(y[2]):
        return None
    if not x[2]:                                                      # letters: Z comes before AA
        return (len(a), a) > (len(b), b)
    if x[1] == y[1]:
        return (int(x[2]), int(x[3] or 0), x[4]) > (int(y[2]), int(y[3] or 0), y[4])
    return ISSUES[x[1]] > ISSUES[y[1]] if x[1] in ISSUES and y[1] in ISSUES else None


def _later(a: Page, b: Page) -> bool | None:
    """A revision that is printed and that we cannot read is in no order with any."""
    return None if a.block.unread or b.block.unread else later(a.block.revision, b.block.revision)


def _same_ink(a: Page, b: Page) -> bool:
    if a.view.share.shape != b.view.share.shape:
        return False
    best = 0.0
    for x, y in ((a.view.share, b.view.share), (a.view.pale, b.view.pale)):
        x, y = thick(x), thick(y)
        if both := int(np.logical_or(x, y).sum()):
            best = max(best, int(np.logical_and(x, y).sum()) / both)
    return best >= SAME_INK


def one_sheet(a: Page, b: Page) -> bool:
    """Two pages with one number: one sheet at two times? They show the same floors, or one shows more; else they have one title, and a plan that names no floor
    the same drawing too. The number read can be the job's: then the drawings tell the sheets apart."""
    x, y = ({(s, d.said.part, d.said.building.lower()) for d in p.drawings if d.said.kind == "floor plan" for s in d.said.storeys} for p in (a, b))
    if x and y:
        return x <= y or y <= x
    if a.block.title and plain(a.block.title) == plain(b.block.title) and is_title(a.block.title) and a.said.kind != "floor plan":
        return True
    p, q = (sorted((d.said.kind, d.said.storeys, d.said.part, d.said.building.lower()) for d in o.drawings) for o in (a, b))
    if p == q and any(s for _, s, *_ in p):
        return True
    issued = any(o.block.revision or o.block.unread for o in (a, b)) and all(any(d.box for d in o.drawings) for o in (a, b))      # the pages of a report have one number too
    return issued and _same_ink(a, b)


def drop_old(pages: Sequence[Page]) -> tuple[list[Page], list[Question]]:
    """Of the sheets that are one, the latest revision stays; the others name the page that stands for them. The order of the files changes nothing."""
    out, asks = {p.id: p for p in pages}, []
    alike: dict[tuple, list[Page]] = {}
    for p in sorted(pages, key=lambda p: not p.block.number):          # one sheet under several file names, or in a set and by itself
        key = (round(p.view.width), round(p.view.height), len(p.view.texts), min((t.text for t in p.view.texts), default=""))
        first = next((o for o in alike.get(key, []) if p.view.same_as(o.view)), None)
        if first:
            out[p.id] = replace(p, instead=first.id, why=f"the same sheet as {first.id}")
        else:
            alike.setdefault(key, []).append(p)
    groups: dict[str, list[list[Page]]] = {}
    for p in out.values():
        if p.block.number and not p.instead:
            same = groups.setdefault(re.sub(r"[^a-z0-9]", "", p.block.number.lower()), [])
            mine = [g for g in same if any(one_sheet(p, o) for o in g)]
            same[:] = [g for g in same if g not in mine] + [[*(o for g in mine for o in g), p]]
    for group in (g for same in groups.values() for g in same if len(g) > 1):
        last = sorted((p for p in group if not any(_later(o, p) for o in group)), key=lambda p: p.view.weight(), reverse=True)
        best = last[0]                                                 # the one with most on it, where the revisions do not say
        if len(last) > 1:
            names = ", ".join(f"\"{p.block.unread or p.block.revision or 'no revision'}\"" for p in last)
            asks.append(Question("which revision is the latest", f"Sheet {best.block.number} is in the folder {len(last)} times, as {names}: not the same, and nothing says which comes last.",
                                 tuple(f"{p.view.file}, page {p.view.page}" for p in last), "Everything measured from this sheet.", "The one with most on it is used.",
                                 tuple((p.id, None) for p in last), tuple(d.id for p in last if p is not best for d in p.drawings)))
        for p in group:
            if p is not best:
                out[p.id] = replace(p, instead=best.id, why=f"revision {p.block.revision or p.block.unread or 'none'} of sheet {p.block.number}; revision {best.block.revision or best.block.unread or 'none'} is used: {best.id}")
    return [out[p.id] for p in pages], one_a_cause(asks)


__all__ = ["drop_old", "later", "one_sheet"]
