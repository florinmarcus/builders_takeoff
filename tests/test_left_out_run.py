"""W1.558: a drawn house through the whole run, each step a process of its own. One wall the AI traced trips our code: the floor is measured without it, and the draft,
the status file and the log all say so."""
import json
import os

import pytest

pytest.importorskip("pymupdf")

from bim import faults
from tests import run_house as rh

TRIPS = """
import sys
if any(x.endswith("build.py") for x in sys.orig_argv):
    import bim.reader.floor.walls as w
    real = w.traced
    def traced(t, *a):
        if t["id"] == "T6":
            raise ZeroDivisionError("float division by zero")
        return real(t, *a)
    w.traced = traced
"""


def house(home, trips):
    home.mkdir()
    job = rh.Job(home)
    said = json.loads((job.ai / "said.json").read_text())
    if trips:
        nib = [[round((rh.AT[i % 2] + (1, -1)[i % 2] * v * 20) * 10, 1) for i, v in enumerate((*a, *b))] for a, b in (((1, 2), (2.2, 2)), ((1, 2.1), (2.2, 2.1)))]
        said["trace"]["Ground floor"]["walls"].append({"id": "T6", "side": "inside", "face_a": nib[0], "face_b": nib[1], "where": ""})
        (job.ai / "said.json").write_text(json.dumps(said))
        (home / "site").mkdir()
        (home / "site" / "sitecustomize.py").write_text(TRIPS)
        job.env["PYTHONPATH"] = os.pathsep.join((str(home / "site"), str(rh.ROOT)))
    job.sheets()
    job.go()
    job.yes()
    job.doubts()
    return job


def test_the_floor_is_measured_without_the_wall_and_everything_says_so(tmp_path):
    never, trips = house(tmp_path / "never", False), house(tmp_path / "trips", True)
    was, now = never.draft(), trips.draft()
    assert [(x[1], x[2], x[3]) for x in was["lines"]] == [(x[1], x[2], x[3]) for x in now["lines"]] != []          # the same lines and numbers
    doubted = [x[2] for x in now["lines"] if x[8] and "a wall was found and could not be held" in x[8]]
    assert "Floor, area to finish: Kitchen" in doubted and any("Inside walls, length" in x for x in doubted) and "Floor, area to finish: Study" not in doubted
    name = "An inside wall our code could not finish: 1.20 m as read, by the Kitchen"
    assert name in str(now["missing"]) and name not in str(was["missing"])
    told = [x for x in map(json.loads, (trips.run / "status.jsonl").read_text().splitlines()) if x.get("left_out")]
    assert {x["step"].split()[1] for x in told} == {"build"} and all(x["left_out"] == ["T6"] and x["tries"] <= 12 and x["fault"]["error"] == "ZeroDivisionError" for x in told)
    log = [json.loads(x) for x in (trips.run / faults.NAME).read_text().splitlines()]
    assert log and all(x["recovered"] and x["error"] == "ZeroDivisionError" for x in log) and len(log) < len(told)                # the next build of a round searches no more
    assert not any("left_out" in x for x in (never.run / "status.jsonl").read_text().splitlines())
