"""W1.567, #594: a fault costs the floor it is at and no other, and its root cause is in the run's log each time (design: architecture/design/faults.md). No PDF, no AI: the made-up steps of `test_run_parts.py`."""
import json
from dataclasses import replace
from pathlib import Path

import pytest

from bim import faults
from bim.bimmodel import Source
from bim.joblist import by_eye as eye
from bim.joblist.held import Reading
from bim.run import gates, listing
from bim.run.run import Done
from tests.test_run_parts import Anew, F, Fake, G, Job, house, read_again

HERE, WHERE = Path(__file__).name, Source("P-9", 1, "a section")


class Trips(Fake):
    """Steps that trip at one thing they do for some floors."""

    def __init__(self, floors, at: str, of=(F,)):
        super().__init__(floors)
        self.at, self.of = at, of

    def _trip(self, at, f):
        if at == self.at and f.name in self.of:
            with faults.at("wall", "T3"):
                [][1]

    def key(self, f):
        self._trip("key", f)
        return super().key(f)

    def read(self, f, at, tell):
        self._trip("read", f)
        return super().read(f, at, tell)

    def show_floor(self, f, at, got, to):
        self._trip("show_floor", f)
        return super().show_floor(f, at, got, to)

    def reading(self, f, at):
        self._trip("reading", f)
        return super().reading(f, at)


def logged(home):
    return [json.loads(x) for x in (home / faults.NAME).read_text().splitlines()]


def ended(tmp_path, steps):
    job = Job(tmp_path, steps)
    job.look()
    _, got = job.doubts()
    assert isinstance(got, Done)
    return got


def lines(draft, floor):
    return [(x.line.item, x.line.what, x.line.quantity, x.line.questions) for x in draft.lines if x.line.storey == floor]


@pytest.mark.parametrize("at", ["key", "read", "show_floor", "reading"])
def test_a_fault_at_any_thing_the_run_does_for_a_floor_costs_that_floor_alone(tmp_path, at, capfd):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    got, alone = ended(tmp_path / "a", Trips(house(), at)), ended(tmp_path / "b", Fake(house(), fails={F: "x"}))
    assert lines(got.draft, G) == lines(alone.draft, G) != [] and lines(got.draft, F) == []
    why, = [x.why for x in got.draft.not_measured if x.storey == F]
    assert why == f"It could not be read: {faults.FAULT}IndexError, at wall T3" and any(F in x and x.startswith("NOT MEASURED") for x in got.notes)
    its = [x for x in logged(tmp_path / "a") if x["floor"] == F]
    assert its and all((x["top"], x["kind"], x["error"]) == (faults.FLOOR, faults.OURS, "IndexError") and f"{HERE}:" in x["line"] and x["line"].endswith(" _trip") for x in its)
    assert f"{F} is not measured: {faults.FAULT}IndexError: list index out of range, at wall T3 (tests/{HERE}:" in capfd.readouterr().err
    last = [x for x in map(json.loads, (tmp_path / "a" / "status.jsonl").read_text().splitlines()) if (x["floor"], x["step"]) == (F, "reading")][-1]
    assert last["state"] == "failed" and last["fault"]["line"] == its[-1]["line"]
    assert all("[][1]" in x["printed"] for x in its) and {x["floor"] for x in logged(tmp_path / "a")} == {F}


def test_a_floor_that_cannot_be_laid_down_is_out_before_the_floors_are_put_together(tmp_path, monkeypatch):
    real = listing.works

    def works(storeys, *more):
        if any(s.name == F and s.reading for s in storeys):
            raise ZeroDivisionError("a wall of no length")
        return real(storeys, *more)
    monkeypatch.setattr(listing, "works", works)
    got = ended(tmp_path, Fake(house()))
    assert lines(got.draft, G) and not lines(got.draft, F) and {x["error"] for x in logged(tmp_path)} == {"ZeroDivisionError"}


