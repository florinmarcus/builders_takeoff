"""The steps that ask the AI (proto/w1232), run whole with made-up answers: a stand-in `claude` gives them in turn. No AI is called."""
import json
import math
import os
import subprocess
import sys
from itertools import pairwise
from pathlib import Path

import pytest

from tests.test_rooms_step import SIDES, WHOLE, read, schedule

pymupdf = pytest.importorskip("pymupdf")          # the BIM group

STEPS = Path(__file__).resolve().parents[1] / "proto" / "w1232"
STAND_IN = f"""#!{sys.executable}
import json, os, sys
from pathlib import Path
here = Path(os.environ["ANSWERS"])
n = len(list(here.glob("asked_*"))) + 1
(here / f"asked_{{n}}").write_text(sys.argv[-1])
print(json.dumps({{"result": json.dumps(json.loads((here / "answers.json").read_text())[n - 1])}}))
"""
GAP, SPACE, SAW = {"what": "door", "why": ""}, {"is": "room", "ceiling": "flat", "height": "", "why": ""}, {"walls": [], "piers": [], "doubts": []}
# step: arguments, the saved name, a right answer, wrong ones with what the refusal must name
CASES = {
    "gaps": (["label.py", "CONFIG", "RUN", "gaps"], "gap_words", {"G": {"G2": GAP, "G3": GAP}}, [
        ({"G": {"G1": GAP, "G2": GAP, "G3": GAP}}, "ids unknown: G1"), ({"G": {"G2": GAP}}, "ids missing: G3"), ({"G": {"G2": GAP, "G9": GAP}}, "ids missing: G3; ids unknown: G9"), ({}, "ids missing: G2, G3")]),
    "rooms": (["label.py", "CONFIG", "RUN", "rooms"], "room_words", {"RG": {"RG2": SPACE}}, [({"RG": {"RG1": SPACE, "RG2": SPACE}}, "ids unknown: RG1")]),
    "trace": (["trace_walls.py", "RUN"], "trace", {"H": {"H1": "inside wall"}, **SAW}, [
        ({"H": {"H1": "inside wall", "H7": "not a wall"}, **SAW}, "ids unknown: H7"), ({"H": {"H1": "a fence"}, **SAW}, "a word outside the set: H1 'a fence'")]),
}
LOOK = {"open": {"A1": {"what": "open by design"}}, "H": {}, "drop": [], **SAW}
SEES = {                                                      # run on a drawn room: these steps look at the plan
    "look": (["look_again.py", "CONFIG", "RUN"], "again/look", LOOK, [({**LOOK, "open": {**LOOK["open"], "A9": {"what": "no wall"}}}, "ids unknown: A9"), ({**LOOK, "open": {}}, "ids missing: A1")]),
    "glass": (["glass.py", "CONFIG", "RUN"], "glass/glass_words", {"S": {"S1": {"what": "glass screen"}}}, [
        ({"S": {"S9": {"what": "not sure"}}}, "ids missing: S1; ids unknown: S9"), ({"S": {"S1": {"what": "a fence"}}}, "a word outside the set: S1 'a fence'")]),
    "doors": (["doors.py", "CONFIG", "RUN", "SHEETS", "RUN/doors"], "doors/words", {"K": {"K1": {"what": "single door"}}}, [
        ({"K": {"K1": {"what": "single door"}, "K9": {"what": "single door"}}}, "ids unknown: K9"), ({"K": {"K1": {"what": "a fence"}}}, "a word outside the set: K1 'a fence'")]),
}
CASES |= SEES
WRONG = [(step, answer, why) for step, (_, _, _, wrong) in CASES.items() for answer, why in wrong]


def bare_run(tmp_path, folder):
    sheet = pymupdf.open()
    sheet.new_page()
    sheet.save(tmp_path / "ceilings.pdf")
    (tmp_path / "config.json").write_text(json.dumps({"ceilings": str(tmp_path / "ceilings.pdf")}))
    (folder / "found.json").write_text(json.dumps({"scale": 50, "strips": [{"id": "H1"}, {"id": "H2"}]}))
    (folder / "gaps.json").write_text(json.dumps({"gaps": [{"id": i, "start": [1.0, n], "end": None} for n, i in enumerate(("G2", "G3"))], "regions": [{"id": "RG2", "at": [1.0, 1.0], "area_m2": 9.0}]}))


