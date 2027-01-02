"""Specs in sync (W1.12, ADR 0005 s4): the flow map, the sync gate (picture hashes, path-scoped drift), the code map
(tools/index.py) and tools/where.py."""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.gate_suite   # the push gate runs these only when a gate file changes; CI always

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))
import gates  # noqa: E402
import index  # noqa: E402
import where  # noqa: E402
from test_gates import ODD, change, fake_review, g, push, repo  # noqa: E402,F401

FLOWS = """# map

| Code path | Flow doc |
|---|---|
| `lib/` | `docs/lib.md` |
| `lib/special.py` | `docs/special.md` |
"""


def sync_repo(r, monkeypatch):
    """The fixture repo with a flow map on main: lib/ -> docs/lib.md, lib/special.py -> docs/special.md."""
    for p, t in {"architecture/flows.md": FLOWS, "docs/lib.md": "# lib\n", "docs/special.md": "# sp\n",
                 "lib/x.py": "x = 1\n", "lib/y.py": "y = 1\n", "lib/special.py": "s = 1\n"}.items():
        (r / p).parent.mkdir(parents=True, exist_ok=True)
        (r / p).write_text(t)
    g(r, "add", "-A")
    g(r, "commit", "-q", "-m", "W0.1: map")
    g(r, "update-ref", "refs/remotes/origin/main", "HEAD")
    monkeypatch.setattr(gates, "run_review", fake_review(["ship"] * 5))
    return r


# ---------- the map ----------

def test_file_row_beats_folder_row():
    rows = gates.flow_rows(FLOWS + "| `plugin/skills/*/core/` | `docs/core.md` |\n| `plugin/` | `docs/p.md` |\n")
    assert gates.docs_for("lib/special.py", rows) == ["docs/special.md"]
    assert gates.docs_for("lib/x.py", rows) == ["docs/lib.md"]
    assert gates.docs_for("lib", rows) == [] and gates.docs_for("other/x.py", rows) == []
    assert gates.docs_for("plugin/skills/a/core/r.py", rows) == ["docs/core.md", "docs/p.md"]   # either will do


def test_real_flow_map_is_honest():
    rows = gates.flow_rows((ROOT / gates.FLOW_MAP).read_text())
    assert len(rows) >= 10
    files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.splitlines()
    for code, doc in rows:
        assert (ROOT / doc).is_file(), doc
        assert any(gates.docs_for(f, [(code, doc)]) for f in files), f"row {code} matches no file"
        first_fence = re.search(r"(?m)^```(\w*)", (ROOT / doc).read_text())
        assert first_fence and first_fence.group(1) == "mermaid", f"{doc} must start with a Mermaid diagram"
    for doc in ("review-file.md", "loop.md", "bim.md", "model-calls.md", "evals.md"):
        assert f"architecture/design/{doc}" in {d for _, d in rows}
    assert gates.docs_for("tools/gates.py", rows) == ["architecture/design/gates.md"]
    assert gates.docs_for("takeoff/review.py", rows) == ["architecture/design/review-file.md"]


# ---------- drift, in the push gate and CI ----------

def test_drift_blocks_push_until_doc_or_waiver(repo, monkeypatch, capsys):
    sync_repo(repo, monkeypatch)
    base = g(repo, "rev-parse", "HEAD")
    change(repo, "lib/x.py", "x = 2\n", "W1.5: change x")
    probs = push(repo)
    assert len(probs) == 1 and "lib/x.py changed but its flow doc docs/lib.md did not" in probs[0]
    assert gates.ci(f"{base}..HEAD", "claude/builder-w1.5") == 1                 # CI agrees
    change(repo, "docs/lib.md", "# lib\nnew x\n", "W1.5: doc")
    assert push(repo) == []
    assert gates.ci(f"{base}..HEAD", "claude/builder-w1.5") == 0
    capsys.readouterr()


def test_names_git_quotes_are_still_in_sync(repo, monkeypatch):                          # W1.449
    sync_repo(repo, monkeypatch)
    change(repo, f"lib/{ODD}.py", "x = 2\n", "W1.5: change x")
    assert any("flow doc" in p for p in push(repo))
    (repo / "architecture/img").mkdir()
    change(repo, f"architecture/img/{ODD}.png", "x\n", "W1.5: a picture")
    assert any("no architecture/img/" in p for p in gates.picture_problems("HEAD"))


