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
TOPICS = ["route", "dictionary", "key set", "inventory", "house", "cheap tests", "test 1", "fillcheck", "sheet roles",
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


# ---------------------------------------------------------------- speed (W1.34): same answers, less work

import copy  # noqa: E402
import json  # noqa: E402
import subprocess  # noqa: E402

import index  # noqa: E402


def test_public_api_topic_starts_at_the_contract_and_the_modules(idx):
    start = where.find(idx, "public api")["Start here"]
    assert start[:4] == ["architecture/design/review-file.md", "takeoff/api.py", "takeoff/quantities.py",
                         "tests/test_public_api.py"]


def _repo(tmp_path):
    r = tmp_path / "repo"
    for p, t in {"architecture/flows.md": "| Code | Doc |\n|---|---|\n| `extract/` | `architecture/a.md` |\n",
                 "architecture/a.md": "# A\n## Walls\n", "extract/m.py": '"""M."""\ndef walls():\n    """W."""\n',
                 "tests/test_m.py": "from extract import m\ndef test_walls():\n    m.walls()\n",
                 "decisions/0001-x.md": "# 0001. X\nStatus: accepted\n", ".gitignore": "index.json\n"}.items():
        (r / p).parent.mkdir(parents=True, exist_ok=True)
        (r / p).write_text(t)
    subprocess.run(["git", "init", "-q"], cwd=r, check=True)
    return r


def test_an_incremental_build_is_the_full_build(tmp_path):
    r = _repo(tmp_path)
    full = index.build(r)
    assert index.build(r, prev=full) == full
    (r / "extract" / "m.py").write_text('"""M2."""\ndef floors():\n    pass\n')
    stale = copy.deepcopy(full)
    stale["modules"]["extract/m.py"]["doc"] = "kept only if the hash were the same"
    assert index.build(r, prev=stale) == index.build(r)
    assert index.build(r)["modules"]["extract/m.py"]["doc"] == "M2."
    assert index.build(r)["flow_docs"] == {"extract/m.py": ["architecture/a.md"]}


def test_load_skips_the_fingerprint_when_the_tree_key_is_unchanged(tmp_path, monkeypatch):
    r = _repo(tmp_path)
    idx, rebuilt = where.load(r)
    assert rebuilt and idx["quick"] == index.quick_key(r)[0]
    calls = []
    monkeypatch.setattr(index, "fingerprint", lambda *a: calls.append(a) or "x")
    assert where.load(r) == (idx, False) and calls == []            # fast path: no file read
    (r / "architecture" / "a.md").write_text("# A\n## Walls and floors\n")
    monkeypatch.undo()
    idx2, rebuilt = where.load(r)
    assert rebuilt and [h["text"] for h in idx2["docs"]["architecture/a.md"]["headings"]] == ["A", "Walls and floors"]
    assert json.loads((r / "index.json").read_text())["quick"] == index.quick_key(r)[0]


def test_common_dir_is_git_s_own():
    out = subprocess.run(["git", "rev-parse", "--git-common-dir"], cwd=ROOT, capture_output=True, text=True).stdout
    assert index.common_dir(ROOT) == (ROOT / out.strip()).resolve()


def test_inventory_finds_the_stage_contract(idx):
    """ADR 0078: the stage is named Inventory; its contract (code name keyset) comes first."""
    assert where.find(idx, "inventory")["Start here"][0] == "architecture/design/dictionary/stages/2-keyset.md"
