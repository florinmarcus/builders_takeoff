"""W1.567: what stops a piece of work, told apart by type, with where it was (design: architecture/design/faults.md). Every fault is made here."""
import ast
import json
import os
import signal
import subprocess
import sys
from pathlib import Path

import pytest

from bim import faults
from bim.draft.takeoff import NoSource
from bim.reader.floor.ask import Busy, NotRead
from bim.reader.job.roof_sides import Bad
from bim.reader.not_supported import NotSupported
from bim.run import apart, gates

ROOT = Path(__file__).resolve().parents[1]


def tripped(what):
    try:
        what()
    except BaseException as e:  # noqa: BLE001  the test looks at whatever came
        return faults.told(e)


def raises(e, by=None):
    def f():
        with faults.at("room", "RG2"), faults.at("wall", "T12"):
            raise e from by
    return f


def test_each_stop_of_ours_is_of_its_kind_and_still_what_it_was():
    assert all(issubclass(x, faults.Refused) for x in (gates.Refused, NoSource, NotRead, Busy, Bad)) and issubclass(NotSupported, faults.Unreadable)
    assert all(issubclass(x, ValueError) for x in (gates.Refused, NoSource, Bad)) and not issubclass(faults.TooHeavy, faults.Stopped)


@pytest.mark.parametrize(("e", "by", "kind"), [
    (gates.Refused("no"), None, faults.REFUSED), (SystemExit("the answer is refused twice"), None, faults.REFUSED), (SystemExit("busy"), Busy("busy"), faults.REFUSED),
    (SystemExit("Stopped"), NotSupported("no readable words", "a.pdf", 1, "none"), faults.UNREADABLE), (IndexError("7"), None, faults.OURS), (MemoryError(), None, faults.HEAVY),
    (ValueError("Traceback"), None, faults.OURS), (SystemExit("Traceback: a fault in the program"), None, faults.REFUSED)])
def test_the_kind_is_by_type_never_by_words_and_the_things_in_hand_come_with_it(e, by, kind):
    got = tripped(raises(e, by))
    assert got.kind == kind and got.things == (("wall", "T12"), ("room", "RG2")) and got.line.startswith("tests/test_faults.py:") and got.line.endswith(" f")
    assert got.is_ours is (kind in (faults.OURS, faults.HEAVY)) and got.record()["things"] == ["wall T12", "room RG2"]


def test_a_cause_says_where_it_was_too():
    def f():
        try:
            with faults.at("wall", "T1"):
                raise KeyError("x")
        except KeyError as x:
            with faults.at("room", "RG1"):
                raise gates.Refused("no") from x
    assert tripped(f).things == (("wall", "T1"), ("room", "RG1"))


def test_what_is_passed_on_names_the_thing_and_not_the_words_of_our_fault():
    got = tripped(raises(OSError("/home/a person/x.pdf")))
    assert got.shared().endswith("OSError, at wall T12, at room RG2") and "person" not in got.shared() + json.dumps(got.record()) and "person" in got.whole()


# ---- a step, in a process of its own -----------------------------------------------------------------------------------------------------------------

def logged(tmp_path):
    return [json.loads(x) for x in (tmp_path / faults.NAME).read_text().splitlines()]


@pytest.fixture(autouse=True)
def _log(tmp_path, monkeypatch):
    monkeypatch.setenv(faults.LOG, str(tmp_path / faults.NAME))                  # as `go` does


def step(tmp_path, text, *args):
    (tmp_path / "beside.py").write_text("HERE = 1\n")
    (tmp_path / "a_step.py").write_text(text)
    return apart.run([str(tmp_path / "a_step.py"), *args], tmp_path / "stopped.json", {**os.environ, "PYTHONPATH": str(ROOT)}, sys.executable, "Attic", "04 a step")


def test_a_step_runs_as_if_started_by_itself(tmp_path):
    got = step(tmp_path, "import sys\nfrom beside import HERE\nif __name__ == '__main__':\n    print(sys.argv[1:], HERE)\n    sys.exit(0)\n", "a", "--b")
    assert (got.printed, got.wrong, got.stopped) == ("['a', '--b'] 1\n", "", None) and sorted(p.name for p in tmp_path.iterdir() if p.is_file()) == ["a_step.py", "beside.py"]


