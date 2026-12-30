"""At most four pieces of measuring work open (W1.459, ADR 0214): counted on a real little origin, no network."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

pytestmark = pytest.mark.gate_suite   # tests of the gate itself, as tests/test_gates.py

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import gates  # noqa: E402
from tests.gitinit import git_init  # noqa: E402

OLD = "2026-12-29T10:00:00Z"


def g(repo, *args, when=None):
    env = os.environ | ({"GIT_COMMITTER_DATE": when, "GIT_AUTHOR_DATE": when} if when else {})
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True, env=env).stdout.strip()


@pytest.fixture
def repo(tmp_path, monkeypatch):
    origin, r = tmp_path / "origin.git", tmp_path / "repo"
    subprocess.run(["git", "init", "-q", "--bare", str(origin)], check=True)
    git_init(r)
    g(r, "config", "user.email", "t@example.com")
    g(r, "config", "user.name", "t")
    g(r, "remote", "add", "origin", str(origin))
    for n in ("bim/a.py", "docs.md"):
        (r / n).parent.mkdir(parents=True, exist_ok=True)
        (r / n).write_text("x\n")
    g(r, "add", "-A")
    g(r, "commit", "-q", "-m", "W0.1: start", when=OLD)
    g(r, "push", "-q", "origin", "HEAD:refs/heads/main")
    g(r, "fetch", "-q", "origin", "+refs/heads/main:refs/remotes/origin/main")
    monkeypatch.setattr(gates, "ROOT", r)
    return r


def branch(repo, name, path="bim/a.py", when=None, up=True, msg="W1.1: work"):
    g(repo, "checkout", "-q", "-B", name, "refs/remotes/origin/main")
    (repo / path).parent.mkdir(parents=True, exist_ok=True)
    (repo / path).write_text(name)
    g(repo, "add", "-A")
    g(repo, "commit", "-q", "-m", msg, when=when or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(max(time.time(), gates.OPEN_SINCE + 60))))
    if up:
        g(repo, "push", "-q", "origin", f"HEAD:refs/heads/{name}")


def full(repo):
    for k in range(1, 5):
        branch(repo, f"claude/bim-w1.{k}")


def test_only_new_unmerged_branches_that_measure_are_counted(repo):
    branch(repo, "claude/bim-w1.1")
    branch(repo, "claude/saved-w1.2", path="proto/w1/x.py")        # parked is still open
    branch(repo, "claude/screen-w1.3", path="docs.md")             # not measuring
    branch(repo, "claude/bim-w1.4", when=OLD)                      # one of the old ones
    branch(repo, "claude/bim-w1.5", up=False)                      # not on GitHub
    assert gates.open_work() == ["claude/bim-w1.1", "claude/saved-w1.2"]


def test_merged_or_dropped_frees_the_place(repo):
    full(repo)
    g(repo, "push", "-q", "origin", "claude/bim-w1.1:refs/heads/main")
    g(repo, "push", "-q", "origin", "--delete", "claude/bim-w1.2")
    assert gates.open_work() == ["claude/bim-w1.3", "claude/bim-w1.4"]


def test_a_fifth_branch_is_refused_whatever_its_name(repo):
    full(repo)
    for name in ("claude/bim-w1.5", "claude/screen-w1.5"):
        branch(repo, name, up=False)
        assert "limit is 4" in gates.push_gate(gates.Call("git:push", []), time.monotonic())[0]


def test_unfinished_work_can_always_be_saved_and_holds_its_place(repo):
    full(repo)
    for name in ("claude/saved-w1.4", "claude/saved-w1.5"):
        branch(repo, name, up=False)
        assert gates.push_slot_problem(name) is None
        g(repo, "push", "-q", "origin", f"HEAD:refs/heads/{name}")
    assert gates.pieces(gates.open_work()) == ["W1.1", "W1.2", "W1.3", "W1.4", "W1.5"]     # W1.4 and its saved copy are one
    branch(repo, "claude/bim-w1.6", up=False)
    assert "limit is 4" in gates.push_slot_problem("claude/bim-w1.6")


@pytest.mark.parametrize(("name", "piece"), [
    ("claude/bim-w1.4", "W1.4"), ("claude/saved-w1.4-joined", "W1.4"), ("claude/bim-w1.206c", "W1.206c"), ("claude/p12-x", "P12"),
    ("claude/saved-p12-x", "P12"), ("claude/walls-fix", "walls-fix"), ("claude/saved-walls-fix", "walls-fix")])
def test_a_branch_and_its_saved_copy_are_one_piece(name, piece):
    assert gates.piece_of(name) == piece


def test_an_open_piece_and_other_work_always_go_on(repo):
    full(repo)
    g(repo, "commit", "-q", "--allow-empty", "-m", "W1.4: more")
    assert gates.push_slot_problem("claude/bim-w1.4") is None
    branch(repo, "claude/screen-w1.5", path="docs.md", up=False)
    assert gates.push_slot_problem("claude/screen-w1.5") is None


def test_an_old_branch_picked_up_again_needs_a_place(repo):
    branch(repo, "claude/bim-w1.6", when=OLD)
    full(repo)
    g(repo, "checkout", "-q", "claude/bim-w1.6")
    g(repo, "commit", "-q", "--allow-empty", "-m", "W1.6: again")
    assert "limit is 4" in gates.push_slot_problem("claude/bim-w1.6")


@pytest.mark.parametrize(("path", "refused"), [("docs.md", False), ("bim/a.py", True)])
def test_a_clone_of_one_branch_one_commit_deep_is_judged_the_same(repo, tmp_path, monkeypatch, path, refused):
    full(repo)
    branch(repo, "claude/new-w1.5", path="notes.md")
    clone = tmp_path / "clone"
    url = (tmp_path / "origin.git").as_uri()
    subprocess.run(["git", "clone", "-q", "--depth", "1", "--single-branch", "-b", "claude/new-w1.5", url, str(clone)], check=True)
    g(clone, "config", "user.email", "t@example.com")
    g(clone, "config", "user.name", "t")
    (clone / path).write_text("changed")
    g(clone, "commit", "-q", "-am", "W1.5: change")
    monkeypatch.setattr(gates, "ROOT", clone)
    assert bool(gates.push_slot_problem("claude/new-w1.5")) == refused


def test_a_save_over_the_limit_is_kept_and_gives_no_place(repo):
    full(repo)
    branch(repo, "claude/saved-w1.5")
    assert gates.push_slot_problem("claude/saved-w1.5") is None
    assert "limit is 4" in gates.session_problem("Work: measuring, W1.5")
    branch(repo, "claude/bim-w1.5", up=False)
    assert "limit is 4" in gates.push_slot_problem("claude/bim-w1.5")
    assert gates.session_problem("Work: measuring, W1.4") is None


def test_github_out_of_reach_blocks(repo):
    branch(repo, "claude/bim-w1.5", up=False)
    g(repo, "remote", "set-url", "origin", str(repo / "nowhere"))
    with pytest.raises(gates.Block, match="cannot read the branches"):
        gates.push_slot_problem("claude/bim-w1.5")


def test_a_github_that_hangs_blocks_well_before_the_hook_is_killed(repo, monkeypatch):
    real = gates._git

    def hangs(*args, **kw):
        if args[0] == "fetch":
            raise subprocess.TimeoutExpired("git fetch", 60)
        return real(*args, **kw)
    monkeypatch.setattr(gates, "_git", hangs)
    with pytest.raises(gates.Block, match="cannot read the branches"):
        gates.session_problem("Work: measuring, W1.1")
    hooks = json.loads((Path(__file__).resolve().parents[1] / ".claude" / "settings.json").read_text())["hooks"]["PreToolUse"]
    assert [h["hooks"][0]["timeout"] for h in hooks if "create_session" in h["matcher"]] == [600]     # one git call: 60 s at most


@pytest.mark.parametrize("prompt", [None, "", "You are a developer.", "Work: measuring", "Work: other", "Work: other, ", "Homework: other, x"])
def test_a_session_that_does_not_say_its_work_is_refused(repo, prompt):
    assert "Work: measuring" in gates.session_problem(prompt)


def test_other_work_opens_a_session_when_all_places_are_taken(repo):
    full(repo)
    assert gates.session_problem("You are a developer.\nWork: other, the progress screen\n") is None
    assert "limit is 4" in gates.session_problem("Work: measuring, W1.5")
    assert "limit is 4" in gates.session_problem("Work: measuring, P12")
    assert gates.session_problem("Work: measuring, W1.4") is None          # a second session on an open piece


def test_the_hook_refuses_the_session(repo, monkeypatch, capsys):
    monkeypatch.setattr(gates, "big_picture", lambda *a: [])
    data = {"session_id": "s", "tool_name": "mcp__claude-code-remote__create_session", "tool_input": {"prompt": "hello"}, "cwd": str(repo)}
    assert gates.hook(json.dumps(data)) == 2
    assert "Work: other" in capsys.readouterr().err
    data["tool_input"]["prompt"] = "Work: other, a look at the docs"
    assert gates.hook(json.dumps(data)) == 0
