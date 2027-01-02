"""W1.579: what was refused, counted out of the status files of real runs of the command (design: architecture/design/evals-by-house.md, "What was refused")."""
import pytest

from evals import refused
from tests import joblist_house as d
from tests.test_refusals import KEY, REST, drafted
from tests.test_space_in_no_room import missing


def test_each_refused_floor_by_its_number_and_none_that_was_counted(tmp_path, capsys):
    """Three runs: one refused, one brought back, one with nothing amiss."""
    for name, ground, said in (("a", missing(), {}), ("b", missing(), {KEY: REST}), ("c", d.ground(), {})):
        drafted(tmp_path / name, ground, **said)
    assert refused.main([f"P-90{n}={tmp_path / x}" for n, x in enumerate("abc")]) == 0
    got = capsys.readouterr().out
    assert got.startswith("1 floors refused, on 1 of 3 houses.") and "too much in no room: 1 floors" in got
    assert [x for x in got.splitlines() if x.startswith("| P-")] == ["| P-900 | 1 | 29.6 | 17.4 |"] and "Ground" not in got


def test_the_last_start_alone_counts(tmp_path):
    """Refused at first, and then brought back: it is refused no more."""
    from tests.test_refusals import job
    run = job(tmp_path, missing())
    run.look()
    run.doubts()
    assert len(refused.of_run("P-900", tmp_path)) == 1
    at = next(x for x in (tmp_path / "gate2").iterdir() if x.name.startswith("ground"))
    run.say(at, says="yes", **{KEY: REST})
    run.doubts()
    assert refused.of_run("P-900", tmp_path) == []


def test_the_largest_comes_first_and_what_cannot_be_used_is_said(tmp_path):
    of = [refused.Floor("P-901", 1, "x", 10.0, 5.0), refused.Floor("P-902", 2, "y", 90.0, 40.0), refused.Floor("P-903", 1, "x", 60.0, 5.0)]
    rows = [x.split(" | ")[0] for x in refused.table(of, 3) if x.startswith("| P-")]
    assert rows == ["| P-902", "| P-903", "| P-901"]
    for argv in ([], ["Smith House=x"], ["P-901=x", "P-901=y"], [f"P-901={tmp_path}"]):
        with pytest.raises(SystemExit, match="Stopped"):
            refused.main(argv)


def test_a_run_with_no_draft_is_never_told_as_one_that_refused_nothing(tmp_path, monkeypatch):
    """One that waits at the second stop, one that broke off on its last start, and one whose status file is gone."""
    from bim.run import listing
    from tests.test_refusals import job
    waits = job(tmp_path / "waits", missing())
    waits.go()
    drafted(tmp_path / "gone", missing())
    (tmp_path / "gone" / "status.jsonl").unlink()
    drafted(tmp_path / "broke", missing())
    assert len(refused.of_run("P-900", tmp_path / "broke")) == 1

    def breaks(*_, **__):
        raise OSError("no space left")
    monkeypatch.setattr(listing, "draft", breaks)
    from bim.run.run import go
    from tests.test_run_large_gap import Seen
    from tests.test_run_parts import F, G
    with pytest.raises(OSError, match="no space"):
        go(Seen({G: (missing(), d.doors()), F: (d.upper(), d.doors())}), tmp_path / "broke")
    for x in ("waits", "gone", "broke"):
        with pytest.raises(SystemExit, match="Stopped: P-900: its folder has no run that came to a draft"):
            refused.main([f"P-900={tmp_path / x}"])


def test_a_record_with_no_m2_stops_it(tmp_path):
    drafted(tmp_path, missing())
    at = tmp_path / "status.jsonl"
    at.write_text(at.read_text().replace('"found_m2": 29.59, ', ""))
    with pytest.raises(SystemExit, match="does not say how many m2"):
        refused.main([f"P-900={tmp_path}"])
