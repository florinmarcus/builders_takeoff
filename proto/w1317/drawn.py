"""Scratch (W1.317): the draft take-off of the small house of the tests, drawn by code, so a person can open one. Every number in it is invented.

    uv run python proto/w1317/drawn.py OUT_DIR
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2])]
from bim.bimmodel import Source
from bim.draft.takeoff import Draft, draft
from bim.draft.workbook import write
from bim.joblist import by_eye as eye
from bim.joblist import held, needs, nrm
from bim.joblist import lines as li
from tests import joblist_house as d

GROUND, FIRST = "Ground floor", "First floor"


def made() -> Draft:
    """Two storeys, one ground floor height read by eye, a door whose width was not read and an outside door."""
    high = eye.Height(2.4, Source("S-1", 1, "read by eye: ceiling height 2400"), (), False)
    unread = d.door(2, "V", (1.0, 3.95), mark=None, hole_w=[None, "missing"], leaf_w=[None, "missing"])
    out = [{"id": "K1", "wall": "S", "at": [2.0, -0.15], "hole": [1.0, 2.1], "mark": "X1"}]
    h = held.hold([held.Reading(GROUND, d.ground(), d.doors(d.door(1, "P", (5.05, 3.0)), unread, outside=out), 50, "P-1", seen=(high,)),
                   held.Reading(FIRST, d.upper(), d.doors(d.door(3, "P", (5.05, 3.0), fire="FD30")), 50, "P-2")])
    lines = li.lines(h, nrm.HOLES)
    return draft(lines, needs.not_measured(lines, (GROUND, FIRST)) + needs.left_out(h), h.doubts)


if __name__ == "__main__":
    print(write(made(), "Drawn house", Path(sys.argv[1]) / "Drawn house draft take-off.xlsx"))
