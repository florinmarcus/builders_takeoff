"""W1.558: a wall our code cannot finish costs that wall and not its floor. Each fault here is planted: the step trips wherever a test says, while this wall is in."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("pymupdf")

from bim import faults
from bim.reader.floor import left_out
from tests import test_rooms_step as room

INNER = {"H8": room.level(2, 2.1, 0, 5), "H9": room.level(3, 3.1, 0, 2)}          # one that parts the room, and one that ends free in it
STEPS = ["read_walls", "closing", "read", "found", "doubts", "read_rooms", "tiles"]


@pytest.fixture
def step(monkeypatch):
    """Step 04 in this process. `trips`: by the walls that must all be in for it to trip, where it does and with what."""
    spec = importlib.util.spec_from_file_location("build_here", room.BUILD)
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    monkeypatch.setattr(build, "tiles", lambda *_, **__: None)
    it = SimpleNamespace(build=build, trips={}, tries=[], on=True)
    real = left_out.without

    def without(out, found, trace):
        it.tries.append(out)
        return real(out, found, trace)
    monkeypatch.setattr(left_out, "without", without)
    for name in STEPS:
        of = {"closing": build.spaces, "found": build.spaces, "read": build.names}.get(name, build)
        do = getattr(of, name)

        def planted(*a, _name=name, _do=do, **k):
            for walls, (at, error) in it.trips.items():
                if at == _name and not it.tries[-1] & set(walls):
                    raise error
            return _do(*a, **k)
        monkeypatch.setattr(of, name, planted)

    def run(cmd, **_):
        with contextlib.redirect_stdout(io.StringIO()):
            left_out.build(build.main, Path(cmd[2]), Path(cmd[3]))
        return SimpleNamespace(returncode=0, stderr="")
    monkeypatch.setattr(room, "subprocess", SimpleNamespace(run=run))
    return it


def read(tmp_path, name, strips, **more):
    (at := tmp_path / name).mkdir()
    return room.read(at, strips, inside=[i for i in strips if i in INNER], **more), at / "run"


def numbers(got):
    return {k: v for k, v in got.items() if k != "not_held"}, [x for x in got["not_held"] if x["rule"] != "left out"]


@pytest.mark.parametrize("at", STEPS)
def test_wherever_it_trips_the_floor_is_as_if_that_wall_had_never_been_read(tmp_path, step, at):
    never, _ = read(tmp_path, "never", room.SIDES | room.WHOLE | {"H8": INNER["H8"]})
    step.trips = {("H9",): (at, ZeroDivisionError("float division by zero"))}
    got, run = read(tmp_path, "trips", room.SIDES | room.WHOLE | INNER)
    assert numbers(got) == numbers(never) and len(got["rooms"]) == 2
    told, = (x for x in got["not_held"] if x["rule"] == "left out")
    assert (told["id"], told["what"], told["external"], told["message"]) == ("H9", "wall", False, left_out.WORDS.format(2.0))
    assert told["at"] == pytest.approx([5 + 1, -(10 - 3.05)], abs=0.3)
    had = left_out.fact(run)
    assert had["left_out"] == ["H9"] and had["fault"]["error"] == "ZeroDivisionError" and had["fault"]["kind"] == faults.OURS


def test_with_no_fault_nothing_is_tried_twice_and_nothing_is_written(tmp_path, step):
    _, run = read(tmp_path, "a", room.SIDES | room.WHOLE | INNER)
    assert set(step.tries) == {frozenset()} and not (run / left_out.RECORD).exists() and left_out.fact(run) == {}


def test_two_causes_are_both_left_out_and_nothing_else(tmp_path, step):
    step.trips = {("H8",): ("found", ValueError("a")), ("H9",): ("read_rooms", KeyError("b"))}
    got, run = read(tmp_path, "a", room.SIDES | room.WHOLE | INNER)
    assert sorted(left_out.fact(run)["left_out"]) == ["H8", "H9"] and len(got["rooms"]) == 1


def test_of_two_that_trip_only_together_the_shorter_goes(tmp_path, step):
    step.trips = {("H8", "H9"): ("found", ValueError("where they meet"))}
    _, run = read(tmp_path, "a", room.SIDES | room.WHOLE | INNER)
    assert left_out.fact(run)["left_out"] == ["H9"]


def test_the_thing_in_hand_is_tried_first(tmp_path, step):
    error = ValueError("x")
    error.things = (("wall", "H9"), ("floor", "G"))
    step.trips = {("H9",): ("found", error)}
    _, run = read(tmp_path, "a", room.SIDES | room.WHOLE | INNER)
    assert left_out.fact(run)["tries"] == 1


def test_a_second_build_leaves_the_same_out_and_looks_for_nothing(tmp_path, step):
    """The AI's words on gaps and spaces come between two builds, and stand on what the first one held."""
    step.trips = {("H9",): ("found", ValueError("x"))}
    first, run = read(tmp_path, "a", room.SIDES | room.WHOLE | INNER)
    step.tries.clear()
    (run / "words.json").write_text(json.dumps({"G": {}, "RG": {}}))
    left_out.build(step.build.main, run.parent / "config.json", run)
    assert step.tries == [frozenset({"H9"})]
    assert json.loads((run / "answers.json").read_text())["not_held"] == first["not_held"] and left_out.fact(run)["left_out"] == ["H9"]