def test_file_row_doc_is_the_one_needed(repo, monkeypatch):
    sync_repo(repo, monkeypatch)
    change(repo, "lib/special.py", "s = 2\n", "W1.5: special")
    change(repo, "docs/lib.md", "# lib\nmore\n", "W1.5: wrong doc")
    probs = push(repo)
    assert len(probs) == 1 and "docs/special.md" in probs[0]


def _joins(r, monkeypatch, own: dict, mains: dict):
    """A branch that is pushed with a change of its own, then main moves on, then the branch joins it. What it had pushed before."""
    sync_repo(r, monkeypatch)
    branch = g(r, "rev-parse", "--abbrev-ref", "HEAD")
    g(r, "branch", "-f", "main", "HEAD")
    change(r, "own.txt", "own\n", "W1.5: own")
    before = g(r, "rev-parse", "HEAD")
    for name, text in own.items():
        change(r, name, text, "W1.5: own code")
    g(r, "checkout", "-q", "main")
    for name, text in mains.items():
        change(r, name, text, "W1.6: main's, with its reason\n\nDocs: no change, because of a local name")
    g(r, "update-ref", "refs/remotes/origin/main", "HEAD")
    g(r, "checkout", "-q", branch)
    g(r, "merge", "-q", "--no-ff", "-m", "W1.5: main joined", "main")
    return before


def _drift(before):
    commits = gates._git("rev-list", "--reverse", f"{before}..HEAD", *gates.not_on_main("claude/x")).split()
    return gates.sync_problems(before, "HEAD", commits)


def test_a_join_of_main_needs_no_page_for_what_main_changed(repo, monkeypatch):             # W1.590: it made a push run red
    assert _drift(_joins(repo, monkeypatch, {}, {"lib/x.py": "x = 2\n"})) == []


def test_what_the_branch_changed_still_needs_its_page_in_a_join(repo, monkeypatch):
    (one,) = _drift(_joins(repo, monkeypatch, {"lib/y.py": "y = 2\n"}, {"lib/x.py": "x = 2\n"}))
    assert one.startswith("lib/y.py changed")


def test_a_file_that_both_changed_is_the_branchs_too(repo, monkeypatch):
    before = _joins(repo, monkeypatch, {"lib/y.py": "y = 1\nz = 1\n"}, {"lib/x.py": "x = 2\n"})
    (repo / "lib/x.py").write_text("x = 3\n")
    g(repo, "add", "-A")
    g(repo, "commit", "-q", "--amend", "--no-edit")                       # changed inside the join
    assert sorted(p.split()[0] for p in _drift(before)) == ["lib/x.py", "lib/y.py"]


def test_a_pushed_change_that_is_taken_back_after_a_join_is_the_branchs(repo, monkeypatch):
    _joins(repo, monkeypatch, {"lib/y.py": "y = 2\n"}, {"lib/x.py": "x = 2\n"})
    pushed = g(repo, "rev-parse", "HEAD^1")                                 # with y changed, and main not joined yet
    change(repo, "lib/y.py", "y = 1\n", "W1.5: y as it was")
    (one,) = _drift(pushed)
    assert one.startswith("lib/y.py changed")                               # main never touched it, though it is as main has it