def drawn_room(tmp_path):
    """A room of two names with a line right across it, and a door's swing in its bottom wall, which is an inside one."""
    arc = [(1 + 0.8 * math.cos(n * math.pi / 24), 0.8 * math.sin(n * math.pi / 24)) for n in range(13)]
    read(tmp_path, SIDES | WHOLE, [((3, 0), (3, 4)), *pairwise(arc), ((1, 0), (1, 0.8))], words=(("Store", (4, 2)),))
    path = tmp_path / "run" / "answers.json"
    held = json.loads(path.read_text())
    for w in held["walls"].values():
        w["external"] = False
    path.write_text(json.dumps(held))
    (tmp_path / "run" / "words.json").write_text(json.dumps({"G": {}, "RG": {}}))
    (tmp_path / "run" / "pictures").mkdir(exist_ok=True)
    (tmp_path / "sheets.json").write_text(json.dumps({"schedules": [], "plans": []}))


def run(tmp_path, step, *answers, more=()):
    """The step on a small made-up run: what it printed and why it stopped, what the AI was asked, and the run's files."""
    folder, here = tmp_path / "run", tmp_path / "stand_in"
    if step in SEES and not folder.exists():
        drawn_room(tmp_path)
    for d in (folder, here):
        d.mkdir(exist_ok=True)
    for old in here.glob("asked_*"):
        old.unlink()
    if step not in SEES:
        bare_run(tmp_path, folder)
    (here / "answers.json").write_text(json.dumps(answers))
    (here / "claude").write_text(STAND_IN)
    (here / "claude").chmod(0o755)
    args = [{"CONFIG": str(tmp_path / "config.json"), "RUN": str(folder), "SHEETS": str(tmp_path / "sheets.json"), "RUN/doors": str(folder / "doors")}.get(a, a) for a in CASES[step][0]] + [str(x) for x in more]
    r = subprocess.run([sys.executable, str(STEPS / args[0]), *args[1:]], capture_output=True, text=True, check=False,
                       env={**os.environ, "ANSWERS": str(here), "PATH": f"{here}{os.pathsep}{os.environ['PATH']}"})
    return r, [(here / f"asked_{n}").read_text() for n in range(1, len(list(here.glob("asked_*"))) + 1)], folder


def saved(folder, name):
    return json.loads((folder / f"{name}.json").read_text())


@pytest.mark.parametrize("step", CASES)
def test_a_right_answer_is_asked_for_once(tmp_path, step):
    r, asked, folder = run(tmp_path, step, CASES[step][2])
    assert r.returncode == 0 and len(asked) == 1 and "asked twice" not in r.stdout and not list(folder.rglob("*refused*"))


@pytest.mark.parametrize(("step", "wrong", "why"), WRONG)
def test_a_refused_answer_is_asked_for_once_more_with_the_reason(tmp_path, step, wrong, why):
    _, name, right, _ = CASES[step]
    r, asked, folder = run(tmp_path, step, wrong, right)
    assert r.returncode == 0 and len(asked) == 2 and f"asked twice, the first answer is refused: {why}" in r.stdout
    assert asked[1].startswith(asked[0]) and why in asked[1][len(asked[0]):] and why not in asked[0]
    assert (saved(folder, f"{name}_refused"), saved(folder, name)) == (wrong, right)                      # both kept, and the raw ones
    assert [json.loads(saved(folder, f"{n}_raw")["result"]) for n in (f"{name}_refused", name)] == [wrong, right]
    if step == "gaps":
        assert set(saved(folder, "words")["G"]) == {"G2", "G3"}
    if step == "doors":
        assert saved(folder, "doors/doors")["ai_calls"] == 2


@pytest.mark.parametrize(("step", "wrong", "why"), WRONG)
def test_two_refused_answers_stop_the_step_and_a_third_is_never_asked_for(tmp_path, step, wrong, why):
    _, name, right, _ = CASES[step]
    r, asked, folder = run(tmp_path, step, wrong, wrong, right)
    assert r.returncode and len(asked) == 2 and f"refused twice: {why}" in r.stderr
    assert saved(folder, f"{name}_refused") == saved(folder, name) == wrong
    assert not any((folder / made).exists() for made in ("strips_not_labelled.json", "again/trace.json", "glass/glass.json", "doors/doors.json")) and (step in SEES or not (folder / "words.json").exists())


