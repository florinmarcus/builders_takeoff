"""A replay broken off and started again, and one shared by two machines (W1.557; architecture/design/evals.md, "Replay"). The plays are made up here; one test plays a drawn house."""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from evals import replay as rp
from evals import replay_outside as outer
from evals import replay_parts as parts
from tests.test_replay import ROOT, replays, saved  # noqa: F401

SQUARE = [[[0.0, 0.0], [4.0, 0.0], [4.0, 3.0], [0.0, 3.0]]]


class Plays:
    """Stands in place of `replay`: each play is counted, and makes rooms that differ by house and version. `stops`: the play that the machine is restarted in."""

    def __init__(self, monkeypatch, wider=0.0):
        self.made, self.stops, self.fault, self.wider = [], None, "", wider
        monkeypatch.setattr(rp, "replay", self.play)
        monkeypatch.setattr(rp, "unlike_saved", lambda *a: [])
        monkeypatch.setattr(rp.sys, "platform", "linux")

    def play(self, house, run, code, version, first, work):
        self.made.append(f"{house} {work.name}")
        work.mkdir(parents=True)
        (work / "calls.json").write_text("{}")
        if self.stops and f"{house} {work.name}".startswith(self.stops):
            raise KeyboardInterrupt
        m2 = 12.0 + self.wider * (work.name.startswith("new") and house == "P-902")
        room = rp.Room("R1", SQUARE, m2, m2, None, True, "a", True, ["ceiling"])
        floor = rp.Floor("Ground floor", [room], outside=outer.Outside(14.0, 15.0, doors={"inside doors": 1}, spoken=True), told=outer.Told({"Floor area": ["space: in doubt"]}, {"stairs": ["1"]}))
        return rp.Replay(house, version, "", 1, {"ground-floor": floor}, self.fault, whole_house=outer.Told({"Floor area": []}))


def houses(at: Path, *names: str) -> dict[str, Path]:
    """Saved runs, as far as the mark looks at them."""
    out = {}
    for h in names:
        for part, text in (("gate1/answer.json", "{}"), ("floors/ground-floor/1/run/trace_raw.json", f'"{h}"'), ("floors/ground-floor/1/plan.pdf", "sheet")):
            (p := at / "saved" / h / part).parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
        out[h] = at / "saved" / h
    return out


def ask(runs, out, *more):
    return rp.main([*(f"{h}={p}" for h, p in runs.items()), "--out", str(out), "--at-once", "1", "--new", str(ROOT), "--against", str(ROOT), "--baseline", str(ROOT), *more])


def page(capsys):
    """What is printed, its column of seconds taken out."""
    return re.sub(r"(\| P-9\d\d \|.*\|) \d+ \|", r"\1", capsys.readouterr().out)


@pytest.mark.parametrize("stops", ["P-901 first", "P-901 was", "P-902 first", "P-902 new"])
def test_one_broken_off_goes_on_and_gives_the_page_of_one_never_broken_off(tmp_path, monkeypatch, capsys, stops):
    runs, plays = houses(tmp_path, "P-901", "P-902"), Plays(monkeypatch, wider=1.0)
    ended = ask(runs, tmp_path / "whole")
    whole = page(capsys)
    assert ended == 1 and "on the list 12.00 to 13.00 m2" in whole and len(plays.made) == 6
    plays.made, plays.stops = [], stops
    with pytest.raises(KeyboardInterrupt):
        ask(runs, tmp_path / "out")
    capsys.readouterr()
    before, plays.stops = len(plays.made), None
    assert ask(runs, tmp_path / "out") == 1 and page(capsys) == whole
    assert len(plays.made) == 7 and plays.made[before].startswith(stops)           # the six, and the one that was broken off once more
    assert len(list((tmp_path / "out" / "broken").iterdir())) == 1
    assert ask(runs, tmp_path / "out") == 1 and page(capsys) == whole and len(plays.made) == 7             # all done: the page alone


