"""W1.584: a wall not held, of whatever kind, does not stop the steps that come after the first look: `look_again` shows what the AI can answer about, and the floor
is measured to its end. Floors drawn by code, and a stand-in for the AI."""
import json
import subprocess
import sys

import pytest

pymupdf = pytest.importorskip("pymupdf")

from proto.w1451.steps import _script
from tests import test_rooms_step as room
from tests.random_floors import floor
from tests.run_house import stand_in

LOW = ((1, 2.02), (1.4, 2.02))
KINDS = {"a strip": dict(strips=room.SIDES | room.WHOLE | {"H9": (((2, 2), (2, 2)), ((2, 2.1), (4, 2.1)))}, inside=("H9",)),
         "a trace": dict(strips=room.SIDES | room.WHOLE, traces=[(((2, 2), (2, 2)), ((2, 2.1), (3, 2.1)))]),
         "a flat boxed piece": dict(strips=room.SIDES | room.WHOLE, piers=[(1, 2, 1.4, 2.05)], drawn=[LOW]),
         "a wall of layers": floor(21)}
SHOWN = {"a strip": "- H9: ", "a trace": "- T1: ", "a flat boxed piece": "", "a wall of layers": "- J1 ("}


@pytest.fixture
def steps(tmp_path):
    """Each step a process of its own, as the run has them, and every prompt the AI was given."""
    env = stand_in(tmp_path / "ai", {}, ["Bedroom"]) | {"PYTHONPATH": str(room.BUILD.parents[2])}
    config, run = tmp_path / "config.json", tmp_path / "run"

    def go(name, at, *more):
        its = [] if name == "label gaps" else [str(config)]                 # the one that needs none
        r = subprocess.run([sys.executable, *_script(name), *its, str(run / at), *map(str, more)],
                           capture_output=True, text=True, check=False, env=env)
        assert r.returncode == 0, f"{name} {at}: {r.stderr[-900:]}"
    return go


@pytest.mark.parametrize("kind", KINDS)
def test_a_floor_with_a_wall_not_held_is_read_to_its_end(tmp_path, steps, kind):
    first, run = room.read(tmp_path, **KINDS[kind]), tmp_path / "run"
    lost = [x["id"] for x in first["not_held"] if x["what"] == "wall"]
    assert any(i[0] == {"a strip": "H", "a trace": "T", "a flat boxed piece": "M", "a wall of layers": "J"}[kind] for i in lost)
    (run / "pictures").mkdir(exist_ok=True)                   # of the first step
    (blank := pymupdf.open()).new_page()                      # no ceiling plan, as the run gives it
    blank.save(tmp_path / "blank.pdf")
    config = json.loads((tmp_path / "config.json").read_text())
    (tmp_path / "config.json").write_text(json.dumps({**config, "ceilings": str(tmp_path / "blank.pdf")}))
    (tmp_path / "sheets.json").write_text('{"schedules": [], "plans": []}')
    again, glass = "again", "again/glass"
    steps("look_again", ".")
    for name, at, *more in (("build", again), ("label gaps", again, "--before", run), ("build", again), ("label rooms", again, "--before", run), ("build", again),
                            ("glass", again), ("build", glass), ("label rooms", glass, "--before", run / again), ("build", glass), ("doors", glass, tmp_path / "sheets.json", run / "doors")):
        steps(name, at, *more)
    last = json.loads((run / glass / "answers.json").read_text())
    assert [(r["names"], r["outline_m2"]) for r in last["rooms"].values()] == [(r["names"], r["outline_m2"]) for r in first["rooms"].values()] != []
    assert [x["id"] for x in last["not_held"] if x["what"] == "wall"] == lost                       # still told
    assert (run / "doors" / "doors.json").exists()


@pytest.mark.parametrize("kind", KINDS)
def test_the_ai_is_shown_what_it_can_answer_about(tmp_path, monkeypatch, kind):
    """A wall of layers by its strips, whose ids it can answer with; a boxed piece not at all, as no answer there is about one."""
    monkeypatch.syspath_prepend(str(room.BUILD.parent))
    import look_again
    got, run, seen = room.read(tmp_path, **KINDS[kind]), tmp_path / "run", []
    config, trace, found = (json.loads(p.read_text()) for p in (tmp_path / "config.json", run / "trace.json", run / "found.json"))
    monkeypatch.setattr(look_again, "tiles", lambda *a, **_: seen.append({i for _, i in a[2]}))
    look_again.pictures(config, run, run / "look", [], got, trace, found)
    lines = look_again.not_held(got, trace, found)
    if not (start := SHOWN[kind]):
        assert lines == [] and not any(i[0] == "M" for i in seen[0])
        return
    line, = (x for x in lines if x.startswith(start))
    of = line.partition("(")[2].partition(" side by side)")[0].split(" and ") if kind == "a wall of layers" else [start[2:-2]]
    assert set(of) <= seen[0] & {x["id"] for x in (*found["strips"], *trace["walls"])} and (len(of) > 1) is (kind == "a wall of layers")
