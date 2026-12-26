"""The gates judge the checkout a command acts on (W4.3): a helper agent works in a worktree, while the live hook runs
from the main checkout (gates.ROOT here). Each rule has a must-refuse and a must-pass; the hook is fed JSON."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.gate_suite

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import gates  # noqa: E402
import review  # noqa: E402
from tests.gitinit import git_init  # noqa: E402

MAIN, HELPER = "claude/manager-w1.1", "claude/builder-w1.5"
HEREDOC = "git commit -F - <<'E'\nW1.5: x\n\nbody\nE"


def g(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True).stdout.strip()


def change(repo, name="a.py", text="x = 2\n", msg="W1.5: change"):
    (repo / name).parent.mkdir(parents=True, exist_ok=True)
    (repo / name).write_text(text)
    g(repo, "add", "-A")
    g(repo, "commit", "-q", "-m", msg)


@pytest.fixture
def two(tmp_path, monkeypatch):
    """(main checkout, worktree inside it, the reviews that ran). Reviews say ship unless `verdicts` holds others."""
    main, wt = tmp_path / "main", tmp_path / "main" / ".claude" / "worktrees" / "agent-1"
    git_init(main)
    g(main, "config", "user.email", "t@example.com")
    g(main, "config", "user.name", "t")
    (main / ".gitignore").write_text(".claude/worktrees/\n")
    change(main, "tools/gates.py", "g = 1\n", "W0.1: start")
    g(main, "update-ref", "refs/remotes/origin/main", "HEAD")
    g(main, "checkout", "-q", "-b", MAIN)
    g(main, "worktree", "add", "-q", "-b", HELPER, str(wt))
    (tmp_path / "other").mkdir()
    git_init(tmp_path / "other")
    monkeypatch.setattr(gates, "ROOT", main)
    monkeypatch.setattr(gates, "where_asked", lambda sid: True)
    monkeypatch.setattr(gates, "unopened", lambda *a: [])
    ran, verdicts = [], []

    def run_review(cwd, branch, base, timeout):
        ran.append(branch)
        v = verdicts.pop(0) if verdicts else "ship"
        return {"tree": review.review_tree(cwd), "branch": branch, "verdict": v, "created": f"2026-12-26T10:{len(ran):02}",
                "findings": [{"file": "a.py", "problem": "wrong", "fix": "f"}] if v == "fix first" else []}
    monkeypatch.setattr(gates, "run_review", run_review)
    monkeypatch.setattr(gates, "run_pytest", lambda cwd, timeout, gate_suite=True: None)
    return main, wt, ran, verdicts


def bash(cwd, cmd, sid="s1"):
    return gates.hook(json.dumps({"session_id": sid, "agent_id": "a1", "cwd": str(cwd), "tool_name": "Bash",
                                  "tool_input": {"command": cmd}}))


def edit(cwd, path):
    return gates.hook(json.dumps({"session_id": "s1", "cwd": str(cwd), "tool_name": "Edit",
                                  "tool_input": {"file_path": str(path)}}))


# ---------- push ----------

PUSH = "git push -u origin HEAD"


@pytest.mark.parametrize("cmd,where", [(PUSH, "wt"), ("cd {wt} && " + PUSH, "main"), (f"git push origin {HELPER}", "wt"),
                                       ("cd {wt}/tools && " + PUSH, "main"), (PUSH, "wt/tools")])
def test_a_worktree_push_is_judged_on_the_worktree(two, cmd, where, capsys):
    main, wt, ran, verdicts = two
    before = g(main, "rev-parse", "HEAD")
    cmd, cwd = cmd.replace("{wt}", str(wt)), Path(where.replace("wt", str(wt)).replace("main", str(main), 1)
                                                  if where == "main" else where.replace("wt", str(wt)))
    change(wt)
    verdicts += ["fix first"]
    assert bash(cwd, cmd) == 2                                         # not reviewed yet, and the review refuses it
    assert ran == [HELPER] and "fix first" in capsys.readouterr().err
    change(wt, text="x = 3\n")
    assert bash(cwd, cmd) == 0 and ran == [HELPER] * 2                 # ship
    assert bash(cwd, cmd) == 0 and ran == [HELPER] * 2                 # the record counts: no second review
    assert g(wt, "log", "-1", "--format=%s").startswith("W1.5: review record")
    assert g(main, "rev-parse", "HEAD") == before and not (main / "reviews").exists()


def test_a_worktree_push_gets_the_commit_checks_and_pytest(two, monkeypatch, capsys):
    main, wt, ran, _ = two
    change(wt, msg="no id")
    assert bash(wt, PUSH) == 2 and "item ID" in capsys.readouterr().err
    g(wt, "commit", "-q", "--amend", "-m", "W1.5: gate file")
    change(wt, "tools/gates.py", "g = 2\n")
    assert bash(wt, PUSH) == 2 and "gate files change only" in capsys.readouterr().err
    g(wt, "reset", "-q", "--hard", "HEAD~1")
    monkeypatch.setattr(gates, "run_pytest", lambda cwd, timeout, gate_suite=True: f"pytest failed: {(cwd / 'a.py').read_text()}")
    assert bash(wt, PUSH) == 2 and "x = 2" in capsys.readouterr().err  # the worktree's own HEAD is tested
    assert ran == []


def test_the_main_checkout_is_judged_as_before(two, capsys):
    main, wt, ran, _ = two
    change(wt, msg="no id")                                            # the helper's work is not the manager's
    change(main, text="x = 5\n", msg="W1.1: mine")
    assert bash(main, PUSH) == 0 and ran == [MAIN]
    assert bash(main, f"cd {main} && {PUSH}") == 0
    assert bash(main, f"git log --oneline -1 && {PUSH} 2>&1 | tail -3") == 0
    assert gates.hook(json.dumps({"tool_name": "Bash", "tool_input": {"command": PUSH}})) == 0     # no cwd in the input
    assert bash(main, f"git push origin {HELPER}") == 2                # another branch, not judged from here
    g(main, "checkout", "-q", "--detach", "origin/main")
    assert bash(main, PUSH) == 2 and "detached" in capsys.readouterr().err


def test_two_fix_first_stop_the_branch_from_every_folder(two, capsys):
    main, wt, ran, verdicts = two
    verdicts += ["fix first", "fix first"]
    change(wt)
    assert bash(wt, PUSH) == 2
    change(wt, text="x = 3\n")
    assert bash(main, f"cd {wt} && {PUSH}") == 2 and "failed twice" in capsys.readouterr().err
    change(wt, text="x = 4\n")
    for cwd, cmd in ((wt, PUSH), (main, f"cd {wt} && {PUSH}")):
        assert bash(cwd, cmd) == 2 and "failed twice" in capsys.readouterr().err
    g(wt, "checkout", "-q", "--detach")
    g(main, "checkout", "-q", HELPER)                                  # the same branch, now in the main checkout
    assert bash(main, PUSH) == 2 and "failed twice" in capsys.readouterr().err
    assert ran == [HELPER] * 2
    g(main, "checkout", "-q", MAIN)
    change(main, text="x = 9\n", msg="W1.1: mine")
    assert bash(main, PUSH) == 0                                       # another branch is not stopped by it


@pytest.mark.parametrize("cmd", [
    "cd {wt}; git push", "cd {wt}\ngit push", "cd {wt} && git status; git push", "cd {wt} & git push",
    "cd {wt} && git status & git push", "cd {wt} && git log push; git push", "sudo -D {wt} git push", "cd {wt} && cd {main} && git push", "cd .claude/worktrees/agent-1 && git push",
    "git status && cd {main} && git push", "(cd {wt} && git push)", "bash -c 'cd {wt} && git push'",
    "pushd {wt} && git push", "git -C {wt} push", "git --git-dir={wt}/.git push", "GIT_DIR={wt}/.git git push",
    "env -C {wt} git push", "env GIT_DIR={wt}/.git git push", "cd {other} && git push", "cd {main}/nowhere && git push",
    "cd $HOME && git push", "cd {main}/../main && git push", "cd {wt} && git push && git push"])
def test_a_push_beside_any_other_change_of_folder_is_refused(two, cmd):
    main, wt, ran, _ = two
    change(wt)
    change(main, text="x = 5\n", msg="W1.1: mine")
    assert bash(main, cmd.format(wt=wt, main=main, other=main.parent / "other")) == 2
    assert ran == []


def test_a_push_from_inside_the_git_folder_of_a_worktree_is_judged_on_its_branch(two):
    main, wt, ran, _ = two
    change(wt, msg="no id")
    assert bash(main / ".git" / "worktrees" / "agent-1", PUSH) == 2 and ran == []


# ---------- commit ----------

@pytest.mark.parametrize("cmd", ["git commit -m 'W1.5: x'", HEREDOC])
def test_a_commit_is_judged_in_the_worktree(two, cmd, capsys):
    main, wt, _, _ = two
    (gates.git_dir() / "hooks").mkdir(exist_ok=True)
    (gates.git_dir() / "hooks" / "commit-msg").write_text("gates.py")
    (wt / "a.py").write_text("x = 3\n")
    for cwd, c in ((wt, cmd), (main, f"cd {wt} && {cmd}")):
        assert bash(cwd, c) == 0
    (wt / "plan.pdf").write_text("x")
    for cwd, c in ((wt, cmd), (main, f"cd {wt} && {cmd}")):
        assert bash(cwd, c) == 2 and "plan.pdf" in capsys.readouterr().err
    assert bash(main, "git commit -m 'W1.1: x'") == 0                  # the helper's file does not stop the manager
    (wt / "plan.pdf").unlink()
    (main / "plan.pdf").write_text("x")
    assert bash(wt, cmd) == 0 and bash(main, "git commit -m 'W1.1: x'") == 2


def test_a_merge_in_one_checkout_does_not_loosen_the_other(two, capsys):
    main, wt, _, _ = two
    (wt / "reviews").mkdir()
    (wt / "reviews" / "x.json").write_text("{}")
    g(wt, "add", "-A")
    (main / ".git" / "MERGE_HEAD").write_text(g(main, "rev-parse", "HEAD") + "\n")
    assert bash(wt, "git commit -m 'W1.5: x'") == 2 and "reviews/" in capsys.readouterr().err
    (main / ".git" / "MERGE_HEAD").unlink()
    (main / ".git" / "worktrees" / "agent-1" / "MERGE_HEAD").write_text(g(main, "rev-parse", "HEAD") + "\n")
    assert bash(wt, "git commit -m 'W1.5: x'") == 0                    # its own merge brings records in


def test_a_real_merge_in_a_worktree_brings_records_and_a_hand_written_one_is_refused(two):
    main, wt, _, _ = two
    change(main, "reviews/m.json", "{}", "W1.1: review record")
    change(wt)

    def refused():                                                     # the live hook, then the git pre-commit hook
        with gates.judging(wt):
            return bash(wt, "git commit -m 'Merge main'") == 2, bool(gates.files_check(staged_only=True))
    (wt / "reviews").mkdir()
    (wt / "reviews" / "mine.json").write_text("{}")
    g(wt, "add", "-A")
    assert refused() == (True, True)
    g(wt, "rm", "-q", "-f", "reviews/mine.json")
    g(wt, "merge", "-q", "--no-commit", "--no-ff", MAIN)
    assert (wt / "reviews" / "m.json").is_file() and refused() == (False, False)


# ---------- gate files ----------

def test_a_gate_file_is_judged_by_the_checkout_it_is_in(two, capsys):
    main, wt, _, _ = two
    for cwd in (main, wt):
        for path in (wt / "tools/gates.py", main / "tools/gates.py", wt / "reviews/x.json", main / ".git/bt-opened.log",
                     wt / ".claude/settings.json"):
            assert edit(cwd, path) == 2, path
            assert bash(cwd, f"rm {path}") == 2, path
            assert bash(cwd, f"echo x > {path}") == 2, path
        assert edit(cwd, wt / "a.py") == 0 and bash(cwd, f"rm {wt}/a.py") == 0
    g(wt, "checkout", "-q", "-b", "claude/gates-w1.5")
    for cwd in (main, wt):                                             # each folder keeps its own branch's rule
        assert edit(cwd, wt / "tools/gates.py") == 0 and bash(cwd, f"rm {wt}/tools/gates.py") == 0
        assert edit(cwd, main / "tools/gates.py") == 2 and bash(cwd, f"rm {main}/tools/gates.py") == 2
        assert edit(cwd, wt / "reviews/x.json") == 2


@pytest.mark.parametrize("cwd,cmd", [
    ("wt", "rm tools/gates.py"), ("wt/tools", "rm gates.py"), ("main", "cd {wt} && rm tools/gates.py"),
    ("main", "cd {wt}/tools && rm gates.py"), ("wt", "git checkout -- tools/gates.py"), ("wt", "rm ../../../tools/gates.py"),
    ("main", "git -C {wt} restore tools/gates.py"), ("main", "(cd .claude/worktrees/agent-1; rm tools/gates.py)")])
def test_a_shell_write_to_a_gate_file_is_seen_in_a_worktree(two, cwd, cmd):
    main, wt, _, _ = two
    g(main, "checkout", "-q", "-b", "claude/gates-w1.1" if "../" not in cmd else "claude/x-w1.1")
    at = main if cwd == "main" else Path(cwd.replace("wt", str(wt)))
    assert bash(at, cmd.format(wt=wt)) == 2
    assert bash(at, cmd.format(wt=wt).replace("gates.py", "notes.py")) == 0


def test_code_and_scripts_are_judged_in_the_worktree(two):
    main, wt, _, _ = two
    code = "python3 -c \"open('{}tools/gates.py', 'w')\""
    (wt / "go.sh").write_text("git push\n")
    for cwd in (main, wt):
        assert bash(cwd, code.format("")) == 2 and bash(cwd, code.format(f"{wt}/")) == 2
        assert bash(cwd, f"bash {wt}/go.sh") == 2
    assert bash(wt, "bash go.sh") == 2 and bash(main, f"cd {wt} && bash go.sh") == 2
    g(wt, "checkout", "-q", "-b", "claude/gates-w1.5")
    for cwd in (main, wt):                                             # code can build any path: main's rule holds too
        assert bash(cwd, code.format("")) == 2 and bash(cwd, code.format(f"{main}/")) == 2
    g(main, "checkout", "-q", "-b", "claude/gates-w1.1")
    for cwd in (main, wt):
        assert bash(cwd, code.format("")) == 0 and bash(cwd, code.format(f"{wt}/")) == 0


@pytest.mark.parametrize("path", ["d+'/tools/gates.py'", "f'{d}/tools/gates.py'", "'%s/tools/gates.py' % d",
                                  "os.path.join(d, 'tools/gates.py')", "d+'/reviews/x.json'", "f'{d}/reviews/x.json'"])
@pytest.mark.parametrize("branch", ["claude/builder-w1.6", "claude/gates-w1.6"])
def test_code_that_builds_a_path_to_a_gate_file_is_refused(two, path, branch):
    main, wt, _, _ = two
    g(wt, "checkout", "-q", "-b", branch)
    for cwd in (main, wt):
        assert bash(cwd, f'python3 -c "open({path}, chr(119))"') == 2


def test_a_call_from_no_repo_or_another_repo_is_judged_as_the_main_checkout(two):
    main, wt, _, _ = two
    for cwd in (main.parent, main.parent / "other", main / "gone"):
        assert bash(cwd, "ls ~nobody-here; touch ~nobody-here/x") == 0
        assert bash(cwd, "rm tools/gates.py") == 2 and bash(cwd, "git commit -m 'no id'") == 2


def test_where_first_holds_across_checkouts(two, monkeypatch):
    main, wt, _, _ = two
    monkeypatch.setattr(gates, "where_asked", lambda sid: False)
    for cwd in (main, wt):
        assert edit(cwd, wt / "a.py") == 2 and edit(cwd, main / "a.py") == 2
        assert edit(cwd, main.parent / "notes.md") == 0


# ---------- stop ----------

def test_stop_looks_at_the_main_checkout_and_at_the_cwd(two, capsys):
    main, wt, _, _ = two
    gates.session_start(json.dumps({"session_id": "s9"}))
    for f in (gates.git_dir() / "hooks").glob("*"):
        f.unlink()

    def stop(cwd):
        return gates.stop(json.dumps({"session_id": "s9", "cwd": str(cwd)}))
    assert stop(wt) == 0
    change(wt)
    assert stop(main) == 0
    assert stop(wt) == 2 and HELPER in capsys.readouterr().err
    g(wt, "reset", "-q", "--hard", "HEAD~1")
    change(main, text="x = 7\n", msg="W1.1: mine")
    assert stop(wt) == 2 and MAIN in capsys.readouterr().err           # leaving the folder does not hide it


def test_the_reviewer_is_the_one_beside_the_running_gate():
    assert gates.REVIEWER == Path(gates.__file__).resolve().parent / "review.py"