@pytest.mark.parametrize(("text", "kind", "says"), [
    ("from bim import faults\nwith faults.at('wall', 'T3'):\n    [][1]\n", faults.OURS, "IndexError, at wall T3"),
    ("raise SystemExit('refused twice: ids missing: L3')", faults.REFUSED, "refused twice: ids missing: L3"),
    ("import argparse\nargparse.ArgumentParser().parse_args(['--odd'])", faults.REFUSED, "a_step.py: error: unrecognized arguments: --odd"),
    ("raise MemoryError", faults.HEAVY, faults.TOO_MUCH),
    ("def def", faults.OURS, "SyntaxError")])
def test_what_stopped_a_step_comes_as_data_and_the_words_as_before(tmp_path, text, kind, says):
    got = step(tmp_path, text)
    assert got.stopped.kind == kind and says in got.stopped.shared(), got
    assert ("Traceback" in got.wrong or "SyntaxError" in got.wrong) is (kind in (faults.OURS, faults.HEAVY))
    (one,) = logged(tmp_path)
    assert (one["top"], one["floor"], one["step"], one["kind"]) == (faults.STEP, "Attic", "04 a step", kind) and one["chain"][0]["error"] in one["printed"] and one["seconds"] > 0


def test_what_a_step_could_not_write_into_the_log_is_known_to_the_run(tmp_path, monkeypatch):
    """A disk that is full while a step logs, and has room again when the draft is made."""
    monkeypatch.setattr(faults, "missed", [])
    full = "import os\ndef full(_):\n    raise OSError(28, 'No space left on device')\nos.fsync = full\n"
    assert step(tmp_path, f"{full}[][1]").stopped.error == "IndexError" and faults.missed == ["OSError"]
    assert step(tmp_path, "[][1]").stopped.error == "IndexError" and faults.missed == ["OSError"]


@pytest.mark.skipif(os.name == "nt", reason="signals")
@pytest.mark.parametrize(("by", "says"), [("SIGKILL", "the machine ended it, often for lack of memory"), ("SIGSEGV", "it broke off inside a library")])
def test_a_step_ended_from_outside_says_so_with_the_last_thing_it_had_in_hand(tmp_path, by, says):
    got = step(tmp_path, "import os, signal\nfrom bim import faults\nwith faults.at('wall', 'T1'):\n    pass\nwith faults.at('room', 'R1'), faults.at('wall', 'T2'):\n"
                         f"    os.kill(os.getpid(), signal.{by})")
    assert got.stopped.kind == faults.OURS and says in got.stopped.shared() and str(-getattr(signal, by)) in got.stopped.whole()
    (one,) = logged(tmp_path)
    assert (one["floor"], one["things"]) == ("Attic", [["wall", "T2"], ["room", "R1"]]) and got.stopped.things == (("wall", "T2"), ("room", "R1"))
    assert ('a_step.py", line 6' in one["printed"]) is (by == "SIGSEGV")                                        # where a library broke it, Python still tells


def test_the_thing_in_hand_costs_next_to_nothing(tmp_path):
    """It stands in loops over all walls: 100,000 of them, shown or not, well under the time of one step."""
    code = ("import sys, time; from pathlib import Path; from bim import faults\nif len(sys.argv) > 1: faults.show_in(Path(sys.argv[1]))\n"
            "t = time.process_time()\nfor n in range(100_000):\n    with faults.at('wall', 'T1'): pass\nprint(time.process_time() - t)")
    for more in ([], [str(tmp_path / "hand")]):
        assert float(subprocess.run([sys.executable, "-c", code, *more], cwd=ROOT, capture_output=True, encoding="utf-8", check=True).stdout) < 2


def test_a_fault_is_caught_whole_in_few_places():
    """The three tops: of a step, `bim/step.py`; of a floor and of the run, `bim/run/run.py`. `bim/faults.py`: the log itself, which never stops a run.
    `bim/run/view.py`: the viewer's file never costs the draft, and is logged first. `ai/tasks.py` is the scorers', none of the run's."""
    def whole(h):
        return h.type is None or any(isinstance(n, ast.Name) and n.id in ("Exception", "BaseException") for n in ast.walk(h.type))
    found = {p.relative_to(ROOT).as_posix() for of in ("ai", "bim", "proto/w1232", "proto/w1272", "proto/w1451") for p in (ROOT / of).rglob("*.py")
             if any(isinstance(h, ast.ExceptHandler) and whole(h) for h in ast.walk(ast.parse(p.read_text(encoding="utf-8"))))}
    assert found == {"ai/tasks.py", "bim/faults.py", "bim/run/run.py", "bim/run/view.py", "bim/step.py"}
