"""The BIM reader on a real plan sheet (W1.151): B-004 P003 (storey 03) against the firm's BIM model.

Firm files never in git: set BT_BIM_REAL to a folder holding B-004.ifc, P003.pdf and P003-registration.json (S3
takeoff/bt-cloud/ifc-target/). Run on demand: `uv run --group bim pytest -m bim_real`. Only counts and a hash of
the partition ids are pinned here (rule 1).
"""
import os
from pathlib import Path

import pytest

pytestmark = pytest.mark.bim_real


@pytest.fixture(scope="module")
def real():
    folder = os.environ.get("BT_BIM_REAL")
    if not folder:
        pytest.skip("BT_BIM_REAL not set (firm files, outside git)")
    pytest.importorskip("ifcopenshell")
    from bim.realcheck import check
    f = Path(folder)
    return check(f / "B-004.ifc", f / "P003.pdf", f / "P003-registration.json", "03")


def test_the_key_is_the_one_we_measured(real):
    """Storey 03: 335 walls cut at 1.2 m, 47 doors, 19 windows, 78 stud partitions (type I.PT...)."""
    assert real["walls"]["objects"] == 335
    assert (real["openings"]["IfcDoor"]["model"], real["openings"]["IfcWindow"]["model"]) == (47, 19)
    assert (real["partitions"]["model"], real["partitions"]["ids_sha256"]) == (78, "9129b7e8eea760ad")


def test_first_real_number_holds(real):
    """The first real-sheet number (16 Dec, committed reader 89cd04b): no step may lose ground on it."""
    assert real["walls"]["within 10%"] >= 132
    assert real["walls"]["length covered m"] >= 324.8


@pytest.mark.xfail(strict=True, reason="stopped (16 Dec, S3 ifc-target/REAL-P003-PARTITIONS.md): joining strip paths reads "
                   "33/78 (ends 50-300 mm off on 34: the registration is good to about 0.12 m) and breaks clean-sheet "
                   "doors and windows; not committed")
def test_stud_partitions_are_read(real):
    """W1.151 (manager, 16 Dec): the 78 stud partitions of storey 03, drawn as touching layer strips (board, board,
    core, board, board). Pass marks, written before the code: 60 or more found (both ends within 50 mm after the
    centre-line rule, thickness within 10 mm); no new false reads over 1 m (2 before)."""
    assert real["partitions"]["found"] >= 60, real["partitions"]
    assert real["false_reads_over_1m"] <= 2, real["false_read_lengths_m"]