DOOR = {"K": {"K1": {"what": "single door"}}}
LEAF = {"C": {"C1": {"what": "door leaf", "why": "said by the test"}}}


def headed(tmp_path):
    """The drawn room, with a schedule whose width stands under a heading code does not know (W1.316)."""
    drawn_room(tmp_path)
    schedule(tmp_path, "826", "Leaf Width as survey")
    (tmp_path / "sheets.json").write_text(json.dumps({"schedules": [str(tmp_path / "schedule.pdf")], "plans": []}))


def test_a_heading_code_does_not_know_is_asked_about_once_and_kept_for_the_next_run(tmp_path):
    headed(tmp_path)
    r, asked, folder = run(tmp_path, "doors", DOOR, LEAF)
    assert r.returncode == 0 and len(asked) == 2 and '- C1: heading "Leaf Width as survey"; the other headings: Ref; Leaf Height; some cells: 826 | 826' in asked[1]
    assert saved(folder, "doors/columns") == {"C": {"C1": {**LEAF["C"]["C1"], "schedule": "schedule.pdf", "heading": "leaf width as survey"}}}
    assert saved(folder, "doors/doors")["ai_calls"] == 2
    (tmp_path / "before").mkdir()
    for n in ("columns", "doors"):
        (tmp_path / "before" / f"{n}.json").write_text((folder / "doors" / f"{n}.json").read_text())
        (folder / "doors" / f"{n}.json").unlink()
    r, asked, _ = run(tmp_path, "doors", more=("--keep", tmp_path / "before"))
    assert r.returncode == 0 and asked == [] and saved(folder, "doors/columns")["C"]["C1"]["what"] == "door leaf"


@pytest.mark.parametrize(("said", "why"), [({"C1": {"what": "structural opening"}}, "C1: its heading does not name a structural opening"), ({"C1": {"what": "a width"}}, "a word outside the set: C1 'a width'"),
                                           ({**LEAF["C"], "C2": {"what": "neither"}}, "ids unknown: C2"), ({}, "ids missing: C1")])
def test_an_answer_a_heading_does_not_bear_out_is_refused_and_twice_stops_the_step(tmp_path, said, why):
    headed(tmp_path)
    r, asked, folder = run(tmp_path, "doors", DOOR, {"C": said}, {"C": said})
    assert r.returncode and len(asked) == 3 and why in asked[2] and f"columns: the answer is refused twice: {why}" in r.stderr
    assert not (folder / "doors" / "doors.json").exists()


def test_a_step_run_again_leaves_no_refused_answer_of_the_run_before(tmp_path):
    _, name, right, [(wrong, _), *_] = CASES["gaps"]
    run(tmp_path, "gaps", wrong, right)
    r, asked, folder = run(tmp_path, "gaps", right)
    assert r.returncode == 0 and len(asked) == 1 and not list(folder.rglob("*refused*"))


@pytest.mark.parametrize(("change", "why"), [
    ({}, "None"), ({"open": {}}, "ids missing: A1"), ({"open": {"A1": {"what": "a fence"}}}, "a word outside the set: A1 'a fence'"), ({"H": {"H9": "inside wall"}}, "ids unknown: H9"),
    ({"H": {"H1": "a fence"}}, "a word outside the set: H1 'a fence'"), ({"drop": ["T9"]}, "ids unknown: T9"), ({"walls": [{"id": "L1", "replaces": "T8"}]}, "ids unknown: T8")])
def test_look_again_names_the_ids_it_refuses(change, why):
    said = {"open": {"A1": {"what": "no wall"}}, "H": {"H1": "inside wall"}, "drop": ["T1"], "walls": [], "piers": [], **change}
    code = "import json, sys; from look_again import checked; print(checked(json.loads(sys.argv[1]), {'A1'}, {'H1'}, {'T1'}))"
    r = subprocess.run([sys.executable, "-c", code, json.dumps(said)], cwd=STEPS, capture_output=True, text=True, check=True)
    assert r.stdout.strip() == why