def test_it_says_how_long_each_house_took_and_how_many_are_done(tmp_path, monkeypatch, capsys):
    Plays(monkeypatch)
    ask(houses(tmp_path, "P-901", "P-902"), tmp_path / "out")
    said = capsys.readouterr().err
    assert re.search(r"P-901: done in \d+ s, 1 of 2 houses", said) and re.search(r"P-902: done in \d+ s, 2 of 2 houses", said)


@pytest.mark.parametrize("what", ["answer", "sheet", "what a person said", "rows", "no mark", "tool", "library", "version"])
def test_what_was_played_from_something_else_is_never_taken_up(tmp_path, monkeypatch, capsys, what):
    runs, plays, out = houses(tmp_path, "P-901"), Plays(monkeypatch), tmp_path / "out"
    ask(runs, out)
    plays.made = []
    first = out / "P-901" / "first"
    if what == "answer":
        (runs["P-901"] / "floors/ground-floor/1/run/trace_raw.json").write_text('"another"')
    elif what == "sheet":
        (runs["P-901"] / "floors/ground-floor/1/plan.pdf").write_text("another")
    elif what == "what a person said":
        (runs["P-901"] / "gate1/answer.json").write_text('{"floors": []}')
    elif what == "rows":
        (first / "rows.json").write_text((first / "rows.json").read_text()[:-40])
    elif what == "no mark":
        (first / "done.json").unlink()
    else:
        got = json.loads((out / "play.json").read_text())
        monkeypatch.setattr(parts, "made_by", lambda versions: {**got["by"], {"tool": "tool", "library": "with", "version": "versions"}[what]: "another"})
        with pytest.raises(SystemExit, match="another version.*Nothing was changed. Give a new folder"):
            ask(runs, out)
        assert plays.made == []
        return
    ask(runs, out)
    assert plays.made[0] == "P-901 first" and len(plays.made) == 3              # the others found their answers by the calls of a first play that is gone


def test_a_play_that_ended_in_a_fault_is_played_again(tmp_path, monkeypatch, capsys):
    runs, plays = houses(tmp_path, "P-901"), Plays(monkeypatch)
    plays.fault = "the run itself broke off"
    ask(runs, tmp_path / "out")
    assert "the run itself broke off" in page(capsys)
    plays.fault, plays.made = "", []
    assert ask(runs, tmp_path / "out") == 0 and len(plays.made) == 3 and "broke off" not in page(capsys)


def test_two_machines_share_one_play(tmp_path, monkeypatch, capsys):
    runs, plays = houses(tmp_path, "P-901", "P-902"), Plays(monkeypatch, wider=1.0)
    ask(runs, tmp_path / "whole")
    whole = page(capsys)
    for h in runs:
        ask({h: runs[h]}, tmp_path / h)
    capsys.readouterr()
    plays.made = []
    assert rp.main(["--parts", str(tmp_path / "P-901"), str(tmp_path / "P-902")]) == 1 and page(capsys) == whole and plays.made == []


@pytest.mark.parametrize("wrong", ["version", "not done", "two of one house", "older answers", "another first play"])
def test_parts_that_do_not_belong_together_are_refused(tmp_path, monkeypatch, capsys, wrong):
    runs, _ = houses(tmp_path, "P-901", "P-902"), Plays(monkeypatch)
    for h in runs:
        ask({h: runs[h]}, tmp_path / h)
    at = tmp_path / "P-902"
    if wrong == "version":
        got = json.loads((at / "play.json").read_text())
        (at / "play.json").write_text(json.dumps({**got, "by": {**got["by"], "versions": {**got["by"]["versions"], "new": "another"}}}))
        says = "of other versions"
    elif wrong == "not done":
        next((at / "P-902").glob("new */done.json")).unlink()
        says = "P-902 is not done"
    elif wrong == "older answers":                                                # the first play is of the new ones, the others of those before
        (runs["P-902"] / "gate1/answer.json").write_text('{"floors": []}')
        ask({"P-902": runs["P-902"]}, tmp_path / "again")
        shutil.rmtree(at / "P-902" / "first")
        shutil.copytree(tmp_path / "again" / "P-902" / "first", at / "P-902" / "first")
        says = "P-902 is not done"
    elif wrong == "another first play":
        (at / "P-902" / "first" / "calls.json").write_text('{"another": 1}')
        says = "P-902 is not done"
    else:
        at, says = tmp_path / "P-901", "P-901 is in two parts"
    with pytest.raises(SystemExit, match=says):
        rp.main(["--parts", str(tmp_path / "P-901"), str(at)])


