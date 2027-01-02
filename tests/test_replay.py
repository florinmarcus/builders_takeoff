"""The replay (evals/replay.py, W1.486): two versions of the code on the same saved answers of the AI, on a house drawn by code. Each planted fault is an edit to a copy of the
code; each has to be caught, and a new number for the same thing must move nothing. No AI is asked, and every size is invented."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from evals import replay as rp
from evals import replay_ai as ai
from tests.planted import LIST, SCALE, plant

ROOT = Path(__file__).resolve().parents[1]
G = "Ground floor"
WINDOWS = "a replay does not run on Windows"                       # that it stops there is tested everywhere
replays = pytest.mark.skipif(sys.platform == "win32", reason=WINDOWS)


# ---- the stand-in, piece by piece --------------------------------------------------------------------------------------------------------------------

def strip(x: float, y0: float = 0.0, y1: float = 3.0) -> dict:
    return {"points": [[x, y0], [x, y1], [x + 0.1, y0], [x + 0.1, y1]]}


def test_an_answer_goes_with_the_thing_and_not_with_its_number():
    then, now = {"H1": strip(1), "H2": strip(5)}, {"H1": strip(5.01), "H2": strip(1)}
    same = ai.carried(now, then)
    assert same == {"H1": "H2", "H2": "H1"}
    trace = next(k for k in ai.KINDS if k.name == "trace")
    said = {"H": {"H1": "outside wall", "H2": "not a wall"}, "walls": [], "piers": [], "doubts": []}
    assert ai.answer(trace, said, same, now, {})["H"] == {"H1": "not a wall", "H2": "outside wall"}


def turned(x):
    """The same strip as another finder gives it: from its other end."""
    p = strip(x)["points"]
    return {"points": [p[1], p[0], p[3], p[2]]}


@pytest.mark.parametrize("now, then, same", [
    # two strips 3 cm apart, both unmoved, numbered the other way round
    ({"H1": strip(1.03), "H2": strip(1)}, {"H1": strip(1), "H2": strip(1.03)}, {"H1": "H2", "H2": "H1"}),
    # one of them moved nearly onto the other: the unmoved one keeps its word, the moved one is not guessed
    ({"H1": strip(1), "H2": strip(1.002)}, {"H1": strip(1), "H2": strip(1.03)}, {"H1": "H1"}),
    # two finders give one wall, each from its own end, listed the other way round now
    ({"H1": turned(1), "H2": strip(1)}, {"H1": strip(1), "H2": turned(1)}, {"H1": "H2", "H2": "H1"}),
    # two that are equal point for point: nothing tells them apart, their numbers least of all
    ({"L1": strip(1), "L2": strip(1)}, {"L1": strip(1), "L2": strip(1)}, {}),
    # one more than before, close by: only that one was never shown
    ({"H1": strip(1), "H2": strip(1.02), "H3": strip(1.03)}, {"H1": strip(1), "H2": strip(1.02)}, {"H1": "H1", "H2": "H2"}),
    # a second one beside the first: the first keeps its word
    ({"H1": strip(1), "H2": strip(1.02)}, {"H1": strip(1)}, {"H1": "H1"}),
    # both moved by 1.5 cm: which is which is not known
    ({"H1": strip(1.015), "H2": strip(1.045)}, {"H1": strip(1), "H2": strip(1.03)}, {}),
    # alone, a strip may move by 1.5 cm, or be drawn from its other end
    ({"H1": turned(1.015)}, {"H4": strip(1)}, {"H1": "H4"})])
def test_of_things_close_together_each_gets_the_word_of_the_one_at_its_very_points_or_none(now, then, same):
    assert ai.carried(now, then) == same


@pytest.mark.parametrize("now", [{"H1": strip(1.2)}, {"H1": strip(1.01), "H2": strip(1.03)}])               # it moved; or two stand near where one stood
def test_a_thing_that_moved_or_is_two_now_was_never_shown(now):
    assert ai.carried(now, {"H1": strip(1)}) == {}


def test_a_door_with_no_wall_is_known_by_its_picture_whatever_number_stands_on_it(tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    near = next(k for k in ai.KINDS if k.name == "near")

    def cutting(folder, number, x):
        page = pymupdf.open().new_page(width=1000, height=1000)
        page.draw_line((x, 500), (x + 200, 500), color=(0.9, 0, 0), width=5)
        page.draw_rect(pymupdf.Rect(0, 0, 90, 50), color=(0.6, 0, 0.6), fill=(1, 0.95, 0.2))
        page.insert_text((14, 38), number, fontsize=36)
        (tmp_path / folder / "near").mkdir(parents=True, exist_ok=True)
        page.get_pixmap().save(tmp_path / folder / "near" / f"{number}.png")
    for folder, number, x in (("then", "S1", 100), ("then", "S2", 400), ("now", "S1", 400), ("now", "S2", 100), ("now", "S3", 700)):
        cutting(folder, number, x)
    then, now = (ai.items(near, near.starts + "\n" + "\n".join(ids), tmp_path / f) for f, ids in (("then", ("- S1", "- S2")), ("now", ("- S1", "- S2", "- S3"))))
    assert ai.carried(now, then) == {"S1": "S2", "S2": "S1"}


def test_a_moved_gap_gets_a_word_that_closes_nothing_and_is_told():
    gap = next(k for k in ai.KINDS if k.name == "gap_words")
    then = {"G1": {"points": [[0, 0], [0, 1]], "words": ""}, "G2": {"points": [[4, 0]], "words": "nothing ahead"}}
    now = {"G1": {"points": [[4, 0]], "words": "nothing ahead"}, "G2": {"points": [[0, 1], [0, 0]], "words": ""}, "G3": {"points": [[2, 0], [2, 1]], "words": ""}}
    same = ai.carried(now, then)
    assert same == {"G1": "G2", "G2": "G1"}                                                    # also from its other end
    got = ai.answer(gap, {"G": {"G1": {"what": "open between rooms"}, "G2": {"what": "already closed"}}}, same, now, {})["G"]
    assert (got["G1"]["what"], got["G2"]["what"], got["G3"]["what"]) == ("already closed", "open between rooms", ai.ASIDE)
    build = (ROOT / "proto" / "w1232" / "build.py").read_text()
    assert ai.ASIDE not in build


def test_the_second_look_speaks_of_strips_by_place_and_of_its_own_traces_by_name():
    look = next(k for k in ai.KINDS if k.name == "look")
    said = {"open": {"A1": {"what": "wall missed"}}, "H": {"H1": "inside wall", "H7": "not a wall"}, "drop": ["H1", "T2", "H7"], "walls": [{"id": "L1", "replaces": "H1"}, {"id": "L2", "replaces": "H7"}], "piers": []}
    got = ai.answer(look, said, {"A3": "A1"}, {"A3": {}, "A4": {}}, {"H": {"H1": "H4"}})
    assert got["open"] == {"A3": {"what": "wall missed"}, "A4": {"what": "cannot tell"}} and got["H"] == {"H4": "inside wall"} and got["drop"] == ["H4", "T2"]
    assert got["walls"] == [{"id": "L1", "replaces": "H4"}, {"id": "L2"}]


def test_a_space_is_the_same_one_while_most_of_it_is():
    def square(n):
        return {"shape": [[[0, 0], [n, 0], [n, 5], [0, 5]]], "points": [[1, 1]]}
    pytest.importorskip("bim.bimmodel")
    assert ai.alike(square(4), square(4.3)) and not ai.alike(square(4), square(8))


# ---- what moved -------------------------------------------------------------------------------------------------------------------------------------

def room(i, x, y, wide, deep, name="a", sure=True, listed=True, questions=(), m2=None, ceiling=None):
    m2 = wide * deep if m2 is None else m2
    return rp.Room(i, [[[x, y], [x + wide, y], [x + wide, y + deep], [x, y + deep]]], wide * deep, m2 if listed else None, wide * deep if ceiling is None else ceiling or None, listed, name, sure, list(questions))


def moved(was, now, **after):
    a, b = rp.Floor(G, list(was)), rp.Floor(G, list(now), **after)
    return rp.compare("P-901", *(rp.Replay("P-901", v, "", 1, {"g": f}) for v, f in (("a", a), ("b", b))))


A, B = room("R1", 0, 0, 4, 5), room("R2", 5, 0, 4, 5)


def test_other_room_numbers_alone_are_no_move():
    assert {x.result for x in moved([A, B], [room("R1", 5, 0, 4, 5), room("R2", 0, 0, 4, 5)])} == {rp.SAME}


def test_one_gone_and_one_new_of_the_same_size_are_both_named():
    got = moved([A, B], [A, room("R2", 20, 0, 4, 5)])
    assert sorted((x.result, x.what) for x in got) == [("moved", "gone"), ("moved", "new"), ("same", "")]


def test_one_larger_and_one_smaller_are_both_named_and_do_not_cancel():
    got = moved([A, B], [room("R1", 0, 0, 5, 5), room("R2", 6, 0, 3, 5)])
    assert [x.what for x in got] == ["outline 20.00 to 25.00 m2; on the list 20.00 to 25.00 m2; its ceiling 20.00 to 25.00 m2", "outline 20.00 to 15.00 m2; on the list 20.00 to 15.00 m2; its ceiling 20.00 to 15.00 m2"]
    text = "\n".join(rp.report(21, "t", [("P-901", *(rp.Replay("P-901", "a", "", 1, {"g": rp.Floor(G)}) for _ in "ab"), got)]))
    assert "| 0 | 2 | 0 | 5.00 | 5.00 |" in text


@pytest.mark.parametrize("now, says", [
    ([room("R1", 0, 0, 9, 5)], "joined"),
    ([room("R1", 0, 0, 2, 5), room("R2", 2, 0, 2, 5), B], "split"),
    ([room("R1", 0, 0, 4, 5, "b"), B], "another name"),
    ([room("R1", 0, 0, 4, 5, listed=False), B], "counted no more"),
    ([room("R1", 0, 0, 4, 5, sure=False), B], "in doubt now"),
    ([room("R1", 0, 0, 4, 5, m2=18.0), B], "on the list 20.00 to 18.00 m2"),
    ([room("R1", 0, 0, 4, 5, ceiling=19.0), B], "its ceiling 20.00 to 19.00 m2"),
    ([room("R1", 0, 0, 4, 5, ceiling=0), B], "no ceiling line now"),
    ([room("R1", 0, 0, 4, 5, questions=["ceiling"]), B], "a warning more: ceiling")])
def test_each_move_is_called_what_it_is(now, says):
    assert [x.what for x in moved([A, B], now) if x.result != rp.SAME] == [says]


def test_a_warning_that_is_gone_shows_though_no_m2_moves():
    x, = (x for x in moved([room("R1", 0, 0, 4, 5, sure=False, questions=["stair_in"])], [room("R1", 0, 0, 4, 5)]))
    assert (x.result, x.what, x.m2_before, x.m2_after) == ("moved", "in doubt no more; a warning less: stair_in", 20, 20)


def test_a_room_beside_what_the_ai_was_never_shown_is_not_comparable_and_never_green():
    got = moved([A, B], [A, B], never_shown=[[4.1, 2.0]])
    assert [(x.before, x.result) for x in got] == [("R1", rp.NOT), ("R2", rp.SAME)]
    assert {x.result for x in moved([A, B], [A, B], changed=["gap_words"])} == {rp.NOT} == {x.result for x in moved([A, B], [], asked="gap_words", stop="03 label")}
    assert {x.result for x in moved([A, B], [A, B], nowhere=["near"])} == {rp.NOT} == {x.result for x in moved([A, B], [A, B], unsaid=1)}


@pytest.mark.parametrize("points", [[[4.1, -20], [4.1, 25], [4.2, -20], [4.2, 25]], [[4.1, -20], [4.1, 25]]])
def test_a_long_thing_beside_the_middle_of_a_room_counts_too(tmp_path, points):
    """A strip, or a gap, that the AI was never shown: both its ends stand 20 m away, and it runs along the west room."""
    call = {"floor": "g", "call": "run/trace", "failed": "", "items": {"H1": {"points": points}}, "never_shown": ["H1"]}
    f = rp._floor(G, tmp_path, "g", [call], True)
    assert [(x.before, x.result) for x in moved([A, B], [room("R1", 0, 0, 4, 5, m2=18.0), B], never_shown=f.never_shown)] == [("R1", rp.NOT), ("R2", rp.SAME)]


def asked_heights(tmp_path, monkeypatch, then, now):
    """The spaces of a floor asked about with these printed heights, once and now. RG1 was given V1. What the stand-in answers, and writes down."""
    spaces = {i: {"shape": [[[x, 0], [x + 4, 0], [x + 4, 5], [x, 5]]], "points": [[x + 1, 1]]} for i, x in (("RG1", 0), ("RG2", 5))}
    monkeypatch.setattr(ai, "items", lambda *a: spaces)
    start = next(k for k in ai.KINDS if k.name == "room_words").starts + ' {"RG" Heights: '
    at, saved, log = tmp_path / "home" / "floors" / "g" / "k" / "run", tmp_path / "saved" / "run", {}
    at.mkdir(parents=True)
    saved.mkdir(parents=True)
    said = {"RG": {"RG1": {"is": "room", "ceiling": "flat", "height": "V1"}, "RG2": {"is": "room", "ceiling": "flat", "height": ""}}}
    (saved / "room_words_raw.json").write_text(json.dumps({"result": json.dumps(said)}))
    settings = {"home": str(tmp_path / "home"), "saved": {"g": str(tmp_path / "saved")}, "first": None}
    first: dict = {}
    ai.reply(settings, start + then, at, first)
    (tmp_path / "first.json").write_text(json.dumps({f"g|{first['call']}": first}))
    got = json.loads(json.loads(ai.reply({**settings, "first": str(tmp_path / "first.json")}, start + now, at, log))["result"])["RG"]
    return got["RG1"]["height"], rp._floor(G, tmp_path, "g", [{**log, "failed": ""}], True)


@pytest.mark.parametrize("then, now, height, spaces, whole", [
    # other numbers alone
    ("V1 +2400 at [10, 20], V2 +2700 at [50, 20]", "V1 +2700 at [50, 20], V2 +2400 at [10, 20]", "V2", False, False),
    # printed twice at one place: the same height
    ("V1 +2400 at [10, 20], V2 +2400 at [10, 20]", "V1 +2400 at [10, 20], V2 +2400 at [10, 20]", "V1", False, False),
    # the one that RG1 was given is gone
    ("V1 +2400 at [10, 20], V2 +2700 at [50, 20]", "V1 +2700 at [50, 20]", "", True, False),
    # one that nobody was given is gone
    ("V1 +2400 at [10, 20], V2 +2700 at [50, 20]", "V1 +2400 at [10, 20]", "V1", False, False),
    # it moved
    ("V1 +2400 at [10, 20]", "V1 +2400 at [11, 20]", "", True, True),
    # one more, that any space might have been given
    ("V1 +2400 at [10, 20]", "V1 +2400 at [10, 20], V2 +2700 at [50, 20]", "V1", False, True)])
def test_a_printed_height_that_the_ai_was_not_shown_is_told(tmp_path, monkeypatch, then, now, height, spaces, whole):
    got, f = asked_heights(tmp_path, monkeypatch, then, now)
    assert (got, bool(f.never_shown), f.nowhere) == (height, spaces, ["room_words"] if whole else [])


def test_a_question_on_the_whole_job_is_refused_written_down_and_told(tmp_path, monkeypatch):
    """Since W1.479 a run asks the AI first what the job is, in a folder outside the run: no floor's answer is meant."""
    (tmp_path / "settings.json").write_text(json.dumps({"saved": {}, "home": str(tmp_path / "home"), "first": None, "log": str(tmp_path / "calls")}))
    (tmp_path / "elsewhere").mkdir()
    monkeypatch.chdir(tmp_path / "elsewhere")
    monkeypatch.setenv("BT_REPLAY", str(tmp_path / "settings.json"))
    monkeypatch.setattr(ai.sys, "argv", ["claude", "-p", "An estimator is about to measure"])
    with pytest.raises(SystemExit, match="no AI is asked in a replay"):
        ai.main()
    call, = (json.loads(p.read_text()) for p in (tmp_path / "calls").glob("*.json"))
    assert call["floor"] == "" and call["failed"]
    a, b = (rp.Replay("P-901", v, "", 1, {"g": rp.Floor(G, [A])}, of_job=n) for v, n in (("a", 0), ("b", 2)))
    assert "- P-901: 2 questions to the AI on the whole job were not answered" in rp.report(21, "t", [("P-901", a, b, rp.compare("P-901", a, b))])