def test_a_fault_in_the_sums_of_floors_that_are_right_alone_stops_the_run_and_leaves_no_draft(tmp_path, monkeypatch):
    real = listing.works

    def works(storeys, *more):
        if sum(s.reading is not None for s in storeys) > 1:
            raise ZeroDivisionError("only together")
        return real(storeys, *more)
    job = Job(tmp_path, Fake(house()))
    job.look()
    monkeypatch.setattr(listing, "works", works)
    with pytest.raises(ZeroDivisionError):
        job.go()
    (one,) = logged(tmp_path)
    assert (one["top"], one["floor"]) == (faults.RUN, "") and one["line"].startswith(f"tests/{HERE}:") and one["line"].endswith(" works")
    assert not (tmp_path / "draft").exists() and not (tmp_path / "list").exists()


def test_two_floors_that_trip_at_once_are_both_told(tmp_path):
    job = Job(tmp_path, Trips(house(), "read", (G, F)))
    job.go()
    assert sorted(x["floor"] for x in logged(tmp_path)) == [F, G]


def test_what_is_no_floors_stops_the_run_and_is_logged_first(tmp_path, monkeypatch):
    job = Job(tmp_path, Fake(house()))
    job.look()
    job.doubts()

    def breaks(*_, **__):
        try:
            {}["first"]
        except KeyError:
            raise ValueError("second") from None
    monkeypatch.setattr(listing, "draft", breaks)
    with pytest.raises(ValueError, match="second"):
        job.go()
    (one,) = logged(tmp_path)
    assert (one["top"], one["error"]) == (faults.RUN, "ValueError") and [x["error"] for x in one["chain"]] == ["ValueError", "KeyError"]          # also what `from None` hides
    assert one["chain"][1]["lines"][-1].startswith(f"tests/{HERE}:") and one["chain"][1]["lines"][-1].endswith(" breaks")
    told = [json.loads(x) for x in (tmp_path / "status.jsonl").read_text().splitlines()][-1]
    assert told["state"] == "failed" and told["fault"]["line"] == one["line"]


@pytest.mark.parametrize("e", [PermissionError(13, "in use", "/home/a person/a job/draft.xlsx"), faults.Refused("/home/a person/a job/answer.json: no")])
def test_the_status_file_is_passed_on_so_it_holds_no_path_and_the_log_does(tmp_path, monkeypatch, e):
    job = Job(tmp_path, Fake(house()))

    def breaks(_):
        raise e
    monkeypatch.setattr(Fake, "pages", breaks)
    with pytest.raises(type(e)):
        job.go()
    assert "person" not in (tmp_path / "status.jsonl").read_text() and "a person" in logged(tmp_path)[0]["text"]


def test_an_answer_that_cannot_be_used_still_stops_the_run_and_stopped_by_hand_is_no_fault(tmp_path, monkeypatch):
    job = Job(tmp_path, Fake(house()))
    job.look(Ground={"says": "maybe"})
    with pytest.raises(faults.Refused):
        job.go()
    assert [x["kind"] for x in logged(tmp_path)] == [faults.REFUSED]
    monkeypatch.setattr(Fake, "pages", lambda _: (_ for _ in ()).throw(KeyboardInterrupt))
    with pytest.raises(KeyboardInterrupt):
        job.go()
    assert len(logged(tmp_path)) == 1


@pytest.mark.parametrize("seen", [(eye.Height(2.4, WHERE, ("Bathroom",)), eye.Height(2.5, WHERE, ("Bathroom",))), (eye.Height(2.4, WHERE), eye.Height(2.5, WHERE))])
def test_an_answer_that_the_list_cannot_use_stops_the_run_with_its_reason_and_costs_no_floor(tmp_path, seen):
    """Two heights for one room, or for one floor: the person's to mend, and no fault of ours."""
    class Two(Fake):
        def reading(self, f, at):
            got = super().reading(f, at)
            return replace(got, seen=seen) if f.name == F else got
    job = Job(tmp_path, Two(house()))
    job.look()
    with pytest.raises(faults.BadAnswer, match="more than one height is given"):
        job.go()
    assert [(x["top"], x["kind"]) for x in logged(tmp_path)] == [(faults.RUN, faults.REFUSED)] and not (tmp_path / "draft").exists()


