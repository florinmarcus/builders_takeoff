"""W1.561: each look of the AI at a floor is one file of `bim/reader/floor/`, its question and its check plain functions, tried here with no AI and no picture. Every value is made up
(design: architecture/design/model-calls.md, "To add a look"). The looks run whole: `test_ask_once_more.py`."""
import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

pymupdf = pytest.importorskip("pymupdf")          # the BIM group

from bim.reader.floor import look_gaps, look_names, look_rooms, look_walls, words
from bim.reader.floor.pictures import units
from bim.reader.job.room_names import ROOM, Text

ROOT = Path(__file__).resolve().parents[1]
K = 0.05                                          # 1:50
GAPS = [{"id": "G1", "start": [1.0, 2.0], "end": None}, {"id": "G2", "start": [1.0, 2.0], "end": [3.5, 2.0]}]
SPACES = [{"id": "RG1", "at": [1.0, 1.0], "area_m2": 9.0}, {"id": "RG2", "at": [5.0, 1.0], "area_m2": 20.0}]


def test_the_prompt_of_the_rooms_is_the_text_that_stood_in_the_code_byte_for_byte():
    """It is sent as it is with the ids right after it, so its last empty line is part of the question."""
    got = look_rooms.PROMPT.read_bytes()
    assert hashlib.sha256(got).hexdigest() == "1649647fa270ad415d1d7c384dc5616660568e873f5ee7268500f2f85f2ab9ae" and got.startswith(b"You label") and got.endswith(b"}\n\n")


def test_the_old_scripts_are_gone():
    assert not [n for n in ("label.py", "trace_walls.py") if (ROOT / "proto" / "w1232" / n).exists()]


def test_a_place_in_metres_is_told_as_the_grid_of_the_pictures_has_it():
    assert units((1.0, -2.0), K) == "(200, 400)"


def test_the_walls_are_asked_by_the_strips_found_and_one_may_be_left_out_but_none_made_up():
    strips = look_walls.to_ask({"strips": [{"id": "H1"}, {"id": "H2"}]})
    rest = {"walls": [], "piers": [], "doubts": []}
    assert strips == ["H1", "H2"] and look_walls.refused({"H": {"H1": "inside wall"}, **rest}, strips) is None
    assert look_walls.refused({"H": {"H3": "inside wall"}, **rest}, strips) == "ids unknown: H3"
    assert look_walls.refused({"H": {"H1": "a fence"}, **rest}, strips) == "a word outside the set: H1 'a fence'"
    assert look_walls.refused({"H": {}}, strips) == "no 'walls', no 'piers', no 'doubts'"


def test_each_text_is_listed_with_its_words_its_middle_and_its_style():
    texts = [("T1", Text("Café", (10, 20, 30, 24), ("Arial", 8.0, 0))), ("T2", Text('5" pipe', (50, 20, 70, 24), ("Arial", 6.0, 0))), ("T3", Text("Hall", (10, 40, 30, 44), ("Arial", 8.0, 0)))]
    assert look_names.listed(texts).splitlines() == ['- T1 "Café" at (200, 220), S1', '- T2 "5\\" pipe" at (600, 220), S2', '- T3 "Hall" at (200, 420), S1']
    assert look_names.refused({"T": dict.fromkeys(("T1", "T2", "T3"), ROOM)}, texts) is None and look_names.refused({}, texts) == "ids missing: T1, T2, T3"


def test_a_gap_is_listed_with_its_two_ends_or_nothing_ahead_and_each_needs_a_word():
    assert look_gaps.listed(GAPS, K) == "- G1: from (200, -400) to nothing ahead\n- G2: from (200, -400) to (700, -400)"
    assert look_gaps.refused({"G": {"G1": {}, "G2": {}}}, GAPS) is None and look_gaps.refused({"G": {"G1": {}}}, GAPS) == "ids missing: G2"


def test_the_spaces_and_the_printed_heights_are_listed_by_id(tmp_path):
    page = (pdf := pymupdf.open()).new_page(width=400, height=200)
    for at, text in (((100, 100), "+2400"), ((200, 50), "2700"), ((300, 150), "FCL + 2650")):          # the second has no plus: no height of a ceiling
        page.insert_text(at, text, fontsize=8)
    pdf.save(tmp_path / "ceilings.pdf")
    of = look_rooms.heights(str(tmp_path / "ceilings.pdf"))
    assert [(v["id"], v["mm"]) for v in of] == [("V1", 2400), ("V2", 2650)] and of[0]["at_percent"] == pytest.approx([28, 49], abs=2)
    assert look_rooms.listed(SPACES, [{"id": "V1", "mm": 2400, "at_percent": [28, 49]}], K) == (
        "Spaces: RG1 at (200, -200), RG2 at (1000, -200)\nHeights on ceilings.png (place in % of the sheet from its top left): V1 +2400 at [28, 49]")
    assert look_rooms.refused({"RG": {"RG1": {}, "RG2": {}, "RG3": {}}}, SPACES) == "ids unknown: RG3"


def test_what_has_not_moved_keeps_its_word_and_what_has_is_asked_again(tmp_path):
    (tmp_path / "gaps.json").write_text(json.dumps({"gaps": GAPS, "regions": SPACES}))
    (tmp_path / "words.json").write_text(json.dumps({"G": {"G1": "a", "G2": "b"}, "RG": {"RG1": "c", "RG2": "d"}}))
    gaps = [{"id": "G7", "start": [1.0, 2.04], "end": None}, {"id": "G8", "start": [1.0, 2.0], "end": [3.5, 2.06]}]          # the last one's far end is 60 mm off
    spaces = [{"id": "RG7", "at": [1.0, 1.0], "area_m2": 9.2}, {"id": "RG8", "at": [5.0, 1.04], "area_m2": 20.1}]           # 2% larger; 0.5% larger
    assert words.kept(tmp_path, gaps, "gaps") == {"G7": "a"} and words.kept(tmp_path, spaces, "regions") == {"RG8": "d"}
    assert words.kept(None, gaps, "gaps") == {}


def test_the_words_of_one_look_leave_those_of_the_other(tmp_path):
    words.put(tmp_path, {"G": {"G1": "a"}})
    words.put(tmp_path, {"RG": {"RG1": "c"}, "heights_mm": {"V1": 2400}})
    assert json.loads((tmp_path / "words.json").read_text()) == {"G": {"G1": "a"}, "RG": {"RG1": "c"}, "heights_mm": {"V1": 2400}}


def test_the_tool_that_holds_looks_side_by_side_does_not_start_on_windows(tmp_path, monkeypatch):
    """Its stand-in would not be found there, and the real AI be asked."""
    from tools import same_looks
    monkeypatch.setattr(same_looks, "os", SimpleNamespace(name="nt"))
    monkeypatch.setattr(sys, "argv", ["same_looks.py", str(tmp_path / "old"), str(tmp_path / "new"), str(tmp_path / "out")])
    with pytest.raises(SystemExit, match="Not on Windows"):
        same_looks.main()
    assert not (tmp_path / "out").exists()