def test_the_stand_in_is_asked_its_version_and_that_is_no_question(tmp_path, monkeypatch, capsys):
    (tmp_path / "settings.json").write_text(json.dumps({"saved": {}, "home": str(tmp_path / "home"), "first": None, "log": str(tmp_path / "calls")}))
    monkeypatch.setenv("BT_REPLAY", str(tmp_path / "settings.json"))
    monkeypatch.setattr(ai.sys, "argv", ["claude", "--version"])
    ai.main()
    assert capsys.readouterr().out == "" and not (tmp_path / "calls").exists()                  # saved answers: no program of today carried them


def test_no_replay_where_the_stand_in_would_not_be_found(monkeypatch, tmp_path):
    """On Windows a script with no ending is not run: the AI itself would be asked."""
    monkeypatch.setattr(rp.sys, "platform", "win32")
    with pytest.raises(SystemExit, match="Windows"):
        rp.main(["P-901=x", "--out", str(tmp_path)])


def test_rooms_that_no_call_was_written_down_for_are_a_fault():
    floors = {"g": rp.Floor(G, [A]), "f": rp.Floor("First floor", [B]), "s": rp.Floor("Second floor", stop="the scale")}
    assert rp._unheard(floors, [{"floor": "g"}, {"floor": "f"}]) == ""
    assert rp._unheard(floors, [{"floor": "g"}]) == "1 floors have rooms, and no call to the AI was written down: who answered is not known"


