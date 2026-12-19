"""Stage hashes of the walls stage (design: testing.md, "The isolation gates"): the same page gives the same hashes;
another page moves them; the real-run code numbers carry them, numbers and hashes only."""
import sys
from pathlib import Path

import pytest

from tests.test_finders import outline_of
from tests.test_reader_offer import BOX, SCALE, TITLE, U, tiny_sheet

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

pytest.importorskip("pymupdf")


def test_the_same_page_gives_the_same_hashes_and_another_page_moves_them(tmp_path):
    from bim.reader.sheet_vectors import read_vectors
    from bim.reader.wall_faces import candidates_of
    box = tiny_sheet(tmp_path / "box.pdf", texts=[TITLE, SCALE], walls=BOX)
    u = tiny_sheet(tmp_path / "u.pdf", texts=[TITLE, SCALE], walls=U)
    given = outline_of(BOX)
    a, b = candidates_of(read_vectors(box), "00", outline=given), candidates_of(read_vectors(box), "00", outline=given)
    c = candidates_of(read_vectors(u), "00", outline=given)
    assert a.hashes == b.hashes and set(a.hashes) == {"candidates", "bands", "externals"}
    assert all(a.hashes[k] != c.hashes[k] for k in a.hashes)


def test_the_code_numbers_carry_the_habits_and_the_hashes(tmp_path):
    import real_run as rr
    got = rr.code_numbers(tiny_sheet(tmp_path / "box.pdf", texts=[TITLE, SCALE], walls=BOX), outline_of(BOX))
    assert got["kind"] == rr.PERFECT and got["habits"] == [] and len(got["hashes"]) == 3
