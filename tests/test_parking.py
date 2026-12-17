"""The parking lot's priorities (W1.37, ADR 0069): the real file passes the gate check; the ship list and the
stale sweep of tools/parking.py."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gates  # noqa: E402
import parking  # noqa: E402
from tests.gitinit import git_init  # noqa: E402

DAY = 86400
NOW = 1_800_000_000                     # a fixed clock: Jan 2027


def lot(rows, dropped=""):
    body = "".join(f"| {i} | {p} | area | gap {i} | plan | why |\n" for i, p in rows)
    return ("# Parking lot\n\n| ID | Priority | Area | Shortcut or gap | Plan | Why this priority |\n"
            "|---|---|---|---|---|---|\n" + body + "\n## Dropped\n\n| ID | Why dropped | Date |\n|---|---|---|\n"
            + dropped)


def test_real_parking_lot_passes_the_gate():
    text = (ROOT / gates.PARKING).read_text(encoding="utf-8")
    assert gates.parking_problem(text) is None
    prios = [p for _, p in gates.parking_rows(text)]
    assert prios == sorted(prios, key=gates.PRIORITIES.index), "ship rows first, then next, then later"


def test_ship_list_in_table_order():
    text = lot([("P9", "ship"), ("P3", "next"), ("P5", "ship"), ("P7", "later")], dropped="| P8 | ship? no | d |\n")
    assert parking.ship_list(text) == [("P9", "area", "gap P9"), ("P5", "area", "gap P5")]


def _commit(r, text, when, msg):
    (r / gates.PARKING).write_text(text)
    env = {**os.environ, "GIT_AUTHOR_DATE": f"@{when} +0000", "GIT_COMMITTER_DATE": f"@{when} +0000"}
    subprocess.run(["git", "add", "-A"], cwd=r, check=True)
    subprocess.run(["git", "commit", "-q", "-m", msg], cwd=r, check=True, env=env)
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=r, capture_output=True, text=True).stdout.strip()


def _repo(tmp_path):
    r = tmp_path / "r"
    git_init(r)
    for k, v in (("user.email", "t@example.com"), ("user.name", "t")):
        subprocess.run(["git", "config", k, v], cwd=r, check=True)
    (r / "requirements").mkdir()
    return r


def test_stale_lists_old_later_rows_only(tmp_path):
    r = _repo(tmp_path)
    old = NOW - 40 * DAY
    _commit(r, lot([("P2", "ship"), ("P3", "later"), ("P4", "later"), ("P5", "next")]), old, "W1.37: a")
    # 10 days ago P4 changed; P2 (ship) and P5 (next) are old but not later rows
    _commit(r, lot([("P2", "ship"), ("P3", "later"), ("P4", "later"), ("P5", "next")]).replace("gap P4", "gap P4b"),
            NOW - 10 * DAY, "W1.37: b")
    assert parking.stale(r, weeks=4, now=NOW) == [("P3", 40)]
    assert parking.stale(r, weeks=1, now=NOW) == [("P3", 40), ("P4", 10)]


def test_stale_skips_a_reformat_named_in_ignore_revs(tmp_path):
    r = _repo(tmp_path)
    _commit(r, lot([("P3", "later")]), NOW - 50 * DAY, "W1.37: a")
    sha = _commit(r, lot([("P3", "later")]).replace("why |", "why now |"), NOW - DAY, "W1.37: reformat")
    assert parking.stale(r, now=NOW) == []
    (r / parking.IGNORE_REVS).write_text(f"# reformat\n{sha}\n{'0' * 40}\n")      # an unknown rev is skipped
    assert parking.stale(r, now=NOW) == [("P3", 50)]


def test_no_ship_rows_says_so_and_what_to_do():
    """W1.156: with 0 ship rows the list printed nothing; now it says so."""
    assert parking.ship_text([]).startswith("no ship rows")
    assert parking.ship_text([("P9", "area", "gap")]) == " 1. P9 [area] gap"
