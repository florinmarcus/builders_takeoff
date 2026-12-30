"""What build.py keeps between its runs (proto/w1232/kept.py, W1.387): the same answers to the byte, and never an old piece for a new input."""
from __future__ import annotations

import json
import os
import shutil
import sys
import time
from types import SimpleNamespace

import pytest

from tests.test_rooms_step import BUILD, SIDES, WHOLE, paper, read, subprocess

pymupdf = pytest.importorskip("pymupdf")
sys.path.insert(0, str(BUILD.parent))
import kept as k


@pytest.fixture
def plan(tmp_path):
    (tmp_path / "plan.pdf").write_bytes(b"a drawing")
    return tmp_path / "plan.pdf"


def test_a_piece_is_made_once_and_comes_back_as_it_was(tmp_path, plan):
    made = []

    def make():
        made.append(1)
        return [((0.1 + 0.2, -0.0), None), "x"]
    first = k.Kept(tmp_path / "kept", plan)("a", make, [1.5], 50)
    again = k.Kept(tmp_path / "kept", plan)("a", make, [1.5], 50)
    assert repr(first) == repr(again) == repr(make()) and len(made) == 2


def test_nothing_found_is_kept_too(tmp_path, plan):
    kept = k.Kept(tmp_path / "kept", plan)
    assert kept("a", lambda: None) is None
    assert kept("a", lambda: pytest.fail("made again")) is None


def test_another_name_input_drawing_or_code_is_another_piece(tmp_path, plan, monkeypatch):
    def kept():
        return k.Kept(tmp_path / "kept", plan)
    kept()("a", lambda: "old", 1.0, 50)
    assert kept()("b", lambda: "new", 1.0, 50) == "new"
    assert kept()("a", lambda: "new", 1.0000000000000002, 50) == "new"
    assert kept()("a", lambda: "new", [1.0, 50]) == "new"
    plan.write_bytes(b"a drawing, changed")
    assert kept()("a", lambda: "new drawing", 1.0, 50) == "new drawing"
    monkeypatch.setattr(k, "_code", lambda: "other code")
    assert kept()("a", lambda: "new code", 1.0, 50) == "new code"
    monkeypatch.setattr(k.platform, "python_version", lambda: "another")
    assert kept()("a", lambda: "new python", 1.0, 50) == "new python"
    every = list(k.metadata.distributions())
    monkeypatch.setattr(k.metadata, "distributions", lambda: [SimpleNamespace(metadata=d.metadata, version="0.0.1") if d.metadata["Name"].lower() == "pymupdf" else d for d in every])
    assert kept()("a", lambda: "new package", 1.0, 50) == "new package"


def test_any_change_in_the_readers_code_or_settings_counts(tmp_path, monkeypatch):
    for part in k.CODE:
        (tmp_path / part).mkdir(parents=True, exist_ok=True)
        (tmp_path / part / "x.py").write_text("a = 1")
    (tmp_path / "bim" / "reader").mkdir()
    (tmp_path / "bim" / "reader" / "tolerances.json").write_text("{}")
    monkeypatch.setattr(k, "ROOT", tmp_path)
    before = k._code()
    (tmp_path / "bim" / "__pycache__").mkdir()
    (tmp_path / "bim" / "__pycache__" / "x.pyc").write_bytes(b"python's own")
    assert k._code() == before
    (tmp_path / "bim" / "reader" / "tolerances.json").write_text('{"white": 0.9}')
    assert k._code() != before
    before = k._code()
    for part in k.CODE:
        (tmp_path / part / "x.py").write_text("a = 2")
        after = k._code()
        assert after != before
        before = after


def test_a_broken_piece_is_made_again_and_an_old_one_deleted(tmp_path, plan):
    k.Kept(tmp_path / "kept", plan)("a", lambda: 1)
    [file] = (tmp_path / "kept").iterdir()
    file.write_bytes(file.read_bytes()[:3])
    assert k.Kept(tmp_path / "kept", plan)("a", lambda: 2) == 2
    then = time.time() - (k.DAYS + 1) * 86400
    os.utime(file, (then, then))
    k.Kept(tmp_path / "kept", plan)
    assert not file.exists()


def test_where_nothing_can_be_written_the_work_is_done_all_the_same(tmp_path, plan):
    (tmp_path / "kept").write_text("a file is in the way")
    assert k.Kept(tmp_path / "kept", plan)("a", lambda: 7) == 7


def outputs(run):
    return {p.relative_to(run): p.read_bytes() for p in sorted(run.rglob("*")) if p.name in ("answers.json", "gaps.json") or p.parent.name == "pictures2"}


