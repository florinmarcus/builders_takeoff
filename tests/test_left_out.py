"""W1.558: a wall our code cannot finish costs that wall and not its floor. Each fault here is planted: the step trips wherever a test says, while this wall is in."""
import contextlib
import importlib.util
import io
import json
import math
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("pymupdf")

from bim import faults
from bim.reader.floor import left_out
from bim.reader.floor.words import by_place, place_of
from proto.w1232 import glass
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
    return room.read(at, strips, inside=[i for i in strips if i in MORE], **more), at / "run"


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
    assert left_out.fact(run)["tries"] == 2                       # once more as it was, then without that one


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


MORE = {"H5": room.level(1, 1.1, 0, 2), "H7": room.level(3.2, 3.3, 0, 5), "H8": INNER["H8"], "H9": room.level(2.6, 2.7, 0, 2)}         # two that end free and two that part the floor


def worded(run):
    """The AI's words, each gap and each space its own, on what the last build held: by place, so that a test can tell whose each is."""
    now = json.loads((run / "gaps.json").read_text())
    said = {"G": {x["id"]: {"what": "open between rooms", "why": f"gap {n}", **place_of(x)} for n, x in enumerate(now["gaps"])},
            "RG": {x["id"]: {"is": ("room", "stair", "void")[n], **place_of(x)} for n, x in enumerate(now["regions"])}}
    (run / "words.json").write_text(json.dumps(said))
    return now, said


def places(of, key):
    return {tuple(round(v, 3) for v in x[key]): x["id"] for x in of}


@pytest.mark.parametrize("wall", ["H9", "H8", "H5"])
@pytest.mark.parametrize("at", ["closing", "found", "doubts", "read_rooms"])
def test_a_fault_after_the_ai_gave_its_words_costs_only_its_wall_and_each_word_keeps_its_place(tmp_path, step, wall, at):
    """The ids of gaps and spaces move when a wall goes. Right before, "has moved since it was labelled" ended each such try."""
    _, run = read(tmp_path, "a", room.SIDES | room.WHOLE | MORE)
    was, said = worded(run)
    assert len(was["gaps"]) == 2 and len(was["regions"]) == 3
    step.trips = {(wall,): (at, ZeroDivisionError("x"))}
    left_out.build(step.build.main, run.parent / "config.json", run)
    assert left_out.fact(run)["left_out"] == [wall]
    now, words = (json.loads((run / f"{n}.json").read_text()) for n in ("gaps", "words"))
    for of, key, name in (("gaps", "start", "G"), ("regions", "at", "RG")):
        before, after = places(was[of], key), places(now[of], key)
        stayed = before.keys() & after.keys()
        assert stayed and {p: words[name][after[p]] for p in stayed} == {p: said[name][before[p]] for p in stayed}
        assert len(words[name]) == len(stayed)
    step.tries.clear()
    left_out.build(step.build.main, run.parent / "config.json", run)           # and the next build reads them as they stand
    assert step.tries == [frozenset({wall})] and json.loads((run / "words.json").read_text()) == words


def test_a_fault_that_does_not_come_back_costs_no_wall(tmp_path, step):
    """As where a file could not be written once. First with every wall in; then on a floor that does without one already."""
    once = iter([None])

    def tiles(*_, **__):
        for _ in once:
            raise PermissionError("busy")
    step.build.tiles = tiles
    got, run = read(tmp_path, "a", room.SIDES | room.WHOLE | INNER)
    assert step.tries == [frozenset()] * 2 and left_out.fact(run) == {} and not [x for x in got["not_held"] if x["rule"] == "left out"]
    step.trips = {("H9",): ("found", ValueError("x"))}
    left_out.build(step.build.main, run.parent / "config.json", run)
    had, once = left_out.fact(run), iter([None])
    step.tries.clear()
    left_out.build(step.build.main, run.parent / "config.json", run)
    assert step.tries == [frozenset({"H9"})] * 2 and left_out.fact(run) == had and had["left_out"] == ["H9"]


def test_the_gap_words_that_wait_go_into_the_glass_folder_too(tmp_path, step):
    _, run = read(tmp_path, "a", room.SIDES | room.WHOLE | MORE)
    _, said = worded(run)
    config = run.parent / "config.json"
    step.trips = {("H5",): ("found", ValueError("x"))}
    left_out.build(step.build.main, config, run)
    (run / "pictures").mkdir(exist_ok=True)
    glass.main(config, run, "none")
    step.trips, trace = {}, run / "glass" / "trace.json"
    trace.write_text(json.dumps({**json.loads(trace.read_text()), "doubts": ["as of other code"]}))
    left_out.build(step.build.main, config, run / "glass")
    assert json.loads((run / "glass" / "words.json").read_text())["G"] == said["G"]


@pytest.mark.parametrize("at", ["closing", "found", "read_rooms"])
def test_the_glass_step_hands_on_what_was_left_out(tmp_path, step, at):
    """It copies the floor's files for a build of their own: with the words of a floor that did without a wall."""
    step.trips = {("H5",): (at, ZeroDivisionError("x"))}
    _, run = read(tmp_path, "a", room.SIDES | room.WHOLE | MORE)
    now, _ = worded(run)
    (run / "pictures").mkdir(exist_ok=True)
    config = run.parent / "config.json"
    glass.main(config, run, "none")
    step.tries.clear()
    left_out.build(step.build.main, config, run / "glass")
    assert step.tries == [frozenset({"H5"})] and left_out.fact(run / "glass") == left_out.fact(run)
    assert json.loads((run / "glass" / "gaps.json").read_text())["gaps"] == now["gaps"]


