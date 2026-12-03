"""P81: the level-of-detail checklist (plugin/skills/draft-takeoff/detail/items.v1.json, ADR 0022).

Plain code. The checklist is generic: our words, our units, no job ids, no prices.
"""
import json
import re
from pathlib import Path

from takeoff.review import SECTION_IDS, UNITS

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "plugin" / "skills" / "draft-takeoff"
PATH = SKILL_DIR / "detail" / "items.v1.json"
TEXT = PATH.read_text(encoding="utf-8")
ITEMS = json.loads(TEXT)


def test_covers_every_section_and_only_ours():
    assert list(ITEMS["sections"]) == SECTION_IDS
    for sid, items in ITEMS["sections"].items():
        assert items, sid


def test_each_item_has_name_unit_split_and_how_common():
    for sid, items in ITEMS["sections"].items():
        names = [i["item"] for i in items]
        assert len(set(names)) == len(names), sid
        for i in items:
            assert i["unit"] in UNITS and set(UNITS) == {"m", "m2", "m3", "nr", "item", "t"}, (sid, i)
            assert i["item"].strip() and i["split"].strip() and i["common"].strip(), (sid, i)


def test_generic_no_job_ids_no_prices():
    assert "F-0" not in TEXT and "£" not in TEXT
    assert not re.search(r"\b\d{3,}\b", TEXT)        # no digits-only job ids, references or sums


def test_skill_and_loop_point_to_it():
    assert "detail/items.v1.json" in (SKILL_DIR / "SKILL.md").read_text()
    from takeoff import loop
    assert "detail/items.v1.json" in loop.METHOD_NOTE
