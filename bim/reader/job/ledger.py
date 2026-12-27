"""The ledger of the front door: every file, page and drawing of an upload has one end, or the run stops (drawing reader, a whole job, step 1).
Plain code. Design: architecture/design/bim-reader-job.md, "The drawing list as built", rule 1.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

ENDS = ("used", "handed on", "asked", "left out")


class Lost(Exception):
    """Something of the upload came to no end: a fault of ours, never the builder's."""


@dataclass(frozen=True)
class Line:
    item: str                      # a file's name, a page's or a drawing's id
    what: str
    end: str
    why: str


def balance(items: Mapping[str, str], ends: Mapping[str, tuple[str, str]]) -> list[Line]:
    """A line for every item (id: what it is). `ends`: id: (one of ENDS, why)."""
    lost = [f"{i} ({what})" for i, what in items.items() if ends.get(i, ("", ""))[0] not in ENDS or not ends[i][1]]
    if lost:
        raise Lost(f"{len(lost)} of {len(items)} neither used, handed on, asked about nor left out: {'; '.join(lost[:20])}")
    return [Line(i, what, *ends[i]) for i, what in items.items()]


__all__ = ["ENDS", "Line", "Lost", "balance"]