def build(tmp_path, code=BUILD):
    done = subprocess.run([sys.executable, str(code), str(tmp_path / "config.json"), str(tmp_path / "run")], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr
    return done.stdout, outputs(tmp_path / "run")


INSIDE = ((2.5, 0), (2.5, 4)), ((2.6, 0), (2.6, 4))           # a wall traced by the AI, drawn on the plan


@pytest.fixture
def reading(tmp_path):
    read(tmp_path, SIDES | WHOLE, drawn=[*INSIDE], traces=[INSIDE])
    return tmp_path


def emptied(folder):
    for p in folder.iterdir():
        p.unlink()


def changed(path, change):
    was = json.loads(path.read_text())
    change(was)
    path.write_text(json.dumps(was))


def test_a_second_build_gives_the_same_bytes(reading):
    folder = reading / "kept"
    emptied(folder)                                           # `read` has built it once
    first = build(reading)
    pieces = set(folder.iterdir())
    assert {p.name.split("-")[0] for p in pieces} >= {"grid", "strip", "sheet", "trace", "swings"}
    assert build(reading) == first and set(folder.iterdir()) == pieces


def draw_again(at):
    """The same plan with more drawn on it: the traced wall once more, 40 mm further on."""
    doc = pymupdf.open(at / "plan.pdf")
    for a, b in INSIDE:
        doc[0].draw_line(*([v * 72 / 25.4 for v in paper((x + 0.04, y))] for x, y in (a, b)), width=0.3)
    doc.save(at / "new.pdf")
    doc.close()
    (at / "new.pdf").replace(at / "plan.pdf")


def shifted(trace):
    trace["walls"][0].update({f: [v + 400 * (n % 2 == 0) for n, v in enumerate(trace["walls"][0][f])] for f in ("face_a", "face_b")})


@pytest.mark.parametrize("change", [
    draw_again,
    lambda at: changed(at / "run" / "found.json", lambda f: f.update(scale=100)),
    lambda at: changed(at / "run" / "found.json", lambda f: f["strips"].pop(0)),
    lambda at: changed(at / "run" / "trace.json", shifted),
    lambda at: changed(at / "config.json", lambda c: c.update(plan_number="another")),
    lambda at: changed(at / "config.json", lambda c: c.update(plan_box_mm=[50, 50, 150, 260])),
], ids=["the drawing", "the scale", "a strip less", "a trace moved", "the plan's number", "the plan's box"])
def test_after_a_change_the_build_is_what_it_is_with_nothing_kept(reading, change):
    build(reading)
    had = {p.name for p in (reading / "kept").iterdir()}
    change(reading)
    after = build(reading)
    assert {p.name for p in (reading / "kept").iterdir()} > had          # something was made anew, and all of it as if nothing were kept:
    emptied(reading / "kept")
    assert after == build(reading)


def test_after_a_changed_line_of_reader_code_nothing_old_is_used(reading, tmp_path_factory):
    code = tmp_path_factory.mktemp("code")
    for part in k.CODE:
        shutil.copytree(k.ROOT / part, code / part, ignore=shutil.ignore_patterns("__pycache__"))
    mine = code / "proto" / "w1232" / "build.py"
    first = build(reading, mine)
    faces = code / "bim" / "reader" / "job" / "faces.py"
    line = "def faces(face_a: Line, face_b: Line, drawn: Sequence[Line], scale: float) -> list[tuple[Line, Line]]:\n"
    text = faces.read_text()
    assert text.count(line) == 1
    faces.write_text(text.replace(line, line + "    return []\n"))                 # no traced wall is measured any more
    after = build(reading, mine)
    emptied(reading / "kept")
    assert after == build(reading, mine) and after != first


@pytest.mark.parametrize("cut", [0, 1, 0.5, -1], ids=["empty", "one byte", "half", "a byte short"])
def test_a_half_written_file_is_never_used(reading, cut):
    first = build(reading)
    for p in (reading / "kept").iterdir():
        b = p.read_bytes()
        p.write_bytes(b[:len(b) // 2] if cut == 0.5 else b[:cut])
    assert build(reading) == first and build(reading) == first


def test_a_file_put_in_another_ones_place_is_never_used(tmp_path, plan):
    kept = k.Kept(tmp_path / "kept", plan)
    kept("a", lambda: "a's", 1)
    [a] = (tmp_path / "kept").iterdir()
    kept("a", lambda: "b's", 2)
    [b] = set((tmp_path / "kept").iterdir()) - {a}
    b.write_bytes(a.read_bytes())
    assert kept("a", lambda: "b's", 2) == "b's"


def test_four_builds_at_once_do_not_spoil_each_other(reading):
    """On an empty folder, each reading in a folder of its own: as when it is built alone."""
    runs = [reading / f"run{n}" for n in range(4)]
    for r in runs:
        shutil.copytree(reading / "run", r)
    alone = build(reading)
    emptied(reading / "kept")
    going = [subprocess.Popen([sys.executable, str(BUILD), str(reading / "config.json"), str(r)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for r in runs]
    said = [p.communicate() for p in going]
    assert [p.returncode for p in going] == [0] * 4, said
    assert all((out, outputs(r)) == alone for (out, _), r in zip(said, runs, strict=True))
    assert build(reading) == alone and not [p for p in (reading / "kept").iterdir() if "-" not in p.name]        # no half file left
