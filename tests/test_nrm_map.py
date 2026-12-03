"""P71: the classified NRM 1 map (plugin/skills/draft-takeoff/method/nrm1-map.v1.json, ADR 0021).

Plain code. The map is ours (codes, line numbers, our own words); the NRM text stays outside git. Tests that need
the private extraction skip when it is not on this machine.
"""
import json
import re
from pathlib import Path

import pytest

from takeoff import loop
from takeoff.review import SECTION_IDS, UNITS

ROOT = Path(__file__).resolve().parents[1]
MAP_PATH = ROOT / "plugin" / "skills" / "draft-takeoff" / "method" / "nrm1-map.v1.json"
MAP = json.loads(MAP_PATH.read_text(encoding="utf-8"))
CODE = re.compile(r"^\d+(\.\d+){0,3}$")                 # the review file's nrm1_code shape
RULES_START, RULES_END = 2857, 6734                    # tabulated rules, group 0 to 14 (not the contents pages)
EXAMPLES = sorted((ROOT / "examples").rglob("review.v*.json")) + \
    sorted((ROOT / "plugin" / "skills" / "draft-takeoff" / "example").glob("*.json"))


def code_problems(doc: dict, nrm_map: dict) -> list[str]:
    """P8: each line's nrm1_code is a real NRM 1 code and belongs to its section (same code, a parent or a child)."""
    real = set(nrm_map["all_codes"])
    problems = []
    for sec in doc["sections"]:
        mine = [e["code"] for e in nrm_map["sections"][sec["id"]]["elements"]]
        for line in sec["lines"]:
            c = line.get("nrm1_code")
            if not c:
                continue
            if c not in real:
                problems.append(f"{line['ref']}: {c} is not an NRM 1 code")
            elif not any(c == m or m.startswith(c + ".") or c.startswith(m + ".") for m in mine):
                problems.append(f"{line['ref']}: {c} is not one of {sec['id']}'s codes ({', '.join(mine)})")
    return problems


def test_every_section_is_mapped():
    assert MAP["schema"] == "nrm1-map.v1"
    assert list(MAP["sections"]) == SECTION_IDS


def test_elements_are_well_formed():
    real = set(MAP["all_codes"])
    assert all(CODE.match(c) for c in real) and len(real) > 300
    for sid, sec in MAP["sections"].items():
        assert sec["elements"], sid
        for e in sec["elements"]:
            where = f"{sid} {e['code']}"
            assert CODE.match(e["code"]) and e["code"] in real, where
            s, t = e["lines"]
            assert RULES_START <= s <= t <= RULES_END, where
            assert e["unit"] in UNITS, where
            assert 0 < len(e["rule"]) <= 240 and e["name"], where


def test_the_examples_use_real_codes_in_the_right_section():
    assert EXAMPLES
    for f in EXAMPLES:
        assert code_problems(json.loads(f.read_text(encoding="utf-8")), MAP) == [], f.name


def test_a_wrong_code_is_caught():
    doc = {"sections": [{"id": "roof", "lines": [{"ref": "7.1", "nrm1_code": "2.6"},
                                                 {"ref": "7.2", "nrm1_code": "2.3.9"},
                                                 {"ref": "7.3", "nrm1_code": "2.3.2"}]}]}
    assert code_problems(doc, MAP) == ["7.1: 2.6 is not one of roof's codes (2.3.1, 2.3.2, 2.3.4, 2.3.5)",
                                       "7.2: 2.3.9 is not an NRM 1 code"]


@pytest.fixture(scope="module")
def extraction():
    try:
        d = loop.find_method()
    except loop.LoopError:
        pytest.skip("the private NRM 1 extraction is not on this machine")
    index = {}
    for row in (d / "nrm1-v2-index.tsv").read_text(encoding="utf-8").splitlines():
        p = row.split("\t")
        if len(p) == 5 and p[0].isdigit():
            index.setdefault(int(p[0]), (int(p[1]), p[4]))
    return index, (d / "nrm1-v2.md").read_text(encoding="utf-8")


def test_line_ranges_match_the_index(extraction):
    index, _ = extraction
    for sid, sec in MAP["sections"].items():
        for e in sec["elements"]:
            s, t = e["lines"]
            assert s in index, f"{sid} {e['code']}: line {s} starts no index row"
            assert re.search(r"(^|\s)" + re.escape(e["code"]) + r"[:\s]", index[s][1]), f"{sid} {e['code']}"


def test_rules_are_our_own_words(extraction):
    """No run of 7 words from NRM in our rules (RICS copyright, AGENTS.md rule 2)."""
    _, text = extraction
    flat = " ".join(re.sub(r"<br>|\|", " ", text).lower().split())
    for sid, sec in MAP["sections"].items():
        for e in sec["elements"]:
            words = e["rule"].lower().split()
            for i in range(len(words) - 6):
                run = " ".join(words[i:i + 7])
                assert run not in flat, f"{sid} {e['code']}: '{run}' is NRM text"