def test_an_outline_that_moved_and_kept_its_size_is_a_move():
    """Both side walls of the west room stand 0.5 m further east."""
    assert [x.what for x in moved([A, B], [room("R1", 0.5, 0, 4, 5), B]) if x.result != rp.SAME] == ["2.50 m2 of its outline elsewhere"]


def test_every_line_of_a_room_counts(tmp_path):
    """Its floor stands on two lines: the first of them alone changes."""
    def listed(m2):
        line = {"item": "Floor area", "storey": G, "elements": ["R1"], "what": "Hall", "asked": []}
        (tmp_path / "list").mkdir(exist_ok=True)
        rooms = {"R1": {"storey": G, "loops": A.outline, "listed": True, "name": "Hall", "clear": True}}
        (tmp_path / "list" / "list.json").write_text(json.dumps({"rooms": rooms, "lines": [{**line, "quantity": m2}, {**line, "quantity": 5.0}]}))
        return rp._floor(G, tmp_path, "g", [], True).rooms
    assert [x.what for x in moved(listed(15.0), listed(12.0))] == ["on the list 20.00 to 17.00 m2"]


def test_a_list_that_has_its_questions_as_data_besides_has_not_moved(tmp_path):
    """Lists have the key `doubts` since W1.551: held against one made before, nothing moves by it."""
    def listed(**more):
        (tmp_path / "list").mkdir(exist_ok=True)
        line = {"item": "Floor area", "storey": G, "elements": ["R1"], "what": "Hall", "asked": ["side"], "quantity": 20.0}
        rooms = {"R1": {"storey": G, "loops": A.outline, "listed": True, "name": "Hall", "clear": True}}
        (tmp_path / "list" / "list.json").write_text(json.dumps({"rooms": rooms, "lines": [line], "not_measured": [], **more}))
        return rp._floor(G, tmp_path, "g", [], True), rp.told_of_house(tmp_path)
    assert listed() == listed(doubts=[{"kind": "side", "storey": G, "names": ["R1"], "whole_storey": False, "at": None, "m2": None, "settled": False}])


