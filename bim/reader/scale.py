"""The sheet's printed scale, read from its text (drawing reader, step 1). Plain code, no model.
Flow doc: architecture/design/bim-reader.md.

A missing or unclear scale is a question, never a guess (AGENTS.md rule 4): `scale_of` returns None and says why.
"""
from __future__ import annotations

import re
from collections import Counter

SCALE_RE = re.compile(r"(?<![\d.])1\s*:\s*(\d{1,4})(?![\d.])")
SCALES = {1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 1250, 2500}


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
