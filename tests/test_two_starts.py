"""W1.572: two starts of one run at the same moment write the same files, and neither trips over the other (design: architecture/design/run.md, "How it runs")."""
import json
import threading

import pytest

from bim.run import gates, run, whole
from bim.run.clock import Clock


def at_once(n, do):
    """`do` in `n` starts at the same moment; what went wrong in any of them."""
    bad, ready = [], threading.Barrier(n)

    def start(k):
        ready.wait()
        try:
            do(k)
        except Exception as e:  # noqa: BLE001  whatever it is, it is what the test looks for
            bad.append(repr(e))
    of = [threading.Thread(target=start, args=(k,)) for k in range(n)]
    for t in of:
        t.start()
    for t in of:
        t.join()
    return bad


def test_two_starts_keep_one_clock(tmp_path):
    """Seen in CI, 1 Jan 2027: both wrote by way of one `clock.new`, and one took it from under the other."""
    def start(_):
        for _ in range(200):
            clock = Clock(tmp_path / "clock.json")
            clock.save()
    assert at_once(2, start) == [] and [p.name for p in tmp_path.iterdir()] == ["clock.json"]


@pytest.mark.parametrize("drawn", [False, True])
def test_a_question_that_two_starts_ask_can_be_read_whole_by_both(tmp_path, drawn):
    words = {"gate": 1, "text": "x" * 200_000}

    def start(_):
        for n in range(40):
            at = tmp_path / str(n)
            gates.ask(at, words, (lambda to: to.write_bytes(b"picture")) if drawn else None)
            assert json.loads((at / gates.QUESTION).read_text(encoding="utf-8"))["text"] == words["text"]
            assert not drawn or (at / gates.PICTURE).read_bytes() == b"picture"
    assert at_once(3, start) == []


def test_an_earlier_draft_is_moved_once(tmp_path):
    for n in range(30):
        home = tmp_path / str(n)
        (home / "draft").mkdir(parents=True)
        (home / "draft" / "a.txt").write_text("a")
        assert at_once(2, lambda _, home=home: run._aside(home)) == [] and (home / "earlier" / "1" / "draft" / "a.txt").exists()


def test_a_write_that_breaks_off_leaves_the_file_that_was_there(tmp_path):
    (tmp_path / "a.json").write_text("old")

    def breaks(new):
        new.write_text("ha")
        raise OSError("no room")
    with pytest.raises(OSError, match="no room"):
        whole.by_way_of(tmp_path / "a.json", breaks)
    assert (tmp_path / "a.json").read_text() == "old"
