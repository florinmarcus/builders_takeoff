"""The plan's pictures for the AI (proto/w1232/find.py, `tiles`): what is drawn on them, and in what order. Needs pymupdf (the bim group)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

pymupdf = pytest.importorskip("pymupdf")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "proto" / "w1232"))
import find


def test_ids_that_overlap_are_drawn_one_over_the_other_in_order(tmp_path):
    """The later id's box hides the words of the one under it, as when each was drawn by itself."""
    (doc := pymupdf.open()).new_page(width=400, height=400)
    doc.save(tmp_path / "p.pdf")

    def picture(name, tags):
        (tmp_path / name).mkdir()
        find.tiles(tmp_path / "p.pdf", (0, 0, 100, 100), tags, tmp_path / name)
        whole = pymupdf.Pixmap(str(tmp_path / name / "plan_r0_c0.png"))
        u, v = (at + 30 * find.PX_MM for at in (60, 24))
        return [whole.pixel(x, y) for x in range(u, u + 5 * find.PX_MM) for y in range(v - 2 * find.PX_MM, v)]          # inside the box, off its edge
    over = picture("two", [((30, 30), "MMM"), ((30, 30), "III")])
    assert over == picture("one", [((30, 30), "III")]) and over != picture("other", [((30, 30), "MMM")])