def test_a_room_that_leaves_the_total_or_comes_into_it_has_moved(tmp_path):
    """The same room, name and m2, on a line that is now listed apart, so in no total."""
    def listed(*apart):
        (tmp_path / "list").mkdir(exist_ok=True)
        line = {"storey": G, "elements": ["R1"], "what": "Hall", "asked": [], "quantity": 20.0}
        lines = [{**line, "item": item, "apart": item in apart} for item in ("Floor area", "Ceiling area")]
        rooms = {"R1": {"storey": G, "loops": A.outline, "listed": True, "name": "Hall", "clear": True}}
        (tmp_path / "list" / "list.json").write_text(json.dumps({"rooms": rooms, "lines": lines}))
        return rp._floor(G, tmp_path, "g", [], True).rooms
    both, none = listed("Floor area", "Ceiling area"), listed()
    out, = moved(none, both)
    assert (out.result, out.what, out.m2_before, out.m2_after) == (rp.MOVED, "its floor in no total now; its ceiling in no total now", 20, 0)
    back, = moved(both, none)
    assert (back.what, back.m2_before, back.m2_after) == ("its floor in the total now; its ceiling in the total now", 0, 20)
    assert [x.what for x in moved(none, listed("Ceiling area"))] == ["its ceiling in no total now"] and [x.result for x in moved(both, both)] == [rp.SAME]


def test_two_floors_whose_readings_share_a_folder_stop_the_replay(tmp_path):
    """One of them would be compared, and nothing said of the other."""
    (tmp_path / "gate1").mkdir()
    floors = [{"name": n, "file": "a.pdf", "page": 1} for n in ("12 Zanzibar Rd", "12 Zanzibar-Rd")]
    (tmp_path / "gate1" / "answer.json").write_text(json.dumps({"floors": floors}))
    with pytest.raises(SystemExit, match="floor 1 and floor 2") as e:
        rp.job("P-901", tmp_path, {}, tmp_path / "in")
    assert "Zanzibar" not in str(e.value)


@pytest.mark.parametrize("folder", ["ai", "bim", "proto", "takeoff"])
def test_a_change_that_is_not_committed_stops_the_replay_of_its_commit(monkeypatch, tmp_path, folder):
    def git(*words):
        cmd = ["git", "-c", "user.name=a", "-c", "user.email=a@b", *words]
        return subprocess.run(cmd, cwd=tmp_path, check=True, capture_output=True, text=True).stdout.strip()
    git("init", "-q")
    (tmp_path / "bim").mkdir()
    (tmp_path / "bim" / "a.py").write_text("1")
    git("add", "."), git("commit", "-qm", "a")
    monkeypatch.setattr(rp, "ROOT", tmp_path)
    head = git("rev-parse", "HEAD")
    rp._all_committed(head)
    (tmp_path / folder).mkdir(exist_ok=True)
    (tmp_path / folder / "b.py").write_text("2")
    with pytest.raises(SystemExit, match="not committed"):
        rp._all_committed(head)
    rp._all_committed("0" * 40), rp._all_committed(str(tmp_path))                               # another commit; or a folder, played as it stands


@replays
@pytest.mark.parametrize("name, ended", [("a:b", False), ("plain", True)])
def test_a_stand_in_that_would_not_be_run_stops_the_replay(tmp_path, name, ended):
    """The next `claude` on the PATH would be: a folder with a colon in it is two folders there, and a script whose Python is gone is passed over."""
    (tmp_path / name).mkdir()
    env = {}
    if not ended:
        with pytest.raises(SystemExit, match="the AI itself would be asked"):
            rp._stand_in(tmp_path / name, {}, ROOT)
        return
    env = rp._stand_in(tmp_path / name, {}, ROOT)
    assert shutil.which("claude", path=env["PATH"]) == str(tmp_path / name / "bin" / "claude")
    (tmp_path / "gone").mkdir()
    with pytest.MonkeyPatch.context() as m, pytest.raises(SystemExit, match="the AI itself would be asked"):
        m.setattr(rp.sys, "executable", "/no/python")
        rp._stand_in(tmp_path / "gone", {}, ROOT)


@replays
def test_the_stand_in_stands_on_its_own_code_whatever_tree_a_step_puts_first(tmp_path, monkeypatch):
    """A step starts `claude` with the tree under test on its path. Its geometry may be the very thing that is changed there."""
    (tmp_path / "tree" / "bim" / "bimmodel").mkdir(parents=True)
    for f in ("bim/__init__.py", "bim/bimmodel/__init__.py", "bim/bimmodel/geometry.py"):
        (tmp_path / "tree" / f).write_text("")
    (tmp_path / "work").mkdir()
    env = rp._stand_in(tmp_path / "work", {}, tmp_path / "tree")
    assert env["PYTHONPATH"] == str(tmp_path / "tree")
    at = tmp_path / "work" / "bin" / "claude"
    at.write_text(at.read_text().replace("sys.path.insert(0, ", "sys.path.append("))           # and were it not first, it says so
    said = subprocess.run([str(at), "--who"], env=env, capture_output=True, text=True, check=False).stdout.strip()
    assert said != ai.WHO, said


@pytest.mark.parametrize("git", ["file", "folder"])
def test_rows_in_any_checkout_are_refused(tmp_path, monkeypatch, git):
    """Also in another one than the tool runs from: a worktree has a file .git, a clone a folder."""
    monkeypatch.setattr(rp.sys, "platform", "linux")
    at = tmp_path / "clone"
    at.mkdir()
    (at / ".git").mkdir() if git == "folder" else (at / ".git").write_text("gitdir: x")
    for out in (at, at / "deep" / "rows"):
        with pytest.raises(SystemExit, match="outside this repo"):
            rp.main(["P-901=x", "--out", str(out)])


# ---- the whole way, on a drawn house ------------------------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def saved(tmp_path_factory) -> Path:
    """One drawn floor, read once: its west room is labelled a room, the east one a stair, so that a label on the wrong one shows."""
    if sys.platform == "win32":
        pytest.skip(WINDOWS)
    pytest.importorskip("pymupdf")
    pytest.importorskip("openpyxl")
    from tests.run_house import Job
    home = tmp_path_factory.mktemp("made")
    job = Job(home, **{G: {"stair": True}})
    said = json.loads((job.ai / "said.json").read_text())
    (job.ai / "said.json").write_text(json.dumps({**said, "stairs": {G: ["RG2"]}}))
    job.sheets()
    job.go()
    job.yes()
    job.go("--no-answer")
    assert (job.run / "list" / "list.json").exists(), job.said
    return job.run


