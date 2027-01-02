"""The pages of the folder that no floor was read with: how the draft names them (W1.588; design: architecture/design/draft.md, "Pages not used").
The first sheet has one line; each page stands on a sheet of its own at the end."""
from __future__ import annotations

from collections.abc import Collection, Sequence

from bim.run.gates import Page

MOST = 12                                 # a guess: the most that the first sheet names
DRAWN = "A plan, a section or an elevation"


def note(left: Sequence[Page], drawn: Collection[Page]) -> list[str]:
    """`drawn`: the pages whose title is a plan, a section or an elevation, as far as the first stop kept them."""
    if not left:
        return []
    n, of = len(left), [f"{p.file} page {p.page}" for p in left if p in drawn]
    said = f"{n} page{'s' if n > 1 else ''} of the folder {'were' if n > 1 else 'was'} not used: see the sheet 'Pages not used'."
    if of:
        more = f", and {len(of) - MOST} more, first on that sheet" if len(of) > MOST else ""
        said += f" By title, plans, sections or elevations among them: {', '.join(of[:MOST])}{more}. Please look if one should have been used."
    return [said]


def rows(left: Sequence[Page], drawn: Collection[Page]) -> list[tuple[str, int, str]]:
    """A row a page, those a person may miss first."""
    return [(p.file, p.page, DRAWN if p in drawn else "") for p in sorted(left, key=lambda p: p not in drawn)]


__all__ = ["MOST", "note", "rows"]
