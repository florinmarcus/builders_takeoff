"""W1.575: an error planted in a function of any layer is in the run's log with its very line (design: architecture/design/faults.md, "How it stays true").

A lot says which functions; its number is printed. In the ordinary run it is the commit's, with `-m bim` a new one each time. The same ones again: `BT_LOT=NUMBER`.
Every one: `BT_LOT=all`, and then it takes long. What runs while the program is being loaded is in no lot (`broken._is_loading`)."""
import ast
import functools
import gc
import json
import os
import random
import re
import shutil
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import pytest

from bim import faults
from bim.run.run import Stop
from tests import broken
from tests.test_run_parts import F, Fake, G, Job, house

ROOT = Path(__file__).resolve().parents[1]
TOPS = {("bim/run/run.py", "go"), ("bim/faults.py", "log_to"), ("proto/w1451/run.py", "main")}               # the tops themselves: till they have begun the terminal alone has it


def of_the_commit():
    """The same lot for the same commit, so that a check on GitHub gives the same answer twice."""
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, encoding="utf-8", check=False).stdout.strip()[:12] or "no commit"


def drawn_by_lot(called, each, lot):
    """Of each folder so many; and the lot's number: `lot`, unless the one who starts it gives another."""
    lot = os.environ.get("BT_LOT") or lot
    by = defaultdict(list)
    for x in sorted(called):
        by[x.rpartition("/")[0]].append(x)
    pick = random.Random(lot)                                 # noqa: S311
    return lot, sorted(x for its in by.values() for x in (its if lot == "all" else pick.sample(its, min(each, len(its)))))


def told(home):
    """The line of each planted error that the log holds: the last of ours that it went through; of a step that broke before its top had begun, as Python printed it."""
    log = home / faults.NAME
    entries = [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines()] if log.exists() else []
    chains = {[x for x in c["lines"] if not x.startswith(("/", "tests/broken.py"))][-1] for e in entries for c in e.get("chain", ()) if c["error"] == "Planted"}
    printed = re.findall(rf'File "{re.escape(str(ROOT))}/(\S+)", line (\d+), in (\S+)', "\n".join(e.get("printed", "") for e in entries if "chain" not in e))
    return chains | {f"{file}:{line} {name}" for file, line, name in printed}


def in_this_process(home, at=""):
    """A job with no PDF, from its first start to the draft: the list, the questions, the draft, the BIM model and the run itself."""
    home.mkdir()
    for x in gc.get_objects():                                # what is kept from the run before would not be called again
        if isinstance(x, functools._lru_cache_wrapper) and (x.__module__ or "").startswith(("bim.", "proto.", "ai.")):
            x.cache_clear()
    with broken.broken(ROOT, at) as got:
        try:
            job = Job(home, Fake(house()))
            if isinstance(job.go(), Stop):                    # else every floor is lost, and there is a draft of none
                job.look()
                job.doubts()
        except broken.Planted:
            pass
    return got


def test_an_error_in_any_function_of_the_run_the_list_and_the_bim_model_is_in_the_log_with_its_line(tmp_path, capfd):
    called, _ = in_this_process(tmp_path / "right")
    assert {x.rpartition("/")[0] for x in called} >= {"bim/bimmodel", "bim/draft", "bim/joblist", "bim/joblist/answers", "bim/joblist/held", "bim/run"}
    lot, its = drawn_by_lot([x for x in called if (x.partition(":")[0], x.split()[1]) not in TOPS], 3, of_the_commit())
    print(f"the lot: {lot}")
    for n, at in enumerate(its):
        _, hit = in_this_process(tmp_path / str(n), at)
        assert hit and hit <= told(tmp_path / str(n)), f"not in the log: {at} (the lot: {lot})"


@pytest.mark.parametrize("of", ["bim/run/clock.py __init__", "bim/run/clock.py begin", "bim/run/clock.py end", "bim/run/status.py __init__", "bim/run/status.py tell"])
def test_what_breaks_in_the_runs_own_clock_or_status_is_in_the_log_too(tmp_path, capfd, of):
    """Found by the lot: the log was opened after both of them had begun."""
    file, name = of.split()
    at, = (x for x in in_this_process(tmp_path / "right")[0] if x.startswith(f"{file}:") and x.endswith(f" {name}"))
    _, hit = in_this_process(tmp_path / "broken", at)
    assert hit and hit <= told(tmp_path / "broken")


def test_two_floors_that_break_at_once_in_the_same_function_are_both_in_the_log(tmp_path):
    at = next(x for x in in_this_process(tmp_path / "right")[0] if x.startswith("bim/run/run.py:") and x.endswith(" _read"))
    in_this_process(tmp_path / "broken", at)
    assert {x["floor"] for x in map(json.loads, (tmp_path / "broken" / faults.NAME).read_text().splitlines())} >= {G, F}


# ---- the real steps, on two drawn floors ---------------------------------------------------------------------------------------------------------------

def drawn(home, at="", seen=""):
    """A run with each step in its own process; each of them has the same function broken."""
    from tests.run_house import Job as Drawn

    home.mkdir()
    shutil.copy(Path(broken.__file__), home / "sitecustomize.py")             # every Python of the run reads it as it begins
    job = Drawn(home, (G, F), **{G: {"stair": True}, F: {"stair": True}})
    job.env |= {"PYTHONPATH": str(home), broken.ENV: json.dumps({"root": str(ROOT), "at": at, "seen": seen, "hit": str(home / "hit")})}

    def go(*more):
        subprocess.run([sys.executable, str(ROOT / "proto" / "w1451" / "run.py"), str(home / "in"), str(job.run), *more], capture_output=True, check=False, env=job.env)
    go()
    job.sheets()
    go()
    for folder in (job.run / "gate2").glob("**/question.json"):
        job.answer(folder.parent, says="yes")
    go("--no-answer")
    return job.run


@pytest.mark.bim
@pytest.mark.parametrize("of", ["bim/step.py main", "bim/faults.py show_in"])
def test_what_breaks_a_step_before_its_top_has_begun_is_in_the_log_too(tmp_path, of):
    pytest.importorskip("pymupdf")
    file, name = of.split()
    n, = (n.lineno for n in ast.walk(ast.parse((ROOT / file).read_text(encoding="utf-8"))) if isinstance(n, ast.FunctionDef) and n.name == name)
    home = drawn(tmp_path / "broken", f"{file}:{n} {name}")
    hit = set((home.parent / "hit").read_text(encoding="utf-8").splitlines())
    assert hit and hit <= told(home)


@pytest.mark.bim
def test_an_error_in_any_function_of_the_reader_is_in_the_log_with_its_line(tmp_path):
    pytest.importorskip("pymupdf")
    drawn(tmp_path / "right", seen=str(tmp_path / "seen"))
    called = set((tmp_path / "seen").read_text(encoding="utf-8").splitlines())
    here, _ = in_this_process(tmp_path / "parts")             # those have a test of their own, and it is quicker
    lot, its = drawn_by_lot([x for x in called - here if (x.partition(":")[0], x.split()[1]) not in TOPS], 1, str(random.randrange(10**6)))  # noqa: S311  a lot, no secret
    print(f"the lot: {lot}")
    assert {x.rpartition("/")[0] for x in its} >= {"ai", "bim/reader", "bim/reader/floor", "bim/reader/job", "proto/w1232", "proto/w1272", "proto/w1451"}
    for n, at in enumerate(its):
        home = drawn(tmp_path / str(n), at)
        hit = set((home.parent / "hit").read_text(encoding="utf-8").splitlines())
        assert hit and hit <= told(home), f"not in the log: {at} (the lot: {lot})"
