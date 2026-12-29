"""The step of the grid a sheet's lines are drawn on (W1.354). Drawn cases, invented values."""
import random

import pytest

from bim.reader.job.grid_step import grid_step
from bim.reader.sheet_vectors import Segment


def drawn(step, n=300, off=0.0, seed=1):
    """`n` lines with ends anywhere, each end rounded to a grid of `step` paper mm as a printer does, then to 0.0001 as the sheet is read;
    `off`: this share of the lines is on no grid."""
    r = random.Random(seed)
    def at(free):
        v = r.uniform(20, 60)
        return round(v if free or not step else round(v / step) * step, 4)
    return [Segment((at(f), at(f)), (at(f), at(f)), 0.2, i) for i in range(n) for f in [r.random() < off]]


@pytest.mark.parametrize("step", [25.4 / 2400, 25.4 / 1200, 25.4 / 720, 25.4 / 600, 25.4 / 300])
def test_the_step_is_read_off_the_line_ends(step):
    assert grid_step(drawn(step)) == pytest.approx(step, abs=0.0005)


def test_a_few_lines_on_no_grid_do_not_hide_it():
    assert grid_step(drawn(25.4 / 600, off=0.02)) == pytest.approx(25.4 / 600, abs=0.0005)


@pytest.mark.parametrize("lines", [[], drawn(25.4 / 600, n=5), drawn(None), drawn(0.001), drawn(25.4 / 600, off=0.8)],
                         ids=["nothing drawn", "too few lines", "no grid", "finer than the rounding", "most lines on no grid"])
def test_no_step_is_told_where_there_is_none(lines):
    assert grid_step(lines) is None