@pytest.mark.parametrize("e", [gates.Refused("a word it does not know"), faults.BadAnswer("more than one height is given"), faults.Refused("no"), faults.Unreadable("a scan")])
def test_who_starts_the_run_reads_why_it_stopped_in_a_line(tmp_path, monkeypatch, e):
    pytest.importorskip("pymupdf")
    from proto.w1451 import run as command

    def stops(*_):
        raise e
    (tmp_path / "in").mkdir()
    monkeypatch.setattr(command.single, "go", stops)
    monkeypatch.setattr("sys.argv", ["run.py", str(tmp_path / "in"), str(tmp_path / "run")])
    with pytest.raises(SystemExit) as got:
        command.main()
    assert got.value.code == f"Stopped: {e}" and got.value.__cause__ is e


@pytest.mark.parametrize(("saved", "told", "ours"), [
    *((f"step 04 build: {faults.FAULT}{x}", f"step 04 build: {faults.FAULT}the terminal says which", True) for x in ("KeyError: 'a bedroom'", "Bedroom", "a b")),
    *((f"step 05 label: {x}", "step 05 label: the terminal says why", False) for x in ("KeyError: 'a bedroom'", "no such room, a bedroom", "Bedroom"))])
def test_of_a_floor_that_failed_under_older_code_the_step_is_told_and_whether_it_is_ours_and_no_word_more(saved, told, ours):
    """Found by the runner on a known house: its saved run holds the words alone, and the draft then said less than before."""
    pytest.importorskip("pymupdf")
    from proto.w1451.steps import _told_before
    assert _told_before(saved) == {"told": told, "ours": ours}


def test_a_log_that_cannot_be_written_stops_nothing_and_the_draft_and_the_terminal_say_so(tmp_path, capfd):
    (tmp_path / faults.NAME).mkdir()
    got = ended(tmp_path, Trips(house(), "reading"))
    assert lines(got.draft, G) and any("The log of faults could not be written" in x for x in got.notes)
    assert "IndexError" in (err := capfd.readouterr().err) and f"{HERE}:" in err


def test_a_full_disk_lets_the_log_open_and_not_be_written_and_the_draft_says_so(tmp_path, monkeypatch, capfd):
    def full(_):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(faults.os, "fsync", full)
    got = ended(tmp_path, Trips(house(), "reading"))
    assert lines(got.draft, G) and any("The log of faults could not be written (OSError)" in x for x in got.notes) and "IndexError" in capfd.readouterr().err
    monkeypatch.undo()
    (tmp_path / "next").mkdir()
    assert not any("The log of faults" in x for x in ended(tmp_path / "next", Fake(house())).notes)            # it is of that start alone


def test_a_fault_in_a_second_reading_leaves_the_first_one_standing(tmp_path, capfd):
    class Second(Anew):
        def read(self, f, at, tell):
            return [][1] if f.again else super().read(f, at, tell)
    job = Job(tmp_path, Second(house()))
    first = job.look() or job.doubts()[1]
    read_again(tmp_path)
    got = job.doubts()[1]
    assert lines(got.draft, G) == lines(first.draft, G) != [] and any("The second reading did not end: " in x and "IndexError" in x for x in got.notes)
    its = logged(tmp_path)
    assert its and all((x["floor"], x["error"], bool(x["recovered"])) == (G, "IndexError", True) for x in its)
    assert f"{G}, the first of its two readings stands: " in capfd.readouterr().err


def test_what_may_be_copied_out_holds_no_word_of_the_job(tmp_path):
    job = Job(tmp_path, Trips(house(), "read"))
    job.go()
    (((kind, error, line), n),) = faults.short(tmp_path / faults.NAME).items()
    assert (kind, error, n) == (faults.OURS, "IndexError", 1) and F not in line