def hatch(pdf: Path) -> None:
    """The wall between the rooms, 0.1 m thick, drawn as an outline filled with hatching from the door to its end, and plaster 2 cm off each face."""
    import pymupdf

    from tests import run_house as h

    def at(x, y):
        return (h.AT[0] + x * 20) * h.PT, (h.AT[1] - y * 20) * h.PT
    page = (of := pymupdf.open(pdf))[0]
    low, high = h.HOLE[1], h.D
    for off in (0, 0.02):
        a, b = h.P - off, h.P + 0.1 + off
        page.draw_polyline([at(a, low), at(b, low), at(b, high), at(a, high), at(a, low)], width=0.3, closePath=True)
    for n in range(int((high - low - 0.1) / 0.05) + 1):
        page.draw_line(at(h.P, low + 0.05 * n), at(h.P + 0.1, low + 0.05 * n + 0.1), width=0.1)
    of.saveIncr()


@replays
@pytest.mark.parametrize("other_numbers", [False, True])
def test_a_hatched_wall_that_code_finds_twice_leaves_its_rooms_comparable(tmp_path, capsys, other_numbers):
    """The same code twice, or code that numbers its strips the other way round: 0 moved, 0 not comparable. Two finders see the wall, so two or three
    strips stand within 5 cm; the AI said of the one that has its two lines that it is a wall, and of all the others that they are none."""
    pytest.importorskip("pymupdf")
    pytest.importorskip("openpyxl")
    from tests.run_house import Job
    job = Job(tmp_path)
    hatch(tmp_path / "in" / "ground.pdf")
    said = json.loads((job.ai / "said.json").read_text())
    said["trace"][G]["H"] = {f"H{n}": "inside wall" if n == 9 else "not a wall" for n in range(1, 11)}
    (job.ai / "said.json").write_text(json.dumps(said))
    job.sheets()
    job.go()
    job.yes()
    job.go("--no-answer")
    found = json.loads(next(job.run.glob("floors/*/*/run/found.json")).read_text())
    walls = [{"points": [[x / 20, -y / 20] for f in ("face_a", "face_b") for x, y in s[f]]} for s in found["strips"]]
    assert len(walls) == 10 and [i for i, x in enumerate(walls) if ai.alike(x, walls[8])] == [0, 1, 8]          # the case is there: H9 has two twins
    turned = "at = Path(args[-1]) / 'found.json'; got = read(at); got['strips'] = [{**s, 'id': f'H{n}'} for n, s in enumerate(got['strips'][::-1], 1)]; write(at, got)"
    new = code(tmp_path / "planted", ("find", "after", turned)) if other_numbers else ROOT
    ended = rp.main([f"P-901={job.run}", "--out", str(tmp_path / "out"), "--new", str(new), "--against", str(ROOT), "--baseline", str(ROOT)])
    said = capsys.readouterr().out
    ids = [[s["finder_id"] for s in json.loads(next((tmp_path / "out" / "P-901").glob(f"{who} */run/floors/*/*/run/found.json")).read_text())["strips"]]
           for who in ("was", "new")]
    assert ids[1] == (ids[0][::-1] if other_numbers else ids[0]) != []                         # each version read the sheet by its own code
    assert ended == 0 and "not comparable:" not in said and "No room moved." in said, said


def code(to: Path, *plants: tuple[str, str, str]) -> Path:
    """A copy of the code with something planted in what its steps write (`tests/planted.py`)."""
    for part in ("ai", "bim", "proto", "takeoff"):
        shutil.copytree(ROOT / part, to / part, ignore=shutil.ignore_patterns("__pycache__"))
    plant(to, list(plants))
    return to


@pytest.fixture(scope="module")
def out(tmp_path_factory) -> Path:
    """Where the replays are kept: our own code is played once for every test here."""
    return tmp_path_factory.mktemp("out")


PLAYED = {}


def run(saved, out, tmp_path, capsys, *plants):
    """The planted code against ours: what is printed of that comparison, and how it ends. Ours is the same in every test here, so these tests play it once."""
    new, once = code(tmp_path / "planted", *plants) if plants else ROOT, rp._once

    def ours_once(house, run, code, version, role, to):
        if role not in PLAYED and role != "new":
            PLAYED[role] = once(house, run, code, version, role, out)
        if role == "first":
            (to / house / "first").mkdir(parents=True)
            shutil.copy(out / house / "first" / "calls.json", to / house / "first")
        return once(house, run, code, version, role, to) if role == "new" else PLAYED[role]
    with pytest.MonkeyPatch.context() as m:
        m.setattr(rp, "_once", ours_once)
        ended = rp.main([f"P-901={saved}", "--out", str(tmp_path / "rows"), "--new", str(new), "--against", str(ROOT), "--baseline", str(ROOT)])
    return ended, capsys.readouterr().out.split("**")[2]


def test_the_same_code_twice_moves_nothing(saved, out, tmp_path, capsys):
    before = {p: p.read_bytes() for p in saved.rglob("*") if p.is_file()}
    ended, said = run(saved, out, tmp_path, capsys)
    assert ended == 0 and "No room moved." in said and "not comparable" not in said.lower().replace("not comparable |", "")
    assert "| outside walls | 1 | 1 | 0 | 0 |" in said and "| inside doors | 1 | 1 | 0 | 0 |" in said and "| doubts on totals | 2 | 2 (1 with none on either side) | 0 | 0 |" in said and "| not measured | 2 | 2 (1 with none on either side) | 0 | 0 |" in said and "Of these nothing moved." in said, said
    assert {p: p.read_bytes() for p in saved.rglob("*") if p.is_file()} == before              # the saved run is only read


BROKEN = 'raise SystemExit("broken on purpose")'
# every wall 1% further along the sheet: the door no longer stands in one, and is looked at alone
LARGER = "build", "after", """
def wider(x):
    if isinstance(x, list) and len(x) == 2 and all(isinstance(v, (int, float)) for v in x):
        return [x[0] * 1.01, x[1]]
    return [wider(v) for v in x] if isinstance(x, list) else {k: wider(v) for k, v in x.items()} if isinstance(x, dict) else x
globals()["wider"] = wider
got = read(Path(args[-1]) / "answers.json")
got["walls"] = wider(got["walls"])
write(Path(args[-1]) / "answers.json", got)
"""


