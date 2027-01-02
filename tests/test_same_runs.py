"""W1.550: what lays two runs side by side sees what it must (tools/same_runs.py). It goes out with it."""
import json
import shutil

import pytest

G = "ground-floor"


def run(at, mark="0123456789", said="1.5 m", draft=True, house="P-901"):
    for name, text in ((f"gate2/{G}-{mark}/question.json", {"text": said, "picture": f"floors/{G}/{mark}/a.png"}), (f"floors/{G}/{mark}/steps.json", {})):
        (at / house / name).parent.mkdir(parents=True, exist_ok=True)
        (at / house / name).write_text(json.dumps(text))
    if draft:
        from openpyxl import Workbook
        (at / house / "draft").mkdir()
        (book := Workbook()).active["A1"] = said
        book.save(at / house / "draft" / "x.xlsx")
    return at


@pytest.fixture
def same():
    pytest.importorskip("openpyxl")
    from tools import same_runs
    return same_runs


def test_two_runs_that_say_the_same_are_the_same_though_their_marks_differ(same, tmp_path, capsys):
    assert same.main(run(tmp_path / "a"), run(tmp_path / "b", mark="abcdefabcd")) == 0
    assert "1 runs, 1 drafts" in capsys.readouterr().out


def test_a_run_that_stopped_at_a_stop_is_compared_too_and_named(same, tmp_path, capsys):
    a, b = run(tmp_path / "a"), run(tmp_path / "b")
    run(a, house="P-902", draft=False)
    run(b, house="P-902", draft=False)
    assert same.main(a, b) == 0 and "stopped before its draft, in both: P-902" in capsys.readouterr().out
    run(b, house="P-902", draft=False, said="2.5 m")
    assert same.main(a, b) == 1 and f"moved: P-902/gate2/{G}-0123456789/question.json" in capsys.readouterr().out


def test_a_number_that_looks_like_a_mark_is_none(same, tmp_path):
    assert same.main(run(tmp_path / "a", said="1111111111"), run(tmp_path / "b", said="2222222222")) == 1


def test_two_readings_of_one_floor_are_told_apart_by_marks_that_both_sides_have_and_else_stop_it(same, tmp_path):
    a, b, c = (run(tmp_path / x) for x in "abc")
    for at, said in ((a, "1.5 m"), (b, "1.5 m"), (c, "2.5 m")):
        run(at, mark="abcdefabcd", draft=False, said=said)
    assert same.main(a, b) == 0 and same.main(a, c) == 1
    other = run(tmp_path / "d", mark="9999999999")
    run(other, mark="8888888888", draft=False)
    with pytest.raises(SystemExit, match="stands twice"):
        same.main(a, other)


def test_how_long_the_run_was_at_work_is_read_over_and_no_other_number_of_that_line(same, tmp_path):
    took = "The house took {}, waiting at the stops left out. The AI was asked {} times."
    a, b, c = (run(tmp_path / x, said=took.format(*y)) for x, y in (("a", ("9 minutes", 8)), ("b", ("less than a minute", 8)), ("c", ("9 minutes", 9))))
    for at in (a, b, c):                                      # the clock stands in the draft alone
        next(at.rglob("question.json")).write_text("{}")
    assert same.main(a, b) == 0 and same.main(a, c) == 1


def test_the_line_of_the_edition_is_left_out_and_no_other_note(same, tmp_path, capsys):
    """A draft made before there was such a line has one row less, and the rows below stand one higher: that is no difference. Any other note is one."""
    from openpyxl import load_workbook

    def notes(x, *lines, sheet=None):
        at = run(tmp_path / x)
        book = load_workbook(p := next(at.rglob("*.xlsx")))
        on = book.create_sheet(sheet) if sheet else book.active
        for line in lines:
            on.append([line])
        book.save(p)
        return at
    old, new, later = notes("a", "One note.", "Its end."), notes("b", "One note.", "Edition 3, 1 Jan 2027, 14:05.", "Its end."), notes("c", "One note.", "Edition 12, 28 Feb 2027, 09:31.", "Its end.")
    assert same.main(old, new) == same.main(new, later) == 0
    for x, *lines in (("d", "Another note.", "Edition 3, 1 Jan 2027, 14:05.", "Its end."), ("e", "One note.", "Edition 3, 1 Jan 2027, 14:05. Its end."), ("i", "Its end.", "One note.")):
        assert same.main(new, notes(x, *lines)) == 1
    assert same.main(notes("g", "Edition 3, 1 Jan 2027, 14:05.", sheet="Questions"), notes("h", "Edition 4, 1 Jan 2027, 14:05.", sheet="Questions")) == 1
    capsys.readouterr()                                       # what only the later one has did not move, and is named; the other way round it is gone
    more = notes("f", "One note.", "Edition 3.", "Its end.")
    assert same.main(new, more) == 0 and "only new: P-901/draft/x.xlsx: on the first sheet: Edition 3." in (said := capsys.readouterr().out) and "0 moved, 1 only new" in said
    assert same.main(more, new) == 1 and "moved: P-901/draft/x.xlsx: a line of the first sheet is gone, or other: Edition 3." in capsys.readouterr().out
    sheet = notes("j", "Site.pdf", sheet="Pages not used")
    assert same.main(run(tmp_path / "k"), sheet) == 0 and "only new: P-901/draft/x.xlsx: the sheet 'Pages not used'" in capsys.readouterr().out
    assert same.main(sheet, tmp_path / "k") == 1 and "the sheet is gone: Pages not used" in capsys.readouterr().out


def test_a_file_or_a_run_in_one_alone_and_no_draft_at_all_are_told(same, tmp_path):
    a, b = run(tmp_path / "a"), run(tmp_path / "b")
    shutil.rmtree(b / "P-901" / "draft")
    assert same.main(a, b) == 1 and same.main(run(tmp_path / "c", draft=False), run(tmp_path / "d", draft=False)) == 1