def test_a_floor_in_a_form_nobody_foresaw_is_lost_alone(tmp_path):
    """Not planted: a reading with a wall that lacks a face."""
    class Odd(Fake):
        def reading(self, f, at):
            got = super().reading(f, at)
            if f.name != F:
                return got
            walls = {i: {k: v for k, v in w.items() if k != "face_b"} for i, w in got.answers["walls"].items()}
            return Reading(f.name, {**got.answers, "walls": walls}, got.doors, 50, f.number)
    got = ended(tmp_path, Odd(house()))
    assert lines(got.draft, G) and not lines(got.draft, F) and logged(tmp_path)[0]["error"] == "KeyError" and "bim/joblist/" in logged(tmp_path)[0]["line"]


# ---- the real steps, on two drawn floors ---------------------------------------------------------------------------------------------------------------

BREAKS = """import os, runpy
if os.environ.get("BT_STEP", "").startswith("First floor\\t{n:02} "):
    def breaks(*_, **__):
        return [][1]
    runpy.run_path = runpy.run_module = breaks
"""


@pytest.mark.bim
@pytest.mark.parametrize("n", range(1, 24))
def test_a_fault_in_each_step_of_one_floor_leaves_the_other_as_it_is_and_is_in_the_log(tmp_path, n):
    pytest.importorskip("pymupdf")
    from tests.run_house import Job as Drawn

    def draft(name, n):
        (at := tmp_path / name).mkdir()
        (at / "sitecustomize.py").write_text(BREAKS.format(n=n))                 # every Python of the run reads it as it begins
        job = Drawn(at, (G, F), **{G: {"stair": True}, F: {"stair": True}})
        job.env["PYTHONPATH"] = str(at)
        job.go()
        job.sheets()
        job.go()
        job.yes()
        job.go("--no-answer")
        return job, job.draft()
    job, got = draft("a", n)
    log = [x for x in logged(job.run) if x["top"] == faults.STEP]
    if not log:
        done = json.loads(next((job.run / "floors" / "first-floor").glob("*/steps.json")).read_text())["done"]
        assert n > len(done) >= 20, done                      # there is no such step
        return
    assert {(x["floor"], x["step"][:2], x["error"]) for x in log} == {(F, f"{n:02}", "IndexError")} and "return [][1]" in log[0]["printed"] and len(log) == 1
    stairs = "stairs" in log[0]["step"]
    _, without = draft("b", 0 if stairs else 1)               # with no fault at all, or with the floor lost at its first step

    def ground(of):                                           # a stair not read upstairs is said on this floor's totals too, so there the numbers alone
        return [r[:5] if stairs else r for r in of["lines"] if r[1] == G]
    assert ground(got) == ground(without) and len(ground(got)) > 5
    if stairs:                                                # the floor is listed without its stair
        assert any(r[1] == F for r in got["lines"]) and "no stair is taken off" in str(got)
    else:
        assert not any(r[1] == F for r in got["lines"]) and any(F in str(r) and "IndexError" in str(r) for r in got["missing"]) and F in got["first"]


def test_a_fault_in_the_command_before_the_run_has_begun_is_in_the_log_once(tmp_path, monkeypatch):
    pytest.importorskip("pymupdf")
    from proto.w1451 import run as command

    def trips(*_):
        raise ZeroDivisionError
    (tmp_path / "in").mkdir()
    monkeypatch.setattr("sys.argv", ["run.py", str(tmp_path / "in"), str(tmp_path / "run")])
    for of, name in ((command, "Scripts"), (command.single, "_go")):         # before it, and in the run itself, which has a top of its own
        with monkeypatch.context() as m:
            m.setattr(of, name, trips)
            with pytest.raises(ZeroDivisionError):
                command.main()
        (one,) = logged(tmp_path / "run")
        assert (one["top"], one["error"]) == (faults.RUN, "ZeroDivisionError") and one["line"].endswith(" trips")
        (tmp_path / "run" / faults.NAME).unlink()
    assert faults.LOG not in faults.os.environ