def test_a_fault_that_was_mended_or_a_floor_read_anew_leaves_nothing_out(tmp_path, step, monkeypatch):
    step.trips = {("H9",): ("found", ValueError("x"))}
    _, run = read(tmp_path, "a", room.SIDES | room.WHOLE | INNER)
    step.trips, config, trace = {}, run.parent / "config.json", run / "trace.json"
    words = json.loads(trace.read_text())
    trace.write_text(json.dumps({**words, "doubts": ["another reading"]}))
    left_out.build(step.build.main, config, run)
    assert not (run / left_out.RECORD).exists() and "left out" not in (run / "answers.json").read_text()


@pytest.mark.parametrize(("error", "starts"), [(ZeroDivisionError("x"), True), (KeyError("x"), True), (faults.Refused("no"), False), (faults.Unreadable("no"), False),
                                               (faults.TooHeavy("no"), False), (MemoryError(), False), (SystemExit("label again"), False)])
def test_only_a_fault_of_ours_starts_a_search(tmp_path, step, error, starts):
    step.trips = {("H9",): ("found", error)}
    if starts:
        read(tmp_path, "a", room.SIDES | room.WHOLE | INNER)
        return
    with pytest.raises(type(error)):
        read(tmp_path, "a", room.SIDES | room.WHOLE | INNER)
    assert len(step.tries) == 1


def test_the_search_ends_after_twelve_tries_and_the_first_fault_is_told(tmp_path, step, monkeypatch):
    step.trips = {("H8",): ("found", ZeroDivisionError("the first")), ("H9",): ("found", ValueError("b"))}
    _, run = read(tmp_path, "whole", room.SIDES | room.WHOLE | INNER)
    needed = left_out.fact(run)["tries"]
    assert needed <= left_out.MOST == 12
    step.tries.clear()
    monkeypatch.setattr(left_out, "MOST", needed - 1)
    with pytest.raises(ZeroDivisionError, match="the first"):
        read(tmp_path, "short", room.SIDES | room.WHOLE | INNER)
    assert len(step.tries) == needed and not (tmp_path / "short" / "run" / left_out.RECORD).exists()         # the first time, and the tries


@pytest.mark.parametrize("why", ["nothing helps", "the ring stays open", "no room", "too heavy on the way"])
def test_where_too_much_would_go_the_first_fault_is_told_and_no_record_is_left(tmp_path, step, why):
    strips = room.SIDES | room.WHOLE | INNER
    first = ZeroDivisionError("the first")
    step.trips = {"nothing helps": {(): ("found", first)}, "the ring stays open": {("H2",): ("found", first)}, "no room": {("H1",): ("found", first), ("H2",): ("found", first)},
                  "too heavy on the way": {("H9",): ("found", first), ("H1",): ("tiles", MemoryError())}}[why]
    with pytest.raises(ZeroDivisionError, match="the first"):
        read(tmp_path, "a", strips)
    assert not (tmp_path / "a" / "run" / left_out.RECORD).exists()


def test_the_first_fault_is_in_the_log_before_the_search(tmp_path, step, monkeypatch):
    monkeypatch.setenv(faults.LOG, str(tmp_path / "faults.jsonl"))
    monkeypatch.setenv("BT_STEP", "Ground floor\t04 build")
    step.trips = {("H9",): ("found", ValueError("x"))}
    read(tmp_path, "a", room.SIDES | room.WHOLE | INNER)
    x, = map(json.loads, (tmp_path / "faults.jsonl").read_text().splitlines())
    assert (x["floor"], x["step"], x["error"]) == ("Ground floor", "04 build", "ValueError")