def test_a_later_search_that_finds_nothing_keeps_the_record_that_the_words_stand_on(tmp_path, step):
    """Without it, the floor stayed refused also once the fault was mended: "has moved since it was labelled"."""
    step.trips = {("H5",): ("found", ValueError("x"))}
    _, run = read(tmp_path, "a", room.SIDES | room.WHOLE | MORE)
    worded(run)
    config, had = run.parent / "config.json", left_out.fact(run)
    step.trips[()] = ("read_rooms", KeyError("whatever is left out"))
    with pytest.raises(KeyError):
        left_out.build(step.build.main, config, run)
    assert left_out.fact(run) == had
    step.trips, trace = {}, run / "trace.json"                # both mended: a new mark, as of other code
    trace.write_text(json.dumps({**json.loads(trace.read_text()), "doubts": ["another reading"]}))
    left_out.build(step.build.main, config, run)
    assert left_out.fact(run) == {} and len(json.loads((run / "gaps.json").read_text())["gaps"]) == 2


def test_where_the_fault_is_mended_the_words_go_back_to_the_places_they_were_given_for(tmp_path, step):
    step.trips = {("H9",): ("found", ValueError("x"))}
    _, run = read(tmp_path, "a", room.SIDES | room.WHOLE | MORE)
    was, said = worded(run)
    step.trips, trace = {}, run / "trace.json"
    trace.write_text(json.dumps({**json.loads(trace.read_text()), "doubts": ["another reading"]}))
    left_out.build(step.build.main, run.parent / "config.json", run)
    now, words = (json.loads((run / f"{n}.json").read_text()) for n in ("gaps", "words"))
    gaps = places(now["gaps"], "start")
    assert len(gaps) == len(was["gaps"]) + 1
    assert {words["G"][gaps[p]]["why"] for p in places(was["gaps"], "start")} == {x["why"] for x in said["G"].values()}


def test_two_different_words_at_one_place_give_none_and_are_kept():
    a, b = {"what": "door", "at": [1, 1], "end": None}, {"what": "window", "at": [1, 1.01], "end": None}
    now = [{"id": "G7", "start": [1, 1], "end": None}]
    assert by_place({"G": {"G1": a, "G2": b}}, "G", now) == ({}, [a, b])
    assert by_place({"G": {"G1": a}, "apart": {"G": [{**a, "at": [1, 1.01]}]}}, "G", now) == ({"G7": a}, [])


def test_a_word_goes_to_no_other_gap_or_space_that_starts_or_lies_where_its_own_did():
    gap, space = {"what": "door", "at": [1, 1], "end": [2, 1]}, {"is": "room", "at": [3, 3], "area_m2": 10.0}
    words = {"G": {"G1": gap}, "RG": {"RG1": space}}
    for end in ([5, 1], None):                                # the wall at its far side is gone: it runs on
        assert by_place(words, "G", [{"id": "G1", "start": [1, 1], "end": end}]) == ({}, [gap])
    assert by_place(words, "G", [{"id": "G4", "start": [2, 1], "end": [1, 1]}])[0]["G4"]["what"] == "door"            # the same, from its other end
    assert by_place(words, "RG", [{"id": "RG1", "at": [3, 3], "area_m2": 12.0}]) == ({}, [space])


@pytest.mark.parametrize("wall", ["H5", "H8"])
def test_words_given_with_every_wall_in_are_all_back_once_the_fault_is_mended(tmp_path, step, wall):
    _, run = read(tmp_path, "a", room.SIDES | room.WHOLE | MORE)
    _, said = worded(run)
    config, trace = run.parent / "config.json", run / "trace.json"
    step.trips = {(wall,): ("found", ValueError("x"))}
    left_out.build(step.build.main, config, run)
    words = json.loads((run / "words.json").read_text())
    assert {of: words[of] for of in said} != said
    step.trips = {}
    trace.write_text(json.dumps({**json.loads(trace.read_text()), "doubts": ["another reading"]}))
    left_out.build(step.build.main, config, run)
    words = json.loads((run / "words.json").read_text())
    assert {of: words[of] for of in said} == said and words["apart"] == {"G": [], "RG": []}


FACING = {"H8": room.level(2, 2.1, 0, 2), "H9": room.level(2, 2.1, 3, 3.5)}        # two in one line, a gap of a metre between them


def test_a_gap_that_runs_on_past_the_wall_left_out_has_no_word(tmp_path, step):
    """Its closing line would part the room where nobody was asked."""
    _, run = read(tmp_path, "a", room.SIDES | room.WHOLE | FACING)
    now, said = worded(run)
    between, = (x for x in now["gaps"] if x["end"] and x["length_m"] == pytest.approx(1.0, abs=0.01))
    step.trips = {("H9",): ("found", ValueError("x"))}
    left_out.build(step.build.main, run.parent / "config.json", run)
    after, words = (json.loads((run / f"{n}.json").read_text()) for n in ("gaps", "words"))
    on, = after["gaps"]
    assert left_out.fact(run)["left_out"] == ["H9"] and min(math.dist(on["start"], between[k]) for k in ("start", "end")) < 0.05
    assert words["G"] == {} and len(words["apart"]["G"]) == len(said["G"])