@pytest.mark.parametrize("fault, says", [
    (LARGER, r"the AI was called there \(near\)"), (("find", "after", BROKEN), "stops at 01 find after"), (("build", "before", BROKEN), "stops at 04 build after")])
def test_a_fault_in_the_steps_is_caught(saved, out, tmp_path, capsys, fault, says):
    ended, said = run(saved, out, tmp_path, capsys, fault)
    assert ended == 1 and re.search(says, said), said


def test_faults_in_the_list_are_caught_each_by_its_name(saved, out, tmp_path, capsys):
    """Put in as the last thing the run does with its list: another size, another name, a warning taken off, a room invented, and one gone."""
    fault = """
got = read(args[0])
(west, _), (east, _) = sorted(got["rooms"].items(), key=lambda x: x[1]["loops"][0][0][0])
got["rooms"][west] |= {"name": "Zanzibar", "clear": True}
[x["asked"].clear() for x in got["lines"]]
next(x for x in got["lines"] if x["item"] == "Floor area" and x["elements"] == [west])["quantity"] -= 0.3
got["rooms"]["R9"] = {**got["rooms"].pop(east), "loops": [[[50, 0], [54, 0], [54, 5], [50, 5]]]}
write(args[0], got)
"""
    ended, said = run(saved, out, tmp_path, capsys, (LIST, "after", fault))
    assert ended == 1 and "on the list 30.00 to 29.70 m2; another name" in said and "a warning less: stair_in" in said and "moved: gone" in said and "moved: new" in said, said
    assert "Zanzibar" not in said


@pytest.mark.parametrize("fault, says", [
    ('[x.update(quantity=x["quantity"] + 0.06) for x in got["lines"] if "round the outside" in x["item"]]', r"\| moved: round the outside 30\.40 to 30\.46 m \|"),
    ('got["lines"] = [x for x in got["lines"] if "round the outside" not in x["item"]]', r"\| 29\.20 m, closed, 30\.40 m round \| 29\.20 m, open \| moved: open now \|"),
    ('[x.update(quantity=x["quantity"] - 3.0) for x in got["lines"] if x["item"].startswith("Outside wall, length along")]', r"moved: held 29\.20 to 26\.20 m"),
    ('got["lines"] = [x for x in got["lines"] if x["item"] != "Inside door"]', r"\| inside doors \| 1 \| 0 \| moved: 1 less \|"),
    ('[x.update(item="Outer wall") for x in got["lines"] if x["item"].startswith("Outside wall")]', r"not comparable: a version holds outside walls, and its list has no line of a name we know")])
def test_what_moves_round_the_house_or_among_its_doors_is_named_though_every_room_is_the_same(saved, out, tmp_path, capsys, fault, says):
    ended, said = run(saved, out, tmp_path, capsys, (LIST, "after", f"got = read(args[0])\n{fault}\nwrite(args[0], got)"))
    assert ended == 1 and "No room moved." in said and re.search(says, said), said


def test_spaces_numbered_the_other_way_round_are_the_same_rooms(saved, out, tmp_path, capsys):
    """The label "stair" was given to RG2. By its number alone it would now go to the other room."""
    turn = """
at = Path(args[-1])
if (at / "gaps.json").exists():
    gaps, words = read(at / "gaps.json"), read(at / "words.json") if (at / "words.json").exists() else {"RG": {}}
    other = {f"RG{n}": f"RG{len(gaps['regions']) + 1 - n}" for n in range(1, len(gaps["regions"]) + 1)}
"""
    here = turn + "    if words['RG']: write(at / 'words.json', words | {'RG': {other[i]: x for i, x in words['RG'].items()}})\n"
    there = here + "    write(at / 'gaps.json', gaps | {'regions': [x | {'id': other[x['id']]} for x in gaps['regions']][::-1]})\n"
    ended, said = run(saved, out, tmp_path, capsys, ("build", "before", here), ("build", "after", there))
    assert ended == 0 and "No room moved." in said, said


def test_a_thing_the_ai_was_never_shown_makes_its_room_not_comparable_and_loses_none(saved, out, tmp_path, capsys):
    """New code asks about one text more, in the west room."""
    more = """
import pymupdf
cfg = read(args[0])
(pdf := pymupdf.open(cfg["plan"]))[0].insert_text((300, 420), "Zanzibar", fontsize=8, overlay=False)
at = Path(args[1])
pdf.save(at / "more.pdf")
write(at / "more.json", cfg | {"plan": str(at / "more.pdf")})
args = [str(at / "more.json"), *args[1:]]
"""
    less = """
at = Path(args[1]) / "names.json"                             # the next step counts the sheet's texts itself
write(at, [x | {"id": f"T{n}"} for n, x in enumerate((x for x in read(at) if x["text"] != "Zanzibar"), 1)])
"""
    ended, said = run(saved, out, tmp_path, capsys, ("label names", "before", more), ("label names", "after", less))
    table = said.split("What |")[1]
    assert ended == 1 and "R1 | R1 | 30.00 | 30.00 | not comparable: the AI was never shown a thing beside it" in table and not re.search(r"gone|: new|; new|split|joined", table), said


def test_a_scale_that_code_can_no_longer_read_stops_the_floor_and_is_not_handed_over(saved, out, tmp_path, capsys):
    """Nobody gave this floor a scale: the saved run read 1:50 off the sheet."""
    ended, said = run(saved, out, tmp_path, capsys, (SCALE, "after", "how = 'Nothing on the sheet says it.'"))
    assert ended == 1 and "stops at the scale after" in said and said.count("moved: gone") == 3, said


def test_a_scale_that_a_person_gave_goes_with_the_floor(tmp_path):
    (tmp_path / "gate1").mkdir()
    (tmp_path / "gate1" / "answer.json").write_text(json.dumps({"floors": [{"name": n, "file": "a.pdf", "page": 1, **x} for n, x in ((G, {}), ("First floor", {"scale": 100}), ("Second floor", {}))]}))
    at = {}
    for s, kept in (("ground-floor", {}), ("first-floor", {}), ("second-floor", {"scale": 98.7, "scale_sure": True})):          # the last was told at gate 2
        at[s] = tmp_path / "floors" / s / "k"
        at[s].mkdir(parents=True)
        (at[s] / "plan.pdf").write_bytes(b"")
        (at[s] / "config.json").write_text(json.dumps(kept))
        (at[s] / "steps.json").write_text('{"scale": 50}')
    got = [(f.get("scale"), f.get("sure")) for f in rp.job("P-901", tmp_path, at, tmp_path / "in")["floors"]]
    assert got == [(None, None), (100, False), (98.7, True)]


