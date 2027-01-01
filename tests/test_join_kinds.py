"""The move of W1.560 (`tools/join_kinds.py`): it stops and writes nothing where something would be left over. Goes out with the script."""
from __future__ import annotations

import pytest

from tools import join_kinds as jk


@pytest.fixture
def old():
    return {p: (jk.ROOT / p).read_text(encoding="utf-8") for p in jk.OLD}


def test_it_makes_a_record_of_each_kind_with_all_that_the_tables_say_of_it(old):
    new = jk.make(old)
    doors = new[f"{jk.PACKAGE}/doors.py"]
    assert '    # in place of "door" at that door (W1.495)\n    "two_doors": K(' in doors
    record = doors.partition('"door": K(')[2].partition('),\n    "two_wide"')[0]
    assert all(x in record for x in ('"Please check this door: {}."', "changes=(*A_DOOR, *BESIDE)", 'ask=("Is this door right?", DOOR)', "money=MEDIUM", 'short="a door to check: {0}"'))


@pytest.mark.parametrize(("path", "was", "now", "why"), [
    (jk.DOUBTS, '    "units": K(', '    "new_one": K("Is it new?"),\n    "units": K(', "of no subject"),
    (jk.DOUBTS, '    "units": K(', '    "units": K("x"),\n    "units": K(', "stands twice"),
    (jk.CAUSES, '"door": "a door to check: {0}"', '"dor": "a door to check: {0}"', "what is no kind"),
    (jk.DOUBTS, "    # the doors\n", "", "a heading is not there"),
    (jk.DOUBTS, '(*A_DOOR, *BESIDE)),            # in place', '(*A_DOOR, *BESIDE), (), (), 1),            # in place', "by place"),
    (jk.DOUBTS, '"open_end": K("This wall', '"open_end": K(f"This wall', "cannot write"),
])
def test_it_stops_where_something_would_be_left_over(old, path, was, now, why):
    assert old[path].count(was) == 1
    with pytest.raises(SystemExit, match=why):
        jk.make({**old, path: old[path].replace(was, now)})


def test_a_long_line_is_broken_and_says_the_same():
    import ast
    words = "a word " * 60
    text = jk.put(ast.Constant(words), 8)
    assert max(map(len, text.splitlines())) <= jk.WIDE and ast.literal_eval(f"({text})") == words
