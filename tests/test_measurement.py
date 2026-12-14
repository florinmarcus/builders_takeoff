"""Measurement (ADR 0068 step 1, W1.36): the house's one validator, the lost-group rule moved into it from the draft,
groups asked recorded, and a house with problems refused where it is built (house.failed.json, no house.json).
Made-up job (the draft v13 test's key set and house): no firm's text, no model."""
import json

import pytest

from extract import house8 as H8
from extract import measurement as M
from extract.measurement import validate as MV
from tests.test_draft_v13 import HOUSE, KSET, entry, lost_house, nodes

ENUMS = {"storeys": ["lg", "gf", "ff", "sf", "roof", "all"], "house_outcomes": ["measured", "question"]}


def four_walls() -> dict:
    """KSET with group 2.5 at 4 measured entries (e1, e8, w1, w2): LOST_GROUP_MIN or more."""
    ks = json.loads(json.dumps(KSET))
    ks["entries"] += [entry(f"w{i}", "ext_wall.brick", "m2", ["gf"]) for i in (1, 2)]
    return ks


def asked_house() -> dict:
    """Every 2.5 entry answered with a question, 'not dimensioned' (rung 6: F-007 2.7 and 8.7, F-012 8.2)."""
    h = json.loads(json.dumps(HOUSE))
    h["quantities"] = [q for q in h["quantities"] if q["entry"] != "e1"]
    h["results"] = [r for r in h["results"] if r["entry"] != "e1"] + [
        {"entry": i, "outcome": "question", "question": "not dimensioned"} for i in ("e1", "w1", "w2")]
    return h


def test_a_group_answered_all_with_questions_is_not_lost_and_is_recorded():
    """Questions are answers (rule 4): no lost group, no house problem for it; groups_asked names it."""
    ks, h = four_walls(), asked_house()
    assert M.lost_groups(ks, h, nodes()) == []
    assert M.groups_asked(ks, h, nodes()) == [{"group": "2.5", "entries": 4}]
    assert MV.lost_group_problems(ks, h, nodes()) == []
    assert not [p for p in M.validate_house(ks, h, nodes(), ENUMS) if "2.5" in p or "lost" in p]
    one_lost = json.loads(json.dumps(h))
    one_lost["results"] = [r for r in one_lost["results"] if r["entry"] != "w2"]           # 3 asked, 1 no answer
    assert M.lost_groups(ks, one_lost, nodes()) == [] and M.groups_asked(ks, one_lost, nodes())


def test_a_whole_group_with_no_answer_is_a_lost_group_and_a_house_problem():
    ks = four_walls()
    assert M.lost_groups(ks, lost_house(), nodes()) == [{"group": "2.5", "entries": 4}]
    assert M.groups_asked(ks, lost_house(), nodes()) == []
    assert M.lost_groups(KSET, lost_house(), nodes()) == []      # 2 entries unmeasured: under LOST_GROUP_MIN
    probs = M.validate_house(ks, lost_house(), nodes(), ENUMS)
    assert "NRM group 2.5 lost: 4 measured entries and no answer at all (no quantity, no question): a broken frame " \
           "or call" in probs
    assert "e1: listed entry with no result (measured or question)" in probs    # the entry-level face of it


def test_blind_sheet_rule_reads_the_blind_pages_only():
    qs = [{"id": "q1", "unit": "m2", "refs": ["P007:d1"]}, {"id": "q2", "unit": "nr", "refs": ["P007"]},
          {"id": "q3", "unit": "m", "refs": ["P007", "P001:d2"]}]
    assert MV.blind_sheets(qs, frozenset({"P007"})) == [
        "q1: measured off P007, which print no scale and no figure: ask a question, or cite an assumption"]
    assert MV.blind_sheets(qs, frozenset()) == []


def _house(problems: list[str]) -> dict:
    return json.loads(json.dumps(HOUSE)) | {"changelog": [], "_meta": {"problems": problems}}


def test_a_valid_house_is_saved_as_house_json(tmp_path):
    path = H8.save(tmp_path / "h", _house([]))
    assert path.name == "house.json" and not (tmp_path / "h" / "house.failed.json").exists()
    assert json.loads(path.read_text(encoding="utf-8"))["results"] == HOUSE["results"]
    assert (tmp_path / "h" / "changelog.json").exists()


def test_a_house_with_a_lost_group_is_refused_kept_as_house_failed_and_no_house_json(tmp_path):
    """Florin, 14 Dec (ADR 0068 answer 3): refused, fail early; kept for the deep dive. An older house.json in the
    folder goes too: the draft must never pick up a stale one."""
    folder = tmp_path / "h"
    folder.mkdir()
    (folder / "house.json").write_text("{}", encoding="utf-8")                # a stale house from an earlier run
    h = lost_house() | {"changelog": []}
    h["_meta"] = {"problems": M.validate_house(four_walls(), h, nodes(), ENUMS)}
    with pytest.raises(H8.HouseRefused, match="house refused") as e:
        H8.save(folder, h)
    assert e.value.path == folder / "house.failed.json" and any("NRM group 2.5 lost" in p for p in e.value.problems)
    assert not (folder / "house.json").exists()
    kept = json.loads((folder / "house.failed.json").read_text(encoding="utf-8"))
    assert kept["_meta"]["problems"] == h["_meta"]["problems"] and kept["results"] == h["results"]
    assert H8._saved(tmp_path / "again", h) == 2 and not (tmp_path / "again" / "house.json").exists()