def test_another_question_to_the_ai_is_never_green(saved, out, tmp_path, capsys):
    ended, said = run(saved, out, tmp_path, capsys, ("label rooms", "question", "if 'Spaces: ' in said: said = said.replace('Spaces: ', 'Look twice. Spaces: ')"))
    assert ended == 1 and "another question to the AI: room_words" in said and "| 0 | 0 | " in said, said


def test_a_call_that_was_never_made_fails_the_replay_and_its_step_is_named(saved, out, tmp_path, capsys):
    ended, said = run(saved, out, tmp_path, capsys, ("label rooms", "question", "if 'Spaces: ' in said: ask('Is this a house?')"))
    assert ended == 1 and re.search(r"stops at 07 label after; the AI was called there", said) and "not comparable: the AI was called" in said, said


# ---- what may be printed ------------------------------------------------------------------------------------------------------------------------------

def test_what_is_printed_holds_no_place_no_name_and_no_address(saved, out, tmp_path, capsys):
    ended, said = run(saved, out, tmp_path, capsys, LARGER)
    rows = json.loads(next((tmp_path / "rows" / "P-901").glob("was */rows.json")).read_text())["floors"]["ground-floor"]["rooms"]
    assert ended == 1 and rows and all(len(r["name"]) == 12 for r in rows)
    said = said.replace("Kitchen, bathroom and other fittings; built-in cupboards", "")          # our own words for a kind of work, not the room's name
    for word in ("Kitchen", "Study", "P-101", str(saved), "4.0,", "-10.0", "[["):
        assert word not in said, (word, said)


def test_a_thing_never_shown_that_stands_nowhere_marks_the_whole_floor(tmp_path):
    """One door with no wall more than the AI saw: its picture says what it is, and no file says where."""
    call = {"floor": "g", "call": "run/doors/near", "failed": "", "items": {"S1": {"points": [], "words": "a"}, "S2": {"points": [], "words": "b"}}, "never_shown": ["S2"]}
    f = rp._floor(G, tmp_path, "g", [call], True)
    assert f.nowhere == ["near"] and f.never_shown == []
    assert "nobody knows where: near" in "\n".join(rp.report(21, "t", [("P-901", *(rp.Replay("P-901", v, "", 1, {"g": f}) for v in "ab"), [])]))


def gate2(tmp_path, folder, key, name, **what):
    at = tmp_path / folder / "gate2" / f"ground-floor-{key}"
    at.mkdir(parents=True, exist_ok=True)
    (at / name).write_text(json.dumps(what))


def said_at_gate2(tmp_path, **more):
    """The run now asks about one space as it was, and one that is larger. The listed reading is k1. What the replay answers, and how much of it is lost."""
    gate2(tmp_path, "now", "k9", "question.json", floor=G, scale=50, spaces=[{"space": "3.00 m2 at 1, 2"}, {"space": "9.50 m2 at 7, 7"}], **more)
    lost = rp._gate2(tmp_path / "saved", tmp_path / "now", {"ground-floor": Path("floors/ground-floor/k1")})
    return json.loads((tmp_path / "now" / "gate2" / "ground-floor-k9" / "answer.json").read_text()), lost


SPACES = {"3.00 m2 at 1, 2": {"floor": "all"}, "9.00 m2 at 7, 7": {"floor": "none"}}
TIMED = {"shown": "a", "answered": "b", "pauses": []}


def test_what_a_person_said_of_a_space_goes_with_it_or_is_told_to_be_lost(tmp_path):
    gate2(tmp_path, "saved", "k1", "question.json", floor=G)
    gate2(tmp_path, "saved", "k1", "answer.json", says="yes", spaces=SPACES, **TIMED)
    assert said_at_gate2(tmp_path) == ({"says": "yes", **TIMED, "spaces": {"3.00 m2 at 1, 2": {"floor": "all"}}}, {G: 1})


@pytest.mark.parametrize("older", [{"says": "another scale", "scale": 100}, {"says": "leave it out"}, {"says": "outline wrong", "where": "west"}])
@pytest.mark.parametrize("key", ["k0", "k2"])
def test_of_two_answers_on_a_floor_the_one_on_the_listed_reading_counts(tmp_path, older, key):
    """The other one sorts before it, or after it."""
    for k, what in (("k1", {"says": "yes", "spaces": SPACES}), (key, older)):
        gate2(tmp_path, "saved", k, "question.json", floor=G)
        gate2(tmp_path, "saved", k, "answer.json", **what, **TIMED)
    got, lost = said_at_gate2(tmp_path)
    assert got["says"] == "yes" and got["spaces"] == {"3.00 m2 at 1, 2": {"floor": "all"}} and lost == {G: 1}


@pytest.mark.parametrize("knows", [True, False])
def test_a_floor_said_to_be_nearly_right_stays_so_where_the_version_played_knows_the_word(tmp_path, knows):
    gate2(tmp_path, "saved", "k1", "question.json", floor=G)
    gate2(tmp_path, "saved", "k1", "answer.json", says="nearly", where="a corner", spaces=SPACES, **TIMED)
    got, lost = said_at_gate2(tmp_path, says=["yes", *["nearly"] * knows])
    its = {"says": "nearly", "where": "a corner"} if knows else {"says": "yes"}
    assert (got, lost) == ({**its, **TIMED, "spaces": {"3.00 m2 at 1, 2": {"floor": "all"}}}, {G: 1})


def test_spaces_told_of_another_reading_alone_are_lost_and_told(tmp_path):
    gate2(tmp_path, "saved", "k2", "question.json", floor=G)
    gate2(tmp_path, "saved", "k2", "answer.json", says="yes", spaces=SPACES, **TIMED)
    got, lost = said_at_gate2(tmp_path)
    assert "spaces" not in got and lost == {G: 2}


def test_a_missing_sheet_is_told_without_the_name_a_person_gave_the_floor(tmp_path):
    name = "12 Zanzibar Road"
    (tmp_path / "gate1").mkdir()
    (tmp_path / "gate1" / "answer.json").write_text(json.dumps({"floors": [{"name": name, "file": "a.pdf", "page": 1, "schedules": [{"file": "s.pdf", "page": 1}]}]}))
    at = tmp_path / "floors" / rp.slug(name) / "k"
    at.mkdir(parents=True)
    (at / "plan.pdf").write_bytes(b"")
    with pytest.raises(SystemExit) as e:
        rp.job("P-901", tmp_path, {rp.slug(name): at}, tmp_path / "in")
    assert str(e.value) == "P-901, floor 1: the saved run holds no schedules 1.pdf, and its reading used it"


