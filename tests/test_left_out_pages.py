"""W1.446: a page left out for a price gives no size, and the size is asked about, never guessed in silence (design: architecture/design/bim-reader-job.md,
"Which sheets print the sizes"). The real steps, on a floor drawn by code."""
import json
import subprocess
import sys

import pytest

pymupdf = pytest.importorskip("pymupdf")          # the BIM group

from tests.test_rooms_step import BUILD, a_door, doors_said, schedule  # noqa: E402


@pytest.mark.parametrize("listed", [False, True])
def test_a_door_whose_only_schedule_prints_a_price_has_no_printed_size_and_a_question(tmp_path, listed):
    a_door(tmp_path)
    schedule(tmp_path, "1500")
    clean, priced = tmp_path / "clean.pdf", tmp_path / "priced.pdf"
    with pymupdf.open(tmp_path / "schedule.pdf") as pdf:
        pdf.save(clean)
        pdf[0].insert_text((60, 300), "Total \u00a3450", fontsize=8)
        pdf.save(priced)
    got = {}
    for f in (clean, priced):
        done = subprocess.run(
            [sys.executable, str(BUILD.with_name("schedules.py")), str(tmp_path / "found.json"), "--floors", str(tmp_path / "config.json"), "--files", str(f)],
            capture_output=True,
            text=True,
            check=False,
        )
        assert done.returncode == 0, done.stderr
        found = json.loads((tmp_path / "found.json").read_text())
        (door,) = doors_said(
            tmp_path, {"K1": {"what": "sliding door"}}, {"found": str(tmp_path / "found.json"), **({"schedules": [str(f)]} if listed else {})}
        )["doors"]
        got[f] = found, door
    found, door = got[clean]
    assert (door["mark"], door["leaf_w"][0]) == ("D7", 1.5) and not found["left_out"]                 # the same schedule with no price: its size is held
    found, door = got[priced]
    out, = found["left_out"]
    assert (out["page"], out["tags"]) == (1, ["D7"]) and not found["sheets"] and not found["doors"]
    assert any(
        "priced.pdf, page 1" in x and "a price is printed there" in x and "its sizes stay a question" in x for x in found["said"]
    ) and "450" not in json.dumps(found)
    # the break as drawn, and nothing in place of the rest
    assert (door["leaf_w"], door["leaf_h"], door["hole_w"][1], door["hole_h"]) == (None, None, "scaled", [None, "missing"])
    assert "no size is printed for it" in door["doubts"]
