"""The route's topics resolve in tools/where.py (W1.34, ADR 0095): a cold session finds each contract by its words."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import where  # noqa: E402

START = {"bim": "architecture/design/bim.md", "ifc file": "architecture/design/bim.md",
         "reader": "architecture/design/bim-reader.md", "bands": "architecture/design/evals.md",
         "pair judge": "architecture/design/evals.md", "expected set": "architecture/design/golden-set.md",
         "drawings only": "architecture/design/evals.md", "model calls": "architecture/design/model-calls.md",
         "quantities": "architecture/design/bim-model.md", "scorer": "architecture/design/evals.md", "gates": "architecture/design/gates.md", "loop": "architecture/design/loop.md",
         "push review": "architecture/design/gates.md", "nrm": "context/README.md",
         "golden set": "architecture/design/evals.md", "answer key": "architecture/design/golden-set.md",
         "dictionary": "architecture/design/golden-set.md", "line check": "architecture/design/golden-set.md", "parking": "requirements/parking-lot.md",
         "validator": "architecture/design/bim-model.md", "wall height": "architecture/design/bim-model.md",
         "inside wall height": "architecture/design/bim-model-inside.md", "room": "architecture/design/reader-rooms.md",
         "door": "architecture/design/reader-doors.md", "walls": "architecture/design/reader-walls.md", "scale": "architecture/design/reader-scale.md",
         "heights": "architecture/design/reader-heights.md"}


@pytest.fixture(scope="module")
def idx():
    return where.load()[0]


@pytest.mark.parametrize("topic", sorted(START))
def test_topic_starts_at_its_contract(idx, topic):
    assert where.find(idx, topic)["Start here"][0] == START[topic]


@pytest.mark.parametrize("topic", ["metrics", "accuracy", "evals", "evaluation", "how do we score", "net and gross", "over and under", "blind test", "overfitting", "methodology",
                                   "which metrics do we use", "room accuracy", "roof accuracy", "door metrics", "score", "bands"])
def test_what_we_measure_is_found_by_any_word_for_it(idx, topic):
    """W1.338, Florin's ask: a new session finds how a result is scored, whatever it calls it and whatever it measures."""
    assert "architecture/design/evals-standard.md" in where.find(idx, topic)["Start here"]


def test_what_we_measure_is_there_and_every_session_is_told():
    """The page the finder names holds the rule, and AGENTS.md, read at every start, links to it."""
    page = (ROOT / "architecture/design/evals-standard.md").read_text(encoding="utf-8")
    part = page.split("## What we measure", 1)[1].split("\n## ", 1)[0]
    for word in ("NET = over - under - missed", "GROSS = over + under + missed", "**measured**", "**counted**", "**read**", "wrong with no question", "The house is the unit"):
        assert word in part, word
    for f in ("AGENTS.md", "requirements/briefs/TEMPLATE.md", "architecture/design/evals.md"):
        assert "evals-standard.md#what-we-measure" in (ROOT / f).read_text(encoding="utf-8"), f


def test_start_here_for_the_map_and_the_tech_golden_set(idx):
    assert where.find(idx, "map")["Start here"][0] == "architecture/ARCHITECTURE.md"
    assert where.find(idx, "tech golden")["Start here"][0] == "architecture/design/tech-golden.md"


def test_every_start_here_file_exists():
    """W1.156: a topic never points at a file that is gone."""
    for topic, files in where.TOPICS.items():
        for f in files:
            assert (ROOT / f).exists(), (topic, f)


def test_expected_set_starts_with_its_adr(idx):
    assert "decisions/0085-expected-set-in-our-terms.md" in where.find(idx, "expected set")["Start here"]


def test_a_test_uses_a_module_by_its_full_path(tmp_path):
    """W1.156: 'uses compare' meant any module named compare; now evals.compare and bim.compare are told apart."""
    r = _repo(tmp_path)
    (r / "bim").mkdir()
    (r / "bim" / "m.py").write_text('"""B."""\ndef walls():\n    pass\n')
    idx = index.build(r)
    tests = where.find(idx, "walls")["Tests"]
    assert tests[0].startswith("tests/test_m.py") and "uses evals.m" in tests[0] and "bim.m" not in tests[0]
    assert where.module_of("bim/reader/__init__.py") == "bim.reader"


def test_every_design_doc_says_where_it_is():
    docs = sorted((ROOT / "architecture" / "design").rglob("*.md"))
    assert docs
    for d in docs:
        assert "> Where am I:" in d.read_text(encoding="utf-8"), d


def test_agents_md_links_the_map():
    text = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert "architecture/ARCHITECTURE.md" in text and "python tools/where.py" in text


# ---------------------------------------------------------------- speed (W1.34): same answers, less work

import copy  # noqa: E402
import json  # noqa: E402
import subprocess  # noqa: E402

import index  # noqa: E402


def _repo(tmp_path):
    r = tmp_path / "repo"
    for p, t in {"architecture/flows.md": "| Code | Doc |\n|---|---|\n| `evals/` | `architecture/a.md` |\n",
                 "architecture/a.md": "# A\n## Walls\n", "evals/m.py": '"""M."""\ndef walls():\n    """W."""\n',
                 "tests/test_m.py": "from evals import m\ndef test_walls():\n    m.walls()\n",
                 "decisions/0001-x.md": "# 0001. X\nStatus: accepted\n", ".gitignore": "index.json\n"}.items():
        (r / p).parent.mkdir(parents=True, exist_ok=True)
        (r / p).write_text(t)
    subprocess.run(["git", "init", "-q"], cwd=r, check=True)
    return r


def test_an_incremental_build_is_the_full_build(tmp_path):
    r = _repo(tmp_path)
    full = index.build(r)
    assert index.build(r, prev=full) == full
    (r / "evals" / "m.py").write_text('"""M2."""\ndef floors():\n    pass\n')
    stale = copy.deepcopy(full)
    stale["modules"]["evals/m.py"]["doc"] = "kept only if the hash were the same"
    assert index.build(r, prev=stale) == index.build(r)
    assert index.build(r)["modules"]["evals/m.py"]["doc"] == "M2."
    assert index.build(r)["flow_docs"] == {"evals/m.py": ["architecture/a.md"]}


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