def test_a_floor_named_by_a_person_is_printed_by_its_number_unless_the_name_is_plain():
    assert (rp.shown("First floor", 2), rp.shown("12 Zanzibar Road", 2), rp.shown("Lower ground", 1)) == ("First floor", "floor 2", "Lower ground")


@pytest.mark.parametrize("args, why", [
    (["P-901=x", "--out", str(ROOT / "rows")], "outside this repo"),
    (["12 Zanzibar Road=x", "--out", "/tmp/rows"], "no id like P-014")])
def test_rows_in_the_repo_and_a_house_called_by_its_address_are_refused(monkeypatch, args, why):
    monkeypatch.setattr(rp.sys, "platform", "linux")
    with pytest.raises(SystemExit, match=why):
        rp.main(args)


def test_answers_given_to_other_code_prove_nothing(saved, out, tmp_path, capsys):
    """The saved run's own numbers stand elsewhere than this version puts them."""
    other = tmp_path / "other"
    shutil.copytree(saved, other)
    for f in other.glob("floors/*/*/run/words.json"):
        got = json.loads(f.read_text())
        got["RG"]["RG1"]["at"], got["RG"]["RG2"]["at"] = got["RG"]["RG2"]["at"], got["RG"]["RG1"]["at"]
        f.write_text(json.dumps(got))
    ended = rp.main([f"P-901={other}", "--out", str(tmp_path / "o"), "--new", str(ROOT), "--against", str(ROOT), "--baseline", str(ROOT)])
    said = capsys.readouterr().out
    assert ended == 1 and "the answers were not given to" in said and "No room moved" not in said and "No house was compared." in said


@pytest.mark.parametrize("broken", ["before", "after"])
def test_a_house_that_was_not_compared_shows_its_fault_and_none_of_its_rooms(broken):
    """P-901 broke off on one side; in P-902 a room is truly gone."""
    room = rp.Room("R1", [[[0, 0], [4, 0], [4, 5], [0, 5]]], 20.0, 20.0, 20.0, True, "a" * 12, True, [])

    def side(house, rooms, fault=""):
        return rp.Replay(house, "v", "", 1, {"g": rp.Floor(G, rooms, stop="04 build" if fault else "")}, fault)
    off = [side("P-901", [], "the run itself broke off"), side("P-901", [room])]
    both = ("P-901", *(off if broken == "before" else off[::-1])), ("P-902", side("P-902", [room]), side("P-902", []))
    rows = [(h, a, b, rp.compare(h, a, b)) for h, a, b in both]
    said = rp.report(21, "t", rows)
    assert [x for x in said if "P-901" in x] == ["| P-901 | the run itself broke off | | | | | | | |"]
    assert said[0].startswith("1 of 21 ") and sum("P-902" in x and "moved: gone" in x for x in said) == 1
    alone = rp.report(21, "t", rows[:1])
    assert "No house was compared." in alone and "No room moved." not in alone


def test_a_house_whose_every_floor_stops_is_not_counted_as_compared():
    """P-020 and P-022 are such: no scale, so no rooms, before and after. Where each stops is told all the same."""
    a, b = (rp.Replay("P-901", v, "", 1, {"g": rp.Floor(G, stop="the scale")}) for v in "ab")
    said = rp.report(21, "t", [("P-901", a, b, rp.compare("P-901", a, b))])
    assert said[0].startswith("0 of 21 ") and "| P-901 | stopped, no room compared | | | | | | | |" in said
    assert "No house was compared." in said and "No room moved." not in said
    assert "- P-901, Ground floor: stops at the scale before" in said and "- P-901, Ground floor: stops at the scale after" in said


@pytest.mark.parametrize("look", ["look_1", "look_2"])
def test_a_floor_whose_answers_do_not_fit_their_own_code_says_so(saved, tmp_path, capsys, look):
    """One id of a saved stair answer is another one: the first look, or the last one of all, after which nothing is missing."""
    other = tmp_path / "other"
    shutil.copytree(saved, other)
    f = max(other.glob(f"floors/*/*/stairs/P*/{look}/said_raw.json"))
    whole = json.loads(f.read_text())
    said = json.loads(whole["result"])
    said["L"]["L99"] = said["L"].pop(min(said["L"]))
    f.write_text(json.dumps({**whole, "result": json.dumps(said)}))
    ended = rp.main([f"P-901={other}", "--out", str(tmp_path / "o"), "--new", str(ROOT), "--against", str(ROOT), "--baseline", str(ROOT)])
    table = capsys.readouterr().out
    assert ended == 1 and "not comparable: a call failed in the version its answers were given to (said)" in table, table


def test_an_earlier_run_is_never_taken_from_and_never_deleted(tmp_path, monkeypatch, capsys):
    """Another house beside the first is no trouble, and what is done is taken up (tests/test_replay_parts.py). A folder that does not say what it holds stops the command before
    it plays or writes anything."""
    played = []

    def play(house, run, code, version, first, work):
        played.append(work)
        work.mkdir(parents=True)
        return rp.Replay(house, version, "", 1, {})
    monkeypatch.setattr(rp, "replay", play)
    monkeypatch.setattr(rp, "unlike_saved", lambda *a: [])
    monkeypatch.setattr(rp.sys, "platform", "linux")
    out = tmp_path / "o"

    def ask(*houses, more=()):
        return rp.main([*(f"{h}=x" for h in houses), "--out", str(out), "--new", str(ROOT), "--against", str(ROOT), "--baseline", str(ROOT), *more])
    ask("P-901")
    def files():
        return {p: p.read_bytes() for p in (out / "P-901").rglob("*") if p.is_file()}
    kept = files()
    assert len(played) == 3 and len(kept) == 6                # of each play its rows and its mark
    ask("P-902", "P-901")
    assert len(played) == 6 and files() == kept and (out / "P-902").exists()
    (out / "play.json").rename(tmp_path / "play.json")        # as a folder of before W1.557
    with pytest.raises(SystemExit, match="P-901 is there already.*Nothing was changed. Give a new folder"):
        ask("P-903", "P-901")
    assert len(played) == 6 and files() == kept and not (out / "P-903").exists() and not (out / "play.json").exists()
    with pytest.raises(SystemExit):
        ask("P-903", more=["--keep"])


@replays
def test_a_folder_that_is_there_is_not_played_into(tmp_path):
    """As two versions given as folders of one name would be: the second would take the place of the first."""
    (tmp_path / "work").mkdir()
    (tmp_path / "work" / "rows.json").write_text("kept")
    with pytest.raises(FileExistsError):
        rp.replay("P-901", tmp_path, ROOT, "v", None, tmp_path / "work")
    assert (tmp_path / "work" / "rows.json").read_text() == "kept"
