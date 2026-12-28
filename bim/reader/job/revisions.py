"""Which of the sheets with one number stays: all their revisions put in order at once; no order, a question (drawing reader, a whole job, step 1).
Plain code. Design: architecture/design/bim-reader-job.md, "The drawing list as built", rule 5.
"""
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import replace

import numpy as np

from bim.reader.job.drawing_list import Drawing, Page, Question, one_a_cause
from bim.reader.job.page_view import thick
from bim.reader.job.title_block import BY_LABEL, later
from bim.reader.job.titles import plain

SAME_INK = 0.5                                  # two pages show one drawing when so much of their thick ink is in the same places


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


def _content(p: Page, all_: bool = False) -> Counter:
    """What a page shows, by everything the titles name; one that names no floor by its title too. The drawings found on it and its schedules: a title with no drawing can be a line of a
    note, and a floor it names is asked about if it has no plan. `all_`: those too. A page with nothing of this: the sheet's own title."""
    said = [(d.said, d.title) for d in p.drawings if _is_named(d) and (all_ or d.box or d.said.kind == "schedule")] or [(p.said, p.block.title)]
    return Counter((s.kind, s.storeys, s.building, s.part, s.purpose, s.rank, s.status, "" if s.storeys else plain(title)) for s, title in said)


def _is_named(d: Drawing) -> bool:
    return d.said.kind not in ("", "other") and bool(d.said.storeys or d.title)


def one_sheet(old: Page, new: Page) -> bool:
    """Two pages with one number: is the new one the old one again, so that nothing is lost with the old one? Only when the new one names every drawing the old one shows, in kind, floor,
    purpose, status, building and part. Where the old one has a drawing with no name, or none names a floor, the ink must confirm it: "Details" is the title of many sheets."""
    was = _content(old)
    if not was <= _content(new, all_=True):
        return False
    if any(d.box and _is_named(d) and d.said.storeys for d in old.drawings) and all(_is_named(d) for d in old.drawings if d.box):
        return True
    return all(any(d.box for d in o.drawings) for o in (old, new)) and any(o.block.revision or o.block.unread for o in (old, new)) and _same_ink(old, new)      # the pages of a report have one number too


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
    groups: dict[str, list[Page]] = {}
    for p in out.values():
        if p.block.number_how == BY_LABEL and not p.instead:            # a number found by the file's name proves no revision
            groups.setdefault(re.sub(r"[^a-z0-9]", "", p.block.number.lower()), []).append(p)
    for group in groups.values():
        after: dict[str, Page] = {}
        for p in group:
            if newer := [o for o in group if _later(o, p) and one_sheet(p, o)]:
                after[p.id] = next(o for o in newer if not any(_later(x, o) for x in newer))
        rest = sorted((p for p in group if p.id not in after), key=lambda p: (_content(p).total(), p.view.weight()), reverse=True)
        while rest:                                                    # the one with most on it, where the revisions do not say
            best = rest.pop(0)
            if not (same := [o for o in rest if one_sheet(o, best) and not _later(o, best)]):
                continue
            rest = [o for o in rest if o not in same]
            after |= {o.id: best for o in same}
            alike = [best, *same]
            names = ", ".join(f"\"{p.block.unread or p.block.revision or 'no revision'}\"" for p in alike)
            asks.append(Question("which revision is the latest", f"Sheet {best.block.number} is in the folder {len(alike)} times, as {names}: not the same, and nothing says which comes last.",
                                 tuple(f"{p.view.file}, page {p.view.page}" for p in alike), "Everything measured from this sheet.", "The one with most on it is used.",
                                 tuple((p.id, None) for p in alike), tuple(d.id for p in same for d in p.drawings)))
        left = [p for p in group if p.id not in after]
        for p in left:                                                 # by title, number and revision it could be the old one of another; its lines do not say so
            if newer := [o for o in left if _later(o, p) and _content(o) == _content(p)]:
                asks.append(Question("a sheet that may be an old one", f"Sheet {p.block.number} \"{p.block.title or p.drawings[0].title}\" is there as revision {p.block.revision or 'none'} and as {newer[0].block.revision}, and they do not look alike.",
                                     ("the later one replaces it", "they are two sheets, both count"), "What is only on the earlier one, counted or not.", "Both are kept.", ((p.id, None), (newer[0].id, None)), tuple(d.id for d in p.drawings)))
        for p in group:
            if p.id in after:
                best = after[p.id]
                while best.id in after:
                    best = after[best.id]
                out[p.id] = replace(p, instead=best.id, why=f"revision {p.block.revision or p.block.unread or 'none'} of sheet {p.block.number}; revision {best.block.revision or best.block.unread or 'none'} is used: {best.id}")
    return [out[p.id] for p in pages], one_a_cause(asks)


__all__ = ["drop_old", "one_sheet"]
