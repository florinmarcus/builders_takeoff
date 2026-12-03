"""P98: the NRM 1 rule cards (plugin/skills/draft-takeoff/method/nrm1-rules.v1.json, ADR 0025).

Plain code. The cards are ours: codes, line numbers and our own words. The NRM text stays outside git. Tests that need
the private extraction skip when it is not on this machine.
"""
import json
import re
from pathlib import Path

import pytest

from takeoff import loop
from takeoff.review import SECTION_IDS, UNITS

ROOT = Path(__file__).resolve().parents[1]
METHOD = ROOT / "plugin" / "skills" / "draft-takeoff" / "method"
MAP = json.loads((METHOD / "nrm1-map.v1.json").read_text(encoding="utf-8"))
RULES = json.loads((METHOD / "nrm1-rules.v1.json").read_text(encoding="utf-8"))
CARDS = {c["code"]: c for c in RULES["cards"]}
REAL = set(MAP["all_codes"])
OUR_UNITS = {"m", "m2", "m3", "nr", "item", "t"}
RUN = 7                                                   # a run of this many words shared with NRM is a copy


def card_texts(card: dict) -> list[str]:
    """Every free-text field of a card."""
    out = [card["element"], card["measure"], card["deduct"] or ""]
    out += card["include"] + card["split_by"] + [e["what"] for e in card["exclude"]]
    return [t for t in out if t]


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", re.sub(r"<br>", " ", text.lower()))


def test_every_map_code_has_a_card():
    assert RULES["schema"] == "nrm1-rules.v1"
    assert len(CARDS) == len(RULES["cards"])              # one card per code
    mapped = {e["code"] for sec in MAP["sections"].values() for e in sec["elements"]}
    assert mapped <= set(CARDS), sorted(mapped - set(CARDS))


def test_cards_are_well_formed():
    for code, c in CARDS.items():
        assert code in REAL, code
        assert c["unit"] in OUR_UNITS and c["unit"] in UNITS, code
        assert c["section"] in SECTION_IDS, code
        assert c["element"] and len(c["measure"]) > 20, code
        assert re.match(r"^NRM 1, part 4, (group element|element|sub-element) " + re.escape(code) + "$", c["nrm_ref"])
        assert isinstance(c["pdf_page"], int) and c["pdf_page"] > 0, code
        s, t = c["lines"]
        assert 0 < s <= t, code
        assert c["deduct"] is None or c["deduct"], code
        assert all(e["code"] in REAL and e["what"] for e in c["exclude"]), code
        assert all(s in REAL for s in c["see"]), code
        assert isinstance(c["include"], list) and isinstance(c["split_by"], list), code


def test_cards_agree_with_the_map():
    """Same lines and page as the map; the section is one the map gives the code."""
    for sid, sec in MAP["sections"].items():
        for e in sec["elements"]:
            c = CARDS[e["code"]]
            assert c["lines"] == e["lines"] and c["pdf_page"] == e["page"], e["code"]
    for code, c in CARDS.items():
        homes = [sid for sid, sec in MAP["sections"].items() if any(e["code"] == code for e in sec["elements"])]
        assert not homes or c["section"] in homes, code


@pytest.fixture(scope="module")
def extraction():
    d = loop.find_method()
    if d is None:
        pytest.skip("the private NRM 1 extraction is not on this machine")
    index = {}
    for row in (d / "nrm1-v2-index.tsv").read_text(encoding="utf-8").splitlines():
        p = row.split("\t")
        if len(p) == 5 and p[0].isdigit():
            index.setdefault(int(p[0]), (int(p[1]), p[3], p[4]))
    return index, (d / "nrm1-v2.md").read_text(encoding="utf-8").split("\n")


def test_line_ranges_match_the_index(extraction):
    index, _ = extraction
    for code, c in CARDS.items():
        s, t = c["lines"]
        assert s in index, f"{code}: line {s} starts no index row"
        end, level, head = index[s]
        assert re.search(r"(^|\s)" + re.escape(code) + r"[:\s]", head), f"{code}: {head}"
        if level == "L5":                                  # an element row: the card covers the whole row
            assert t == end, f"{code}: ends at {t}, the index says {end}"


def test_cards_are_our_own_words(extraction):
    """No run of 7 words shared with the NRM text in the card's line range (RICS copyright, AGENTS.md rule 2)."""
    _, lines = extraction
    for code, c in CARDS.items():
        s, t = c["lines"]
        src = words("\n".join(lines[s - 1:t]))
        runs = {" ".join(src[i:i + RUN]) for i in range(len(src) - RUN + 1)}
        for text in card_texts(c):
            w = words(text)
            for i in range(len(w) - RUN + 1):
                run = " ".join(w[i:i + RUN])
                assert run not in runs, f"{code}: '{run}' is NRM text"
