"""W1.550: the script that cuts the two big files of the list, and the one that lays two runs side by side, each see what they must. They go out with the move."""
import json
import shutil
import sys
from pathlib import Path

import pytest

from tools import split_list as cut

G = "ground-floor"


@pytest.fixture
def there(tmp_path, monkeypatch):
    """A package as the script makes it, out of a small file."""
    monkeypatch.setattr(cut, "LIST", tmp_path)
    (tmp_path / "held").mkdir()
    files = {"__init__.py": "from bim.joblist.held.state import Held\n", "state.py": "class Held: ...\n"}
    for k, v in files.items():
        (tmp_path / "held" / k).write_text(v)
    return tmp_path / "held", files


def test_the_check_sees_every_file_and_every_line(there):
    at, files = there
    assert cut.other("held", files) == []
    for name, text in (("__init__.py", files["__init__.py"] + "X = 1\n"), ("extra.py", "X = 1\n"), ("state.py", "from elsewhere import x\n" + files["state.py"])):
        was = (at / name).read_text() if (at / name).exists() else None
        (at / name).write_text(text)
        assert cut.other("held", files) == [f"held/{name}"]
        (at / name).write_text(was) if was else (at / name).unlink()


def test_it_stops_where_a_file_it_would_change_is_not_committed(monkeypatch):
    monkeypatch.setattr(cut, "not_committed", lambda: [" M bim/joblist/held.py"])
    monkeypatch.setattr(sys, "argv", ["split_list.py"])
    monkeypatch.setattr(Path, "write_text", lambda *_, **__: pytest.fail("it wrote"))
    with pytest.raises(SystemExit, match="not committed"):
        cut.main()


@pytest.mark.parametrize(("source", "why"), [('"""d"""\nimport os\ndef no_such(): ...\n', "stands in 0 files"), ('"""d"""\nprint(1)\n', "neither an import")])
def test_what_the_table_does_not_name_stops_it(source, why):
    with pytest.raises(SystemExit, match=why):
        cut.made("held", source)


def test_a_statement_that_is_changed_or_lost_is_seen():
    old = '"""d"""\ndef a():\n    return 1\n'
    for new in ('"""d"""\ndef a():\n    return 2\n', '"""d"""\n'):
        with pytest.raises(SystemExit, match="lost or changed"):
            cut.proved("held", old, {"a.py": new})


# ---- two runs side by side ---------------------------------------------------------------------------------------------------------------------------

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
    assert same.main(a, b) == 1 and f"not the same: P-902/gate2/{G}-(mark of {G})/question.json" in capsys.readouterr().out


def test_a_number_that_looks_like_a_mark_is_none(same, tmp_path):
    assert same.main(run(tmp_path / "a", said="1111111111"), run(tmp_path / "b", said="2222222222")) == 1


def test_two_readings_of_one_floor_stop_it(same, tmp_path):
    a = run(tmp_path / "a")
    run(a, mark="abcdefabcd", draft=False)
    with pytest.raises(SystemExit, match="stands twice"):
        same.main(a, a)


def test_a_file_or_a_run_in_one_alone_and_no_draft_at_all_are_told(same, tmp_path):
    a, b = run(tmp_path / "a"), run(tmp_path / "b")
    shutil.rmtree(b / "P-901" / "draft")
    assert same.main(a, b) == 1 and same.main(run(tmp_path / "c", draft=False), run(tmp_path / "d", draft=False)) == 1