def test_on_main_itself_a_page_is_asked_for_as_ever(repo, monkeypatch):
    sync_repo(repo, monkeypatch)
    g(repo, "checkout", "-q", "-B", "main")
    before = g(repo, "rev-parse", "HEAD")
    change(repo, "lib/x.py", "x = 2\n", "W1.5: change x")
    g(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    assert len(gates.sync_problems(before, "HEAD", [g(repo, "rev-parse", "HEAD")])) == 1


def test_waiver_passes_and_is_logged(repo, monkeypatch, capsys):
    sync_repo(repo, monkeypatch)
    change(repo, "lib/x.py", "x = 3\n", "W1.5: rename a local\n\nDocs: no change, because only a local name changed")
    assert push(repo) == []
    log = (repo / ".git" / "bt-loop.log").read_text()
    assert "docs waiver" in log and "lib/x.py" in log and "only a local name changed" in log
    assert "docs waiver (logged)" in capsys.readouterr().err


def test_waiver_covers_only_the_paths_its_commit_touched(repo, monkeypatch):
    sync_repo(repo, monkeypatch)
    change(repo, "lib/x.py", "x = 4\n", "W1.5: x")
    change(repo, "lib/y.py", "y = 4\n", "W1.5: y\n\nDocs: no change, because it is a typo")
    probs = push(repo)
    assert len(probs) == 1 and probs[0].startswith("lib/x.py changed")


@pytest.mark.parametrize("msg", ["W1.5: x\n\nDocs: no change", "W1.5: x\n\nDocs: no change, because ",
                                 "W1.5: x\n\n  Docs: no change, because indented"])
def test_bad_waivers_do_not_count(repo, monkeypatch, msg):
    sync_repo(repo, monkeypatch)
    change(repo, "lib/x.py", "x = 5\n", msg)
    assert len(push(repo)) == 1


def test_map_row_naming_a_missing_doc_blocks(repo, monkeypatch):
    sync_repo(repo, monkeypatch)
    change(repo, "architecture/flows.md", FLOWS + "| `lib/z/` | `docs/gone.md` |\n", "W1.5: row")
    assert any("docs/gone.md" in p for p in push(repo))


def test_unmapped_paths_and_no_map_pass(repo, monkeypatch):
    monkeypatch.setattr(gates, "run_review", fake_review(["ship"]))
    change(repo, "a.py", "x = 7\n")                                           # no flows.md at all
    assert push(repo) == []


# ---------- picture hashes, no renderer ----------

def pic_commit(r, files):
    for p, t in files.items():
        (r / p).parent.mkdir(parents=True, exist_ok=True)
        (r / p).write_text(t)
    g(r, "add", "-A")
    g(r, "commit", "-q", "-m", "W1.5: pictures")


def test_picture_hashes(repo):
    dsl = "flowchart LR\n"
    good = f"{hashlib.sha256(dsl.encode()).hexdigest()}  architecture/source.mmd\n"
    pic_commit(repo, {"architecture/source.mmd": dsl, "architecture/img/context.svg": "<svg/>",
                      "architecture/img/context.src.sha256": good})
    assert gates.picture_problems("HEAD") == []
    pic_commit(repo, {"architecture/source.mmd": "flowchart TD\n"})          # source changed
    assert any("changed since the picture was made" in p for p in gates.picture_problems("HEAD"))
    pic_commit(repo, {"architecture/source.mmd": dsl, "architecture/img/c2.svg": "<svg/>"})   # no hash file
    assert gates.picture_problems("HEAD") == ["architecture/img/c2.svg: no architecture/img/c2.src.sha256 "
                                              "(the sha256 of its diagram source)"]
    pic_commit(repo, {"architecture/img/c2.src.sha256": "nonsense\n"})
    assert any("must be one line" in p for p in gates.picture_problems("HEAD"))
    pic_commit(repo, {"architecture/img/c2.src.sha256": good.replace("source.mmd", "gone.mmd")})
    assert any("not in the commit" in p for p in gates.picture_problems("HEAD"))
    pic_commit(repo, {"architecture/img/c2.src.sha256": good, "architecture/img/c3.src.sha256": good})
    assert gates.picture_problems("HEAD") == ["architecture/img/c3.src.sha256: no picture architecture/img/c3.svg "
                                              "or architecture/img/c3.png beside it"]


def test_stale_picture_blocks_push(repo, monkeypatch):
    monkeypatch.setattr(gates, "run_review", fake_review(["ship"]))
    pic_commit(repo, {"architecture/source.mmd": "w\n", "architecture/img/context.svg": "<svg/>",
                      "architecture/img/context.src.sha256": "0" * 64 + "  architecture/source.mmd\n"})
    assert any("render it again" in p for p in push(repo))


def test_real_repo_passes_the_sync_gate():
    assert gates.picture_problems("HEAD") == []


# ---------- code map and where.py ----------

def mini(tmp_path):
    r = tmp_path / "m"
    for p, t in {"tools/thing.py": '"""Thing."""\ndef make_widget():\n    """Makes one."""\n    return 1\n',
                 "tests/test_thing.py": "import thing\ndef test_widget():\n    assert thing.make_widget()\n",
                 "architecture/design/widgets.md": "# Widgets\n\n```mermaid\nflowchart LR\n```\n\n## How widgets work\n",
                 "architecture/flows.md": "| `tools/thing.py` | `architecture/design/widgets.md` |\n",
                 "decisions/0001-widgets.md": "# 0001. Widgets\n\nDate: x. Status: **accepted**.\n",
                 "local/secret.md": "# not indexed\n", ".gitignore": "local/\nindex.json\n"}.items():
        (r / p).parent.mkdir(parents=True, exist_ok=True)
        (r / p).write_text(t)
    g(r.parent, "init", "-q", str(r))
    return r


def test_index_is_deterministic_and_skips_ignored(tmp_path):
    r = mini(tmp_path)
    a, b = index.build(r), index.build(r)
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
    assert "local/secret.md" not in a["docs"]
    assert a["adrs"]["decisions/0001-widgets.md"] == {"title": "0001. Widgets", "status": "accepted"}
    assert a["modules"]["tools/thing.py"]["defs"][0] == {"name": "make_widget", "kind": "def", "line": 2, "end": 4,
                                                         "doc": "Makes one."}
    assert a["flows"] == [{"code": "tools/thing.py", "doc": "architecture/design/widgets.md"}]


def test_where_rebuilds_when_out_of_date_and_finds(tmp_path):
    r = mini(tmp_path)
    idx, rebuilt = where.load(r)
    assert rebuilt and (r / "index.json").is_file()
    assert where.load(r)[1] is False                                          # up to date: not rebuilt
    (r / "tools/thing.py").write_text((r / "tools/thing.py").read_text() + "def other():\n    pass\n")
    idx, rebuilt = where.load(r)
    assert rebuilt and any(d["name"] == "other" for d in idx["modules"]["tools/thing.py"]["defs"])
    out = where.render(where.find(idx, "widget"))
    assert "architecture/design/widgets.md" in out                            # flow doc of the matched code
    assert "tools/thing.py:2-4  def make_widget" in out
    assert "tests/test_thing.py" in out and "decisions/0001-widgets.md  (accepted)" in out
    assert "## How widgets work" in out
    assert where.render(where.find(idx, "zzzz")).startswith("nothing found")


def test_where_contract_topics_point_to_files_that_exist():
    empty = {"modules": {}, "flows": [], "docs": {}, "tests": {}, "adrs": {}}
    for topic, files in where.TOPICS.items():
        assert files and all((ROOT / f).is_file() for f in files), topic
        assert where.find(empty, topic)["Start here"] == files
    assert where.find(empty, "ifc")["Start here"][0] == "architecture/design/bim.md"
    assert where.find(empty, "zzzz")["Start here"] == []


def test_index_json_is_not_committed():
    assert "index.json" in (ROOT / ".gitignore").read_text().split()


def test_agents_md_says_run_where_first():
    assert "python tools/where.py" in (ROOT / "AGENTS.md").read_text()


# ---------- fails closed when git fails ----------

def test_bad_base_blocks(repo, monkeypatch):
    sync_repo(repo, monkeypatch)
    change(repo, "lib/x.py", "x = 8\n", "W1.5: x")
    probs = gates.sync_problems("f" * 40, "HEAD", [g(repo, "rev-parse", "HEAD")])
    assert len(probs) == 1 and probs[0].startswith("sync gate could not read git: ")


def test_bad_head_blocks_even_without_a_map(repo):
    probs = gates.sync_problems(g(repo, "rev-parse", "HEAD"), "f" * 40, [])
    assert len(probs) == 1 and probs[0].startswith("sync gate could not read git: ")


def test_git_crash_in_diff_blocks(repo, monkeypatch):
    sync_repo(repo, monkeypatch)
    change(repo, "lib/x.py", "x = 9\n", "W1.5: x")
    real = gates._git

    def broken(*args, **kw):
        if args[0] == "diff":
            if kw.get("check"):
                raise RuntimeError("git diff failed: boom")
            return ""
        return real(*args, **kw)
    monkeypatch.setattr(gates, "_git", broken)
    assert gates.sync_problems(g(repo, "rev-parse", "HEAD~1"), "HEAD", []) == [
        "sync gate could not read git: git diff failed: boom"]


def test_blob_tells_absent_from_git_failure(repo):
    assert gates._blob("HEAD", "a.py") == b"x = 1\n"
    assert gates._blob("HEAD", "architecture/flows.md") is None             # absent: no map, nothing to check
    with pytest.raises(RuntimeError):
        gates._blob("f" * 40, "a.py")
