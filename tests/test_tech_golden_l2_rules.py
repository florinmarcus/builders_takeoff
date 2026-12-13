"""Technical golden set, level 2: one case per key set rebuild rule, on the invented job T-L2 (tech-golden.md).

Each case builds the canned key set (an edit planted where the rule needs one), freezes it, runs the rules named
through `keyset.rebuild` (the change log path a real job takes), and asserts the exact entries. No model.
"""
import json

import pytest

from extract import keyset as KS
from tests.tech_golden import l2 as T

pytestmark = [pytest.mark.techgolden, pytest.mark.tech_l2]


def _run(tmp, rules, edit=None, after_freeze=None):
    out = T.scan(tmp)
    ks, probs, _ = KS.build(out, "T-L2", T.canned(T.keyset_answer(edit)), T.DIC, "canned", retries=0)
    f = KS.freeze(KS.run_folder(out, T.DIC), ks, probs)
    if after_freeze:
        after_freeze(out)
    for rule in rules:
        assert KS.rebuild(out, f.parent, T.DIC, rule) == 0, rule
    return json.loads(f.read_text(encoding="utf-8"))


def _doors(ks):
    return sorted((e["node"], e["rows"], e["type"].get("mark"), e["type"].get("codes"), e.get("expect_count"))
                  for e in ks["entries"] if e["node"].startswith("int_door."))


def test_l2_pertype_one_entry_per_door_type_named_by_its_mark(tmp_path):
    """The door schedule's mark column is headed "Door Ref": the mark, not a type. Types by size and rating: room
    doors 726 (1D07) and 826 (D01, D04); fire doors 826 FD30 (D02, D06); cupboards 626 (D03, D05). P141."""
    ks = _run(tmp_path, ("rung5", "pertype"))
    assert _doors(ks) == [
        ("int_door.cupboard_or_store_none", ["sch1.r4", "sch1.r6"], None, ["D03", "D05"], 2),
        ("int_door.room_fd30", ["sch1.r3", "sch1.r7"], None, ["D02", "D06"], 2),
        ("int_door.room_none", ["sch1.r1"], "1D07", ["1D07"], 1),
        ("int_door.room_none", ["sch1.r2", "sch1.r5"], "D01", ["D01", "D04"], 2)]
