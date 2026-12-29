"""The sheet's printed scale, read from its text (drawing reader, step 1). Plain code, no model.
Flow doc: architecture/design/bim-reader.md; the paper size: bim-reader-job.md, "A printed scale holds for its paper".

A missing or unclear scale is a question, never a guess (AGENTS.md rule 4): `scale_of` returns None and says why.
"""
from __future__ import annotations

import re
from collections import Counter

SCALE_RE = re.compile(r"(?<![\d.])1\s*:\s*(\d{1,4})(?![\d.])")
SCALES = {1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 1250, 2500}
PAPER_MM = {"A0": (1189, 841), "A1": (841, 594), "A2": (594, 420), "A3": (420, 297), "A4": (297, 210)}
SAME_PAPER = 0.05                       # of each side: room for a trim or crop marks; the next A size is 41% bigger
SIZE_BOX = r"(?:(?:sheet|paper|page|original)\s+size\s*:?|\bsize\s*:)"
PAPER_RE = re.compile(rf"(?:@|\b(?:scales?|1\s*:\s*\d{{1,4}})\s*:?\s*(?:at|on)\b|{SIZE_BOX})[\s(]*(A[0-4])(?![\w-]|[./]\d)|(?<![\w-])(A[0-4])\s+(?:sheet|paper)\b", re.IGNORECASE)


def scale_of(texts: list[str], page_scales: list[int] | None = None) -> tuple[int | None, str]:
    """The sheet's scale from its text. Returns (scale, how). One scale printed: that one. Several: the one the
    title block says ('Scale 1:50'), else None. None: a question, never a guess."""
    found = [int(m.group(1)) for t in texts for m in SCALE_RE.finditer(t) if int(m.group(1)) in SCALES]
    found += page_scales or []
    if not found:
        return None, "no scale printed"
    c = Counter(found)
    if len(c) == 1:
        return found[0], f"printed 1:{found[0]}"
    joined = " ".join(texts)
    m = re.search(r"scale[^0-9]{0,15}1\s*:\s*(\d{1,4})", joined, re.IGNORECASE)
    if m and int(m.group(1)) in SCALES:
        return int(m.group(1)), f"title block 1:{m.group(1)} (also printed: {sorted(c)})"
    return None, f"several scales printed: {sorted(c)}"


def paper_sizes(texts: list[str]) -> list[str]:
    """The paper sizes the sheet prints: beside a scale or a size word, or alone on a line where the sheet has a "size:" box."""
    boxed = any(re.fullmatch(SIZE_BOX, t.strip(), re.IGNORECASE) for t in texts)
    return sorted({(a or b).upper() for a, b in PAPER_RE.findall(" ".join(texts))} | ({t.strip() for t in texts} & set(PAPER_MM) if boxed else set()))


def page_scale(texts: list[str], page_mm: tuple[float, float], told: float | None = None) -> tuple[float | None, str]:
    """The page's own scale, and how: `scale_of`, where the page is the paper it is printed for. `told`: the user's setting. None: a question.
    Words after "; " are what a person must know of a scale that is used."""
    (scale, how), sizes, sides = scale_of(texts), paper_sizes(texts), sorted(page_mm, reverse=True)
    if scale is None:
        return None, how
    long, short = [p / q for p, q in zip(PAPER_MM[sizes[0]], sides, strict=True)] if len(sizes) == 1 else (1, 1)
    if max(abs(long - 1), abs(short - 1)) <= SAME_PAPER:
        if told and told != scale:
            return None, f"The settings say 1:{told:g}, the sheet has {how}. Which one is it?"
        return scale, how if len(sizes) == 1 else f"{how}; paper size not checked: {' and '.join(sizes) or 'none'} printed"
    name = next((f"{n}, " for n, s in PAPER_MM.items() if all(abs(a / b - 1) <= SAME_PAPER for a, b in zip(s, sides, strict=True))), "")
    both = "the scale is printed for {} paper, {} x {} mm, and this page is {}{:.0f} x {:.0f} mm".format(sizes[0], *PAPER_MM[sizes[0]], name, *sides)
    real, shape = scale * (long + short) / 2, abs(long / short - 1) <= SAME_PAPER
    real = next((s for s in sorted(SCALES) if abs(real - s) <= 0.02 * s), round(real, 1))
    if told and (not shape or abs(told - real) <= 0.01 * real):        # a page of another shape: only the user can say
        return told, f"{how}; measured at 1:{told:g} by the settings{'' if shape else ', paper size not checked'}: {both}"
    ask = f"That makes it 1:{real:g}. Is it? Then give \"scale\": {real:g} in the settings" if shape else "The page's own scale cannot be worked out. Give it as \"scale\" in the settings"
    return None, (f"The settings say 1:{told:g}, but the sheet has " if told else "") + f"{how}: {both}. {ask}, or give the {sizes[0]} sheet."
