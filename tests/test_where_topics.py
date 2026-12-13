"""Today's method topics resolve in tools/where.py (W1.34): a cold session finds each decision by its words.

Each topic must name the method doc (architecture/design/method.md) among its doc sections.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import where  # noqa: E402

METHOD = "architecture/design/method.md"
TOPICS = ["route", "dictionary", "key set", "house", "cheap tests", "test 1", "fillcheck", "sheet roles",
          "test 2", "short circuit", "same unit", "rung", "mcnemar", "drawings only", "usual items", "headline",
          "nrm unit", "also", "unit gap", "deep dive", "pair judge", "node judge", "wrong-job control",
          "generic node", "storey join"]


@pytest.fixture(scope="module")
def idx():
    return where.load()[0]


@pytest.mark.parametrize("topic", TOPICS)
def test_topic_resolves_to_the_method_doc(idx, topic):
    found = where.find(idx, topic)
    assert any(s.startswith(METHOD) for s in found["Doc sections"]), (topic, found["Doc sections"][:5])


def test_start_here_for_the_map_and_the_tech_golden_set(idx):
    assert where.find(idx, "map")["Start here"][0] == "architecture/README.md"
    assert where.find(idx, "tech golden")["Start here"][0] == "architecture/design/tech-golden.md"


def test_every_design_doc_says_where_it_is():
    docs = sorted((ROOT / "architecture" / "design").rglob("*.md"))
    assert docs
    for d in docs:
        assert "> Where am I:" in d.read_text(encoding="utf-8"), d


def test_agents_md_links_the_method_doc():
    text = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert "architecture/design/method.md" in text
    assert "architecture/README.md" in text and "### where.py: run it first" in text