@replays
def test_a_drawn_house_that_is_taken_up_gives_the_same_page(saved, tmp_path, capsys):  # noqa: F811
    """Read back off the disk, its rooms, walls, doors and doubts are the same as when they were played."""
    first = ask({"P-901": saved}, tmp_path / "out", "--drawn")
    was = capsys.readouterr().out
    assert ask({"P-901": saved}, tmp_path / "out", "--drawn") == first == 0 and capsys.readouterr().out == was and "No room moved." in was


def test_a_second_command_into_the_same_folder_is_refused_while_the_first_still_plays(tmp_path, monkeypatch):
    """One that went on alone after its parent was lost: its half-written play is not a broken one."""
    plays, runs = Plays(monkeypatch), houses(tmp_path, "P-901")
    with parts.alone(tmp_path / "out"):
        (half := tmp_path / "out" / "P-901" / "first").mkdir(parents=True)
        parts._save(tmp_path / "out" / parts.PLAY, {"by": parts.made_by(dict.fromkeys(("first", "baseline", "against", "new"), str(ROOT))), "names": {}, "roles": [], "houses": []})
        with pytest.raises(SystemExit, match="still playing into this folder"):
            ask(runs, tmp_path / "out")
        assert half.exists() and not plays.made
    assert ask(runs, tmp_path / "out") == 0 and plays.made                    # the first has ended


def test_to_ask_whether_a_folder_may_be_played_into_writes_nothing(tmp_path, monkeypatch):
    plays, runs = Plays(monkeypatch), houses(tmp_path, "P-901")
    assert ask(runs, tmp_path / "out", "--may-begin") == 0
    assert not (tmp_path / "out").exists() and not plays.made


def test_the_geometry_by_which_the_stand_in_finds_an_answer_is_part_of_the_tool(monkeypatch):
    here = set(parts._below(ROOT, parts.TOOL))
    assert {"bim/bimmodel/geometry.py", "evals/replay_ai.py", "evals/replay.py", "evals/replay_parts.py"} <= here


def test_what_no_longer_fits_goes_aside_before_anything_is_played(tmp_path, monkeypatch):
    """Else a replay that stops early leaves the older play of a later house, and it is kept as this one's."""
    runs, plays = houses(tmp_path, "P-901", "P-902"), Plays(monkeypatch)
    ask(runs, tmp_path / "out")
    for h in runs:
        (runs[h] / "gate1/answer.json").write_text('{"floors": []}')
    plays.stops = "P-901 first"
    with pytest.raises(KeyboardInterrupt):
        ask(runs, tmp_path / "out")
    assert sorted(p.name.split()[1] for p in (tmp_path / "out" / "broken").iterdir()) == ["P-901"] * 3 + ["P-902"] * 3


def test_two_folders_of_one_name_are_refused(tmp_path, monkeypatch):
    Plays(monkeypatch)
    for x in "ab":
        (tmp_path / x / "code").mkdir(parents=True)
    with pytest.raises(SystemExit, match="folders of the same name"):
        rp.main([f"P-901={houses(tmp_path, 'P-901')['P-901']}", "--out", str(tmp_path / "out"), "--new", str(ROOT), "--against", str(tmp_path / "a/code"), "--baseline", str(tmp_path / "b/code")])
