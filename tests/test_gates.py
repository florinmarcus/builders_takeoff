"""Gates (W1.1, W1.8): fail closed, commit gate bypass shapes, blocked files, gate files, push gate, Stop, CI."""
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

pytestmark = pytest.mark.gate_suite   # the push gate runs these only when a gate file changes; CI always

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gates  # noqa: E402
import review  # noqa: E402
from tests.gitinit import git_init, git_version  # noqa: E402
from tests import shell  # noqa: E402


def hook(cmd=None, **kw):
    data = {"tool_name": "Bash", "tool_input": {"command": cmd}} if cmd is not None else kw
    return gates.hook(json.dumps(data))


def kinds(cmd):
    calls, probs = gates.find_calls(cmd)
    return [c.kind for c in calls], probs


# ---------- messages and files ----------

def test_message_ids():
    for ok in ["W1.2: add skill", "P3: fix", "W1.2, P4: both", "W1.6b: part", "Merge branch x", "Work plan: add W2",
               "Review: review record abc (ship)"]:
        assert gates.message_ok(ok) is None, ok
    for bad in ["add skill", "w1.2: lower", "W1: no item", ""]:
        assert gates.message_ok(bad), bad


def test_blocked_files():
    for bad in ["drawings/plan.pdf", "x/House.DWG", "samples/notes.md", "context/scan.png", "takeoff.xlsx",
                "plugin/icon.png", "plugin/assets/icon.png", "out/review.v3.json", "jobs/review.md", "review.csv", "data/prices.csv",
                "evals/lines.csv", "x/evals/scores.csv"]:
        assert gates.file_problem(bad), bad
    for ok in ["architecture/img/arch.png", "README.md", "examples/x/review.v1.json",
               "examples/x/review.md", "examples/x/review.csv", "tests/data/a.csv", "takeoff/review.py",
               "takeoff/review.schema.v0.json", "evals/scores.csv", "evals/totals.csv"]:
        assert gates.file_problem(ok) is None, ok


def test_blocked_list_is_one_list_and_loop_md_agrees():
    loop = (ROOT / "architecture" / "design" / "loop.md").read_text()
    doc = gates.__doc__
    tokens = sorted(gates.BLOCKED_EXT | gates.IMAGE_EXT) + list(gates.OUTPUT_NAMES[:-1]) + [
        "samples/", *gates.IMAGE_OK_DIRS, *gates.OUTPUT_OK_DIRS, *gates.LEDGERS]
    for t in tokens:
        assert t in doc, f"{t} missing from the gates.py docstring"
        assert t in loop, f"{t} missing from loop.md"


def test_secrets():
    key = "AKIA" + "ABCDEFGHIJKLMNOP"
    assert gates.secret_problem("a.py", f"k = '{key}'")
    assert gates.secret_problem("a.py", "password = " + "'hunter2hunter2'")
    assert gates.secret_problem("a.py", "password = os.environ['X']") is None


def test_gate_paths_agree_with_review_runner():
    assert gates.GATE_PATHS == review.GATE_FILES


# ---------- fail closed ----------

@pytest.mark.parametrize("stdin", ["not json", "[]", "{}", '{"tool_name": "Bash", "tool_input": {}}',
                                   '{"tool_name": "Bash", "tool_input": {"command": 3}}',
                                   '{"tool_name": "Write", "tool_input": {}}'])
def test_bad_stdin_blocks(stdin, capsys):
    assert gates.hook(stdin) == 2
    assert "Blocked" in capsys.readouterr().err


def test_crash_blocks(monkeypatch, capsys):
    def boom(argv):
        raise RuntimeError("kaput")
    monkeypatch.setattr(gates, "main", boom)
    assert gates.cli(["hook"]) == 2
    assert "kaput" in capsys.readouterr().err


def test_unclosed_quote_blocks():
    assert hook('git commit -m "W1.8: x') == 2


def test_other_commands_pass():
    assert hook("ls -la") == 0
    assert hook("grep -rn 'git push' docs | head") == 0
    assert hook("cat tools/gates.py") == 0
    assert gates.hook(json.dumps({"tool_name": "Read", "tool_input": {"file_path": "x"}})) == 0


# ---------- commit gate: bypass shapes from review 1 ----------

@pytest.mark.parametrize("cmd,kind", [
    ('bash -c "git commit -m bad"', "git:commit"),
    ("/usr/bin/git push", "git:push"),
    ('git --no-pager commit -m "x"', "git:commit"),
    ("git -C . -c a=b commit -m x", "git:commit"),
    ("echo hi && (cd x; git push)", "git:push"),
    ("echo $(git push)", "git:push"),
    ("echo `git push`", "git:push"),
    ("env A=1 timeout 5 git push", "git:push"),
    ("sudo -u me git push", "git:push"),
    ('sh -lc "eval git push"', "git:push"),
    ("A=1 git commit -m x", "git:commit"),
    ("cat <(git push)", "git:push"),
    ("x=1; git\\\n push", "git:push"),
])
def test_git_found_anywhere(cmd, kind):
    assert kind in kinds(cmd)[0]


def test_heredoc_message_body_is_not_a_command():
    cmd = "git commit -m \"$(cat <<'EOF'\nW1.8: gates (fail closed) 1) x\n\nthen git push it\nEOF\n)\""
    ks, _ = kinds(cmd)
    assert ks == ["git:commit"]
    call = gates.find_calls(cmd)[0][0]
    assert gates.commit_message(call.args) == ("W1.8: gates (fail closed) 1) x\n\nthen git push it", None)


def test_interpreter_git_blocked():
    assert hook("python3 -c 'import os; os.system(\"git push\")'") == 2


def test_shell_script_file_is_read(tmp_path, monkeypatch):
    s = tmp_path / "s.sh"
    s.write_text("echo hi\ngit push\n")
    assert "git:push" in kinds(f"bash {s.as_posix()}")[0]       # bash eats C:\ backslashes (P117)


def test_git_alias_is_resolved(monkeypatch):
    monkeypatch.setattr(gates, "_git_aliases", lambda: {"ci": "commit", "sh": "!git push"})
    assert "git:commit" in kinds("git ci -m x")[0]
    assert "git:push" in kinds("git sh")[0]
    assert "git:push" in kinds("git -c alias.p=push p")[0]


def test_commit_bad_message_blocks(monkeypatch):
    monkeypatch.setattr(gates, "files_check", lambda staged_only, branch=None: [])
    assert hook('bash -c "git commit -m bad"') == 2
    assert hook('git --no-pager commit -m "no id"') == 2
    assert hook('git add -A && git commit -m "W1.1: ok"') == 0
    assert hook('git commit --no-verify -m "W1.1: ok"') == 2
    assert hook('git -c core.hooksPath=/dev/null commit -m "W1.1: ok"') == 2


def test_commit_message_file(monkeypatch, tmp_path):
    monkeypatch.setattr(gates, "files_check", lambda staged_only, branch=None: [])
    bad, good = tmp_path / "bad.txt", tmp_path / "good.txt"
    bad.write_text("no id here\n")
    good.write_text("W1.8: fine\n\nbody\n")
    bad, good, tmp_path = bad.as_posix(), good.as_posix(), tmp_path.as_posix()   # as bash sees them (P117)
    assert hook(f"git commit -F {bad}") == 2
    assert hook(f"git commit --file={good}") == 0
    monkeypatch.setattr(gates, "commit_msg_hook_installed", lambda: False)
    assert hook(f"git commit -F {tmp_path}/missing.txt") == 2
    monkeypatch.setattr(gates, "commit_msg_hook_installed", lambda: True)
    assert hook(f"git commit -F {tmp_path}/missing.txt") == 0


# ---------- notes, plumbing, gh, gate files ----------

def test_notes_and_plumbing():
    assert hook("git notes add -m x HEAD") == 2
    assert hook("git notes --ref=reviews/x append -m y") == 2
    assert hook("git notes list") == 0
    assert hook("git update-ref refs/heads/x HEAD") == 2
    assert hook("git commit-tree abc -m x") == 2


@pytest.mark.parametrize("cmd", ["gh api -X PUT repos/o/r/pulls/3/merge", "gh api repos/o/r/contents/a.md -f x=1",
                                 "gh api --method=PATCH repos/o/r/git/refs/heads/main", "gh api -XPOST repos/o/r/merges",
                                 "gh pr merge 3"])
def test_gh_writes_blocked(cmd):
    assert hook(cmd) == 2


def test_gh_reads_pass():
    assert hook("gh api repos/o/r/contents/a.md") == 0
    assert hook("gh api repos/o/r/pulls/3/comments -f body=hi") == 0


# ---------- the gated merge into main (ADR 0011) ----------

SHA = "a" * 40
MERGE = f"gh api -X PUT repos/o/r/pulls/7/merge -f merge_method=merge"


def _pr(**kw):
    pr = {"state": "open", "base": {"ref": "main", "sha": "b" * 40, "repo": {"full_name": "o/r"}},
          "head": {"ref": "claude/modest-gates-qavxkg", "sha": SHA, "repo": {"full_name": "o/r"}}}
    for k, v in kw.items():
        pr[k] = v
    return pr


def _run(name, status="completed", conclusion="success", slug="github-actions"):
    return {"name": name, "status": status, "conclusion": conclusion, "app": {"slug": slug}}


GREEN = [_run("test"), _run("test"), _run("actionlint"), _run("cleanup", conclusion="skipped")]
HEAD_TREE = [{"path": "tools", "mode": "040000", "type": "tree", "sha": "1" * 40},
             {"path": "README.md", "mode": "100644", "type": "blob", "sha": "2" * 40},
             {"path": "reviews", "mode": "040000", "type": "tree", "sha": "3" * 40}]


def _rtree():
    """The review tree the merge gate must find for HEAD_TREE: without reviews/."""
    return gates.mktree_missing([f"{e['mode']} {e['type']} {e['sha']}\t{e['path']}" for e in HEAD_TREE
                                 if e["path"] != "reviews"])


def _content(rec) -> dict:
    return {"content": base64.b64encode(json.dumps(rec).encode()).decode()}


@pytest.fixture
def gh(monkeypatch, tmp_path):
    """Fake gh api GETs: state["pr"], state["files"], state["runs"]; state["fail"] names a path part that errors."""
    rtree = _rtree()
    state = {"pr": _pr(), "files": ["tools/x.py"], "runs": list(GREEN), "fail": None, "calls": [],
             "record": _content({"verdict": "ship", "tree": rtree}), "rtree": rtree, "truncated": False}

    def fake(path):
        state["calls"].append(path)
        if state["fail"] and state["fail"] in path:
            raise gates.Block(f"gh api {path} failed (exit 1): HTTP 502")
        if path == f"repos/o/r/git/commits/{SHA}":
            return {"tree": {"sha": "4" * 40}}
        if path == f"repos/o/r/git/trees/{'4' * 40}":
            return {"tree": HEAD_TREE, "truncated": state["truncated"]}
        if "/contents/" in path:
            if path != f"repos/o/r/contents/reviews/{rtree}.json?ref={SHA}" or state["record"] is None:
                raise gates.Block(f"gh api {path} failed (exit 1): HTTP 404")
            return state["record"]
        if "/check-runs" in path:
            return {"total_count": len(state["runs"]), "check_runs": state["runs"]}
        m = re.match(r"^repos/o/r/pulls/7/files\?per_page=100&page=(\d+)$", path)
        if m:
            k = int(m.group(1))
            return [{"filename": f} for f in state["files"][(k - 1) * 100:k * 100]]
        if "/compare/" in path:
            raise gates.Block("the compare API stops at 300 files: never asked")
        return {**state["pr"], "changed_files": state.get("changed", len(state["files"]))}
    monkeypatch.setattr(gates, "gh_get", fake)
    monkeypatch.setattr(gates, "origin_repo", lambda: "o/r")
    monkeypatch.setattr(gates, "git_dir", lambda: tmp_path)
    return state


def test_green_pr_merges_and_is_logged(gh, tmp_path):
    assert hook(MERGE) == 0
    assert hook(MERGE + f" -f sha={SHA}") == 0
    assert gh["calls"][:6] == ["repos/o/r/pulls/7", "repos/o/r/pulls/7/files?per_page=100&page=1",
                               f"repos/o/r/commits/{SHA}/check-runs?per_page=100", f"repos/o/r/git/commits/{SHA}",
                               f"repos/o/r/git/trees/{'4' * 40}",
                               f"repos/o/r/contents/reviews/{gh['rtree']}.json?ref={SHA}"]
    assert "merge PR #7 claude/modest-gates-qavxkg -> main" in (tmp_path / "bt-loop.log").read_text()


@pytest.mark.parametrize("runs", [
    [r for r in GREEN if r["name"] != "test"],                                # missing tests
    [r for r in GREEN if r["name"] != "actionlint"],                          # missing actionlint
    GREEN + [_run("test", status="in_progress", conclusion=None)],            # pending
    GREEN + [_run("actionlint", status="queued", conclusion=None)],
    GREEN + [_run("test", conclusion="failure")],                             # failed
    GREEN + [_run("lint", conclusion="cancelled")],
    GREEN + [_run("x", conclusion="neutral")],
    [_run("test", conclusion="skipped"), _run("actionlint")],                 # test skipped is not green
    [_run("test", slug="evil-app"), _run("actionlint")],                      # test from another app
    [],                                                                        # no checks at all
])
def test_merge_refused_unless_every_check_green(gh, runs, tmp_path):
    gh["runs"] = runs
    assert hook(MERGE) == 2
    assert not (tmp_path / "bt-loop.log").exists()


def test_merge_reads_every_changed_file_past_300(gh):
    """W1.152: a clean-up PR changed 742 files; the compare API stops at 300, so the gate refused every big PR.
    The PR's file list, read page by page, sees them all: a workflow file on page 5 still blocks."""
    gh["files"] = [f"old/f{i}.py" for i in range(742)]
    assert hook(MERGE) == 0
    gh["files"] = gh["files"][:450] + [".github/workflows/ci.yml"] + gh["files"][450:]
    assert hook(MERGE) == 2


def test_merge_refused_when_the_file_list_is_short(gh, capsys):
    """Fails closed: fewer files read than the PR says it changes (a cut page), or more than GitHub lists (3000)."""
    gh["files"] = [f"f{i}.py" for i in range(250)]
    gh["changed"] = 260
    assert hook(MERGE) == 2
    assert "every changed file" in capsys.readouterr().err
    gh["changed"] = 3001
    assert hook(MERGE) == 2


def test_merge_takes_a_skipped_record(gh):
    """review.run says skipped when only the work plan or parking lot changed; CI's gates.py ci passes it too."""
    gh["record"] = _content({"verdict": "skipped", "tree": gh["rtree"]})
    assert hook(MERGE) == 0


def test_merge_needs_no_review_check(gh):
    """ADR 0072: no GitHub review job; test and actionlint green plus the head's ship record merge."""
    gh["runs"] = [_run("test"), _run("actionlint")]
    assert hook(MERGE) == 0


@pytest.mark.parametrize("case,why", [
    ("none", "no push-gate review record"),                 # no record for the head's review tree
    ("fix first", "not 'ship'"),
    ("unreviewed", "not 'ship'"),                           # allowed on a gates-branch push, never for a merge
    ("other tree", "not 'ship'"),                           # ship, but for another tree
    ("not json", "not readable JSON"),
    ("a list", "not 'ship'"),
])
def test_merge_refused_without_ship_record(gh, case, why, tmp_path, capsys):
    t = gh["rtree"]
    gh["record"] = {"none": None, "fix first": _content({"verdict": "fix first", "tree": t}),
                    "unreviewed": _content({"verdict": "unreviewed", "tree": t}),
                    "other tree": _content({"verdict": "ship", "tree": "5" * 40}),
                    "not json": {"content": "%%%"}, "a list": _content(["ship"])}[case]
    assert hook(MERGE) == 2
    assert why in capsys.readouterr().err
    assert not (tmp_path / "bt-loop.log").exists()


def test_merge_refused_when_tests_red_even_with_ship_record(gh):
    gh["runs"] = [_run("test", conclusion="failure"), _run("actionlint")]
    assert hook(MERGE) == 2


def test_merge_refused_when_head_tree_truncated(gh, capsys):
    gh["truncated"] = True
    assert hook(MERGE) == 2
    assert "fails closed" in capsys.readouterr().err


def test_merge_refused_when_check_list_is_cut(gh, monkeypatch):
    real = gates.gh_get
    monkeypatch.setattr(gates, "gh_get", lambda p: {"total_count": 120, "check_runs": GREEN} if "check-runs" in p
                        else real(p))
    assert hook(MERGE) == 2


@pytest.mark.parametrize("pr", [
    _pr(base={"ref": "claude/modest-gates-qavxkg", "sha": "b" * 40, "repo": {"full_name": "o/r"}}),  # not main
    _pr(head={"ref": "feature/x", "sha": SHA, "repo": {"full_name": "o/r"}}),                       # not claude/*
    _pr(head={"ref": "claude/x", "sha": SHA, "repo": {"full_name": "fork/r"}}),                     # a fork
    _pr(state="closed"),
    _pr(head={"ref": "claude/x", "sha": None, "repo": {"full_name": "o/r"}}),
    {"message": "Not Found"},                                                                       # odd answer
])
def test_merge_refused_for_wrong_pr(gh, pr):
    gh["pr"] = pr
    assert hook(MERGE) == 2


def test_merge_refused_when_pr_changes_workflows_or_too_many_files(gh):
    gh["files"] = ["tools/x.py", ".github/workflows/ci.yml"]
    assert hook(MERGE) == 2
    gh["files"] = [f"f{i}.md" for i in range(300)]
    gh["changed"] = 3001                                       # over what GitHub lists: fails closed
    assert hook(MERGE) == 2


@pytest.mark.parametrize("part", ["pulls/7", "pulls/7/files", "check-runs", "git/commits", "git/trees"])
def test_merge_fails_closed_when_api_errors(gh, part, capsys):
    gh["fail"] = part
    assert hook(MERGE) == 2
    assert "fails closed" in capsys.readouterr().err


def test_gh_get_errors_raise_block(monkeypatch):
    monkeypatch.setattr(gates.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 1, "", "HTTP 500"))
    with pytest.raises(gates.Block):
        gates.gh_get("repos/o/r/pulls/7")
    monkeypatch.setattr(gates.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, "<html>", ""))
    with pytest.raises(gates.Block):
        gates.gh_get("repos/o/r/pulls/7")

    def slow(*a, **k):
        raise subprocess.TimeoutExpired("gh", 30)
    monkeypatch.setattr(gates.subprocess, "run", slow)
    with pytest.raises(gates.Block):
        gates.gh_get("repos/o/r/pulls/7")


@pytest.mark.parametrize("cmd", [
    "gh api -X PUT repos/o/r/pulls/7/merge -f merge_method=squash",            # other methods
    "gh api -X PUT repos/o/r/pulls/7/merge -f merge_method=rebase",
    "gh api -X PUT repos/o/r/pulls/7/merge",                                   # no method
    "gh api --method PUT repos/o/r/pulls/7/merge -f merge_method=merge",       # other spelling
    "gh api -X PUT repos/o/r/pulls/7/merge -f merge_method=merge -f commit_title=x",
    "gh api -X PUT repos/o/r/pulls/7/merge -f merge_method=merge -f sha=" + "c" * 40,   # head moved
    "gh api -X PUT repos/o/r/pulls/7/merge --input body.json",
    "gh api -X POST repos/o/r/pulls/7/merge -f merge_method=merge",
    "gh api -X PUT repos/other/r/pulls/7/merge -f merge_method=merge",          # another repo
    "gh api -X PUT repos/o/r/pulls/7/merge/x -f merge_method=merge",
    MERGE + " && git push",                                                    # chained
    "git status; " + MERGE,
    MERGE + " | cat",
    MERGE + " > out.json",
    f"bash -c '{MERGE}'",
    f"env A=1 {MERGE}",
    f"echo $({MERGE})",
    "gh pr merge 7 --merge",
])
def test_merge_refused_shapes(gh, cmd):
    assert hook(cmd) == 2


def test_merge_endpoint_read_and_other_pulls_writes(gh):
    assert hook("gh api repos/o/r/pulls/7/merge") == 0                         # GET: is it merged?
    assert hook("gh api repos/o/r/pulls/7/comments -f body=hi") == 0
    assert gh["calls"] == []                                                    # no merge gate for these


def test_origin_repo_from_url(monkeypatch):
    for url, want in [("https://github.com/o/r", "o/r"), ("git@github.com:o/r.git", "o/r"),
                      ("http://proxy@127.0.0.1:1/git/o/r", "o/r"), ("", None)]:
        monkeypatch.setattr(gates, "_git", lambda *a, u=url, **k: u)
        assert gates.origin_repo() == want


def test_no_direct_push_to_main(monkeypatch):
    monkeypatch.setattr(gates, "current_branch", lambda: "main")
    assert gates.push_gate(gates.Call("git:push", ["origin", "HEAD"]), time.monotonic())
    monkeypatch.setattr(gates, "current_branch", lambda: "claude/x")
    assert gates.push_args_problem(["origin", "HEAD:main"], "claude/x")


def test_merged_head_rule(repo, monkeypatch):
    r = repo
    g(r, "commit", "-q", "--allow-empty", "-m", "W1.1: on main")
    tip = g(r, "rev-parse", "HEAD").strip()
    g(r, "update-ref", "refs/remotes/origin/main", tip)
    g(r, "commit", "-q", "--allow-empty", "-m", "W1.1: not on main")
    later = g(r, "rev-parse", "HEAD").strip()
    assert gates.merged_head_problem(INTEG, tip) is None                       # the integration branch too
    assert gates.merged_head_problem("claude/x", tip) is None
    assert gates.merged_head_problem("claude/x", later)
    assert gates.merged_head_problem("main", tip) and gates.merged_head_problem("feature/x", tip)
    assert gates.merged_head_problem("claude/x", "abc")


def test_merged_pr_cleanup_workflow():
    yaml = pytest.importorskip("yaml")
    wf = yaml.safe_load((ROOT / ".github" / "workflows" / "merged-pr-cleanup.yml").read_text())
    on = wf.get("on", wf.get(True))
    assert on == {"pull_request": {"branches": ["main"], "types": ["closed"]}}
    assert wf["permissions"] == {"contents": "read"}
    job = wf["jobs"]["delete-head"]
    assert job["permissions"] == {"contents": "write"}
    for part in ("merged == true", "startsWith(github.event.pull_request.head.ref, 'claude/')",
                 "head.repo.full_name == github.repository"):
        assert part in job["if"]
    assert job["steps"][0]["with"]["ref"] == "${{ github.event.pull_request.merge_commit_sha }}"
    run = job["steps"][1]["run"]
    assert run.index("gates.py merged-head") < run.index("--delete")
    assert '--force-with-lease="refs/heads/$HEAD_REF:$HEAD_SHA"' in run and "set -euo pipefail" in run


@pytest.mark.parametrize("cmd", ["sed -i s/a/b/ .claude/settings.json", "echo x > tools/gates.py",
                                 "cp /tmp/x tools/review/code.md", "rm tools/review.py", "tee .claude/settings.local.json",
                                 "git checkout main -- tools/gates.py", "python3 -c \"open('tools/gates.py','w')\""])
def test_gate_files_protected_off_gates_branch(cmd, monkeypatch):
    monkeypatch.setattr(gates, "current_branch", lambda: "claude/builder-w1.5")
    assert hook(cmd) == 2
    monkeypatch.setattr(gates, "current_branch", lambda: "claude/gates-w1.8")
    assert hook(cmd) == 0


def test_edit_write_gate(monkeypatch):
    monkeypatch.setattr(gates, "current_branch", lambda: "claude/builder-w1.5")
    for p in ["tools/gates.py", str(ROOT / ".claude/settings.json"), "tools/review/context.md"]:
        assert gates.hook(json.dumps({"tool_name": "Edit", "tool_input": {"file_path": p}})) == 2, p
    assert gates.hook(json.dumps({"tool_name": "Write", "tool_input": {"file_path": "takeoff/x.py"}})) == 0
    monkeypatch.setattr(gates, "current_branch", lambda: "claude/gates-w1.8")
    assert gates.hook(json.dumps({"tool_name": "Write", "tool_input": {"file_path": "tools/gates.py"}})) == 0
    assert gates.hook(json.dumps({"tool_name": "Write", "tool_input": {"file_path": "reviews/abc.json"}})) == 2


# ---------- push arguments ----------

@pytest.mark.parametrize("args", [["origin", "other:claude/x"], ["origin", "HEAD:main"], ["--tags"], ["--all"],
                                  ["origin", "+HEAD"], ["-f"], ["--force-with-lease"], ["origin", ":claude/x"],
                                  ["--delete", "origin", "claude/x"], ["origin", "refs/notes/reviews/claude/x"]])
def test_push_only_head(args):
    assert gates.push_args_problem(args, "claude/x")


@pytest.mark.parametrize("args", [[], ["-u", "origin", "claude/x"], ["origin", "HEAD"], ["origin", "HEAD:claude/x"],
                                  ["--set-upstream", "origin", "claude/x:claude/x"]])
def test_push_head_ok(args):
    assert gates.push_args_problem(args, "claude/x") is None


# ---------- a real temp repo for the push gate, Stop and CI ----------

def g(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def repo(tmp_path, monkeypatch):
    r = tmp_path / "repo"
    r.mkdir()
    git_init(r)
    g(r, "config", "user.email", "t@example.com")
    g(r, "config", "user.name", "t")
    (r / "a.py").write_text("x = 1\n")
    g(r, "add", "-A")
    g(r, "commit", "-q", "-m", "W0.1: start")
    g(r, "update-ref", "refs/remotes/origin/main", "HEAD")
    g(r, "checkout", "-q", "-b", "claude/builder-w1.5")
    monkeypatch.setattr(gates, "ROOT", r)
    monkeypatch.setattr(gates, "run_pytest", lambda cwd, timeout, gate_suite=True: None)
    return r


def change(repo, name="a.py", text="x = 2\n", msg="W1.5: change"):
    (repo / name).write_text(text)
    g(repo, "add", "-A")
    g(repo, "commit", "-q", "-m", msg)


def fake_review(verdicts, calls=None):
    it = iter(verdicts)

    def run(cwd, branch, base, timeout):
        v = next(it)
        if calls is not None:
            calls.append(v)
        rec = {"tree": review.review_tree(cwd), "branch": branch, "verdict": v, "created": time.strftime(
            "%Y-%m-%dT%H:%M:%S") + f".{time.monotonic_ns()}", "findings": []}
        if v == "fix first":
            rec["findings"] = [{"file": "a.py", "problem": "wrong", "fix": "make it right"}]
        if v == "unavailable":
            rec["reason"] = "reviewer timed out after 240 s"
        return rec
    return run


def push(repo):
    return gates.push_gate(gates.Call("git:push", []), time.monotonic())


def test_push_ship_commits_record_and_caches(repo, monkeypatch):
    calls = []
    monkeypatch.setattr(gates, "run_review", fake_review(["ship"], calls))
    change(repo)
    (repo / "staged.txt").write_text("mine\n")
    g(repo, "add", "staged.txt")
    assert push(repo) == []
    tree = review.review_tree(repo)
    rec = gates.record_for(tree)
    assert rec["verdict"] == "ship"
    assert g(repo, "log", "-1", "--format=%s").startswith("W1.5: review record")
    assert "staged.txt" in g(repo, "diff", "--cached", "--name-only")      # the user's staged work is untouched
    assert push(repo) == [] and calls == ["ship"]                           # cached by tree: no second review


def test_push_uses_by_hand_review_of_same_tree(repo, monkeypatch):
    calls, ran = [], []
    monkeypatch.setattr(gates, "run_review", fake_review(["ship"], calls))
    monkeypatch.setattr(gates, "run_pytest", lambda cwd, timeout, gate_suite=True: ran.append(1))
    change(repo)
    base = review.default_base(repo, "claude/builder-w1.5")
    rec = fake_review(["ship"])(repo, "claude/builder-w1.5", base, 10)
    rec.update(base=base, model=review.planned_models(repo, base))
    review.save_cached(repo, rec)
    assert push(repo) == [] and calls == [] and ran == [1]                  # pytest still runs; no second review
    assert gates.record_for(review.review_tree(repo))["verdict"] == "ship"
    change(repo, text="x = 9\n")
    rec = fake_review(["fix first"])(repo, "claude/builder-w1.5", base, 10)
    rec.update(base=base, model=review.planned_models(repo, base))
    review.save_cached(repo, rec)
    assert "fix first" in push(repo)[0] and calls == []
    assert gates.record_for(review.review_tree(repo))["verdict"] == "fix first"   # it counts toward the cap


def test_push_pytest_fail_blocks(repo, monkeypatch):
    monkeypatch.setattr(gates, "run_pytest", lambda cwd, timeout, gate_suite=True: "pytest failed: 1 failed")
    change(repo)
    assert "pytest failed" in push(repo)[0]


def test_push_bad_commit_in_range_blocks(repo, monkeypatch):
    monkeypatch.setattr(gates, "run_review", fake_review(["ship"]))
    change(repo, msg="no id")
    assert "item ID" in push(repo)[0]


def test_failed_review_cap(repo, monkeypatch):
    monkeypatch.setattr(gates, "run_review", fake_review(["fix first", "fix first", "ship"]))
    change(repo, text="x = 2\n")
    assert "fix first" in push(repo)[0]
    assert "fix first" in push(repo)[0]                                     # same tree: cached, not counted twice
    change(repo, text="x = 3\n")
    out = push(repo)[0]
    assert "fix first" in out and "BLOCKED: review failed twice" in out
    change(repo, text="x = 4\n")
    assert "BLOCKED: review failed twice" in push(repo)[0]                  # the next push is refused


def test_reviewer_down_blocks_except_on_gates_branch(repo, monkeypatch):
    monkeypatch.setattr(gates, "run_review", fake_review(["unavailable", "unavailable"]))
    change(repo)
    assert "reviewer unavailable" in push(repo)[0]
    g(repo, "checkout", "-q", "-b", "claude/gates-w9.9")
    change(repo, text="x = 5\n", msg="W9.9: fix runner")
    assert push(repo) == []
    assert gates.record_for(review.review_tree(repo))["verdict"] == "unreviewed"


@pytest.mark.parametrize("script", ["import time\ntime.sleep(30)\n", "raise SystemExit(2)\n", "print('no json')\n"])
def test_gates_branch_real_reviewer_failures_go_through_unreviewed(repo, monkeypatch, tmp_path, script):
    tools = tmp_path / "tools"
    tools.mkdir()
    (tools / "review.py").write_text(script)
    real_root = repo
    orig = gates.run_review
    monkeypatch.setattr(gates, "REVIEW_TIMEOUT", 3)

    def run_review(cwd, branch, base, timeout):
        monkeypatch.setattr(gates, "ROOT", tmp_path)
        try:
            return orig(cwd, branch, base, timeout)
        finally:
            monkeypatch.setattr(gates, "ROOT", real_root)
    monkeypatch.setattr(gates, "run_review", run_review)
    g(repo, "checkout", "-q", "-b", "claude/gates-w9.9")
    change(repo, msg="W9.9: fix runner")
    assert push(repo) == []
    rec = gates.record_for(review.review_tree(repo))
    assert rec["verdict"] == "unreviewed" and rec["reason"] and rec["branch"] == "claude/gates-w9.9"


def test_timed_out_reviewer_is_unavailable(repo, monkeypatch, tmp_path):
    slow = tmp_path / "tools"
    slow.mkdir()
    (slow / "review.py").write_text("import time\ntime.sleep(30)\n")
    monkeypatch.setattr(gates, "ROOT", tmp_path)                            # run_review runs ROOT/tools/review.py
    rec = gates.run_review(repo, "claude/x", "HEAD", timeout=1)
    assert rec["verdict"] == "unavailable" and "longer than" in rec["reason"]


def test_review_crash_is_unavailable(repo, monkeypatch, tmp_path):
    bad = tmp_path / "tools"
    bad.mkdir()
    (bad / "review.py").write_text("print('reviewer: no blockers')\n")
    monkeypatch.setattr(gates, "ROOT", tmp_path)
    assert gates.run_review(repo, "claude/x", "HEAD", timeout=10)["verdict"] == "unavailable"


def test_session_start_and_stop(repo, monkeypatch, capsys, tmp_path):
    (repo / "requirements" / "briefs").mkdir(parents=True)
    (repo / "requirements" / "briefs" / "W1.5.md").write_text("# Brief W1.5: the builder\n")
    g(repo, "add", "-A")
    g(repo, "commit", "-q", "-m", "W1.5: brief")
    g(repo, "update-ref", "refs/remotes/origin/claude/builder-w1.5", "HEAD")
    assert gates.session_start(json.dumps({"session_id": "s1"})) == 0
    out = capsys.readouterr().out
    assert "Brief W1.5" in out and "claude/builder-w1.5" in out
    assert (repo / ".git" / "hooks" / "commit-msg").is_file()
    for h in ("commit-msg", "pre-commit"):                                  # this temp repo has no tools/gates.py
        (repo / ".git" / "hooks" / h).unlink()
    stdin = json.dumps({"session_id": "s1", "transcript_path": ""})
    assert gates.stop(stdin) == 0                                           # nothing of ours yet
    change(repo)
    assert gates.stop(stdin) == 2
    assert gates.stop(stdin) == 2
    assert gates.stop(stdin) == 0                                           # at most twice
    assert "left unreviewed" in (repo / ".git" / "bt-loop.log").read_text()
    tr = tmp_path / "t.jsonl"
    tr.write_text(json.dumps({"type": "assistant", "message": {"content": [
        {"type": "text", "text": "BLOCKED: reviewer unavailable"}]}}) + "\n")
    assert gates.stop(json.dumps({"session_id": "s1", "transcript_path": str(tr)})) == 0
    assert gates.stop("not json") == 2


def test_ci(repo, monkeypatch, capsys):
    monkeypatch.setattr(gates, "run_review", fake_review(["ship", "ship"]))
    base = g(repo, "rev-parse", "HEAD")
    change(repo)
    assert gates.ci(f"{base}..HEAD", "claude/builder-w1.5") == 1            # no review record yet
    assert push(repo) == []
    assert gates.ci(f"{base}..HEAD", "claude/builder-w1.5") == 0
    change(repo, name="prices.csv", text="a,b\n", msg="W1.5: csv")
    assert gates.ci(f"{base}..HEAD", "claude/builder-w1.5") == 1
    capsys.readouterr()


def test_ci_gate_change_off_gates_branch(repo, monkeypatch, capsys):
    monkeypatch.setattr(gates, "run_review", fake_review(["ship"]))
    base = g(repo, "rev-parse", "HEAD")
    (repo / "tools").mkdir()
    change(repo, name="tools/gates.py", text="# changed\n", msg="W1.5: sneak")
    assert any("gate file" in p for p in push(repo))                        # the push gate refuses it too
    rec = {"tree": review.review_tree(repo), "branch": "claude/builder-w1.5", "verdict": "ship", "findings": []}
    gates.commit_record(rec, "claude/builder-w1.5")
    assert gates.ci(f"{base}..HEAD", "claude/builder-w1.5") == 1
    assert "gate file" in capsys.readouterr().err


def test_ci_record_edits_fail(repo, monkeypatch, capsys):
    base = g(repo, "rev-parse", "HEAD")
    (repo / "reviews").mkdir()
    change(repo, name="reviews/abc.json", text="{}\n", msg="W1.5: forge")
    assert gates.ci(f"{base}..HEAD", "claude/builder-w1.5") == 1
    assert "push gate" in capsys.readouterr().err


def _lot(*prios, dropped=""):
    rows = "".join(f"| P{n} | {p} | area | gap | plan | why |\n" for n, p in enumerate(prios, 2))
    return ("# Parking lot\n\n| ID | Priority | Area | Shortcut or gap | Plan | Why this priority |\n"
            "|---|---|---|---|---|---|\n" + rows + "\n## Dropped\n\n| ID | Why dropped | Date |\n|---|---|---|\n" + dropped)


def test_parking_priority_and_cap():                                  # W1.37, ADR 0069
    assert gates.parking_problem(_lot("ship", "next", "later", dropped="| P40 | stale | 2026-12-14 |\n")) is None
    assert gates.parking_rows(_lot("ship", "later")) == [("P2", "ship"), ("P3", "later")]
    for bad in ["", "drop", "Ship", "soon"]:
        r = gates.parking_problem(_lot("next", bad))
        assert r and "P3" in r and "priority" in r, bad
    assert gates.parking_problem(_lot(*["ship"] * 10)) is None
    r = gates.parking_problem(_lot(*["ship"] * 11))
    assert r and "11 ship rows, at most 10" in r


def test_parking_checked_at_commit_and_push(repo, monkeypatch):
    (repo / "requirements").mkdir()
    (repo / gates.PARKING).write_text(_lot("ship", "maybe"))
    assert any("P3 (maybe)" in p for p in gates.files_check(staged_only=False))
    g(repo, "add", "-A")
    g(repo, "commit", "-q", "-m", "W1.37: lot")
    assert any("P3 (maybe)" in p for p in gates.commit_problems("HEAD", "claude/builder-w1.5"))
    (repo / gates.PARKING).write_text(_lot("ship", "later"))
    assert gates.files_check(staged_only=False) == []
    change(repo, name=gates.PARKING, text=_lot("ship", "later"), msg="W1.37: fix")
    assert gates.commit_problems("HEAD", "claude/builder-w1.5") == []


def _old_lot(*areas):                                                  # the lot before W1.37: no Priority column
    rows = "".join(f"| P{n} | {a} | gap | plan |\n" for n, a in enumerate(areas, 2))
    return "# Parking lot\n\n| ID | Area | Shortcut or gap | Plan |\n|---|---|---|---|\n" + rows


def test_parking_transition_old_base_passes_tip_judged(repo, monkeypatch):   # W1.40
    (repo / "requirements").mkdir()
    change(repo, name=gates.PARKING, text=_old_lot("gates"), msg="W0.2: old lot")
    old_base = g(repo, "rev-parse", "HEAD")
    change(repo, name=gates.PARKING, text=_lot("ship"), msg="W1.37: priorities")
    # A branch started before W1.37 adds a row in the old format: valid on its own base, so it passes.
    g(repo, "checkout", "-q", "-b", "claude/old", old_base)
    change(repo, name=gates.PARKING, text=_old_lot("gates", "draft"), msg="W1.36: row")
    assert gates.commit_problems("HEAD", "claude/old") == []
    old_head = g(repo, "rev-parse", "HEAD")
    # The merge onto the new format is judged in full: a row left without a priority is refused ...
    g(repo, "checkout", "-q", "claude/builder-w1.5")
    g(repo, "merge", "-q", "-s", "ours", "--no-edit", old_head)
    change(repo, name=gates.PARKING, text=_lot("ship", "draft"), msg="W1.36: merge row")
    assert any("P3 (draft)" in p for p in gates.commit_problems("HEAD", "claude/builder-w1.5"))
    # ... and once fixed, the range with the old commit in it passes.
    g(repo, "reset", "-q", "--hard", "HEAD~1")
    change(repo, name=gates.PARKING, text=_lot("ship", "next"), msg="W1.36: priority")
    commits = g(repo, "rev-list", "--reverse", f"{old_base}..HEAD").split()
    assert old_head in commits
    assert not [p for p in gates.range_problems(commits, "claude/builder-w1.5") if gates.PARKING in p]
    # After the switch, dropping the Priority column, a row without one, or an 11th ship row is still refused.
    change(repo, name=gates.PARKING, text=_old_lot("gates", "draft"), msg="W1.5: back to old")
    assert any("priority" in p for p in gates.commit_problems("HEAD", "claude/builder-w1.5"))
    change(repo, name=gates.PARKING, text=_lot("ship", ""), msg="W1.5: empty")
    assert any("P3 (empty)" in p for p in gates.commit_problems("HEAD", "claude/builder-w1.5"))
    change(repo, name=gates.PARKING, text=_lot(*["ship"] * 11), msg="W1.5: cap")
    assert any("11 ship rows" in p for p in gates.commit_problems("HEAD", "claude/builder-w1.5"))


def test_commit_gate_blocks_record_and_gate_edits(repo, monkeypatch):
    (repo / "reviews").mkdir()
    (repo / "reviews" / "x.json").write_text("{}")
    assert any("reviews/" in p for p in gates.files_check(staged_only=False))


# ---------- principal engineer's review 1 of W1.8 ----------

def test_stop_never_loops(repo, monkeypatch):
    def boom(st):
        raise RuntimeError("kaput")
    monkeypatch.setattr(gates, "stop_reasons", boom)
    assert gates.stop(json.dumps({"session_id": "s2", "stop_hook_active": True})) == 0
    assert gates.stop(json.dumps({"session_id": "s2"})) == 0                    # a crash ends the turn
    assert "crashed" in (repo / ".git" / "bt-loop.log").read_text()
    monkeypatch.setattr(gates, "stop_reasons", lambda st: ["unpushed"])
    assert gates.stop(json.dumps({"session_id": "s3"})) == 2
    assert gates.stop(json.dumps({"session_id": "s3", "stop_hook_active": True})) == 0
    assert "left unreviewed" in (repo / ".git" / "bt-loop.log").read_text()


@pytest.mark.parametrize("branch", [review.INTEGRATION_BRANCH])     # main: no pushes at all (ADR 0011)
def test_cap_not_on_integration_or_main(repo, monkeypatch, branch):
    monkeypatch.setattr(gates, "run_review", fake_review(["fix first"] * 3))
    g(repo, "checkout", "-q", "-B", branch)
    for i in range(3):
        change(repo, text=f"x = {10 + i}\n", msg="Merge branch x")
        out = push(repo)[0]
        assert "fix first" in out and "BLOCKED" not in out


def test_settings_map_crash_to_exit_2():
    s = json.loads((ROOT / ".claude" / "settings.json").read_text())["hooks"]
    for event in ("PreToolUse", "SessionStart"):
        assert s[event][0]["hooks"][0]["command"].endswith("|| exit 2"), event
    # the bash on PATH: a bare "bash" on Windows starts System32's WSL launcher first (P117)
    bash = shell.bash()
    r = subprocess.run([bash, "-c", f"'{Path(sys.executable).as_posix()}' -c 'import nosuchmodule' || exit 2"])
    assert r.returncode == 2


def test_settings_gate_powershell_too():
    s = json.loads((ROOT / ".claude" / "settings.json").read_text())["hooks"]
    assert "PowerShell" in s["PreToolUse"][0]["matcher"].split("|")   # P117: the gate saw Bash only


@pytest.mark.parametrize("cmd,blocked", [
    ("git push origin claude/x", True), ("git status; git commit -m x", True), ("& git.exe merge main", True),
    ("gh pr merge 3", True), ("Set-Content reviews/x.json '{}'", True), ("Remove-Item .git\\bt-cap", True),
    ("Set-Content tools\\gates.py ''", True), ("uv run pytest -q", True),
    # P117 review: substring matching let these through
    ("Set-Location tools", True), ("cd tools", True), ("Push-Location tools", True),
    ("Set-Content gates.py ''", True), ("Set-Content (Join-Path tools gates.py) ''", True),
    ("Copy-Item x tools/g*.py", True), ("git send-pack origin HEAD", True), ("git p", True), ("git pull", True),
    ("git branch -f main HEAD", True), ("git branch -D x", True), ("git -c core.hooksPath=x log", True),
    ("git diff --output=tools/gates.py", True), ("Get-ChildItem | ForEach-Object { $_.Delete() }", True),
    ("Get-Content x > tools/gates.py", True), ("Write-Output ([IO.File]::WriteAllText('a','b'))", True),
    (". ./x.ps1", True), ("Set-Con`tent x y", True), ("$x = 1", True),
    # reads stay open
    ("git log --oneline -3", False), ("git status", False), ("git --no-pager diff --stat", False),
    ("Get-ChildItem tests", False), ("Get-Content tools/gates.py | Select-String push", False),
    ("Test-Path reviews", False), ("git.exe show HEAD:tools/gates.py", False),
    # P117 re-review: grep's pager runs a command; --output writes; quotes and short names hid them
    ('git grep "--open-files-in=git push origin HEAD #" -e x', True), ("git grep -e x", True),
    ("git cat-file -p HEAD", True), ("git diff '--output=tools/gates.py'", True),
    ('git log "--output=reviews/x.json"', True), ("git diff --out=x", True), ("git show --te HEAD:x", True),
    ("git diff --ext", True), ("C:/mingw64/libexec/git-core/git-push.exe origin HEAD", True)])
def test_powershell_gate(monkeypatch, cmd, blocked):
    """The gate reads bash only, so PowerShell gets an allowlist of reads; anything else fails closed (P117)."""
    monkeypatch.setattr(gates, "current_branch", lambda: "claude/x")
    assert gates.hook(json.dumps({"tool_name": "PowerShell", "tool_input": {"command": cmd}})) == (2 if blocked else 0)


@pytest.mark.parametrize("cmd", [
    'git grep "--open-files-in=git push origin HEAD #" -e x', "git grep -O'git push origin HEAD' x",
    "git grep -iO'echo x' x", "git grep --open-files-in-pager=vi x", "git grep --OPEN=vi x",
    "git diff --output=tools/gates.py", "git diff '--output=tools/gates.py'", 'git log "--output=reviews/x.json"',
    "git log --out=x", "git diff --ext-diff", "git diff --ext", "git show --textconv HEAD:x", "git show --te HEAD:x"])
def test_bash_git_options_that_run_or_write(cmd):
    """P117 re-review: git takes any unique start of a long option, and quotes hide it; grep -O runs a command."""
    assert hook(cmd) == 2


@pytest.mark.parametrize("cmd", ["git log --oneline -3", "git diff --stat", "git grep -n push -- tools",
                                 "git diff --exit-code", "git show --no-ext-diff HEAD"])
def test_bash_git_reads_still_open(cmd):
    assert hook(cmd) == 0


@pytest.mark.parametrize("cmd", [
    "/mingw64/libexec/git-core/git-push origin HEAD", "/mingw64/libexec/git-core/git-send-pack origin HEAD",
    "C:/softwork/Git/mingw64/libexec/git-core/git-push.exe origin HEAD", "git-commit -m x",
    "/mingw64/libexec/git-core/git-notes add -m x", "GIT.EXE send-pack origin HEAD"])
def test_git_programs_by_path_are_git(cmd, monkeypatch):
    """P117 re-review: git's own programs (git-push, git-send-pack) by full path skipped the gate."""
    calls, probs = gates.find_calls(cmd)
    sub = cmd.split()[0].replace("\\", "/").rsplit("/", 1)[-1].lower().removesuffix(".exe")
    want = "git:" + (sub[4:] if sub.startswith("git-") else cmd.split()[1])
    assert [c.kind for c in calls] == [want]
    if want in ("git:send-pack", "git:notes"):
        assert hook(cmd) == 2


def test_git_push_by_path_goes_through_the_push_gate(repo, monkeypatch):
    seen = []
    monkeypatch.setattr(gates, "push_gate", lambda call, t0: seen.append(call.args) or ["stop here"])
    assert hook("/mingw64/libexec/git-core/git-push origin HEAD") == 2 and seen == [["origin", "HEAD"]]


def test_powershell_allowlist_on_gates_branch_too(monkeypatch):
    monkeypatch.setattr(gates, "current_branch", lambda: "claude/gates-w1.8")
    ps = lambda c: gates.hook(json.dumps({"tool_name": "PowerShell", "tool_input": {"command": c}}))  # noqa: E731
    assert ps("cat tools/gates.py") == 0 and ps("Set-Content tools/gates.py ''") == 2


@pytest.mark.parametrize("args", [["send-pack", "origin", "HEAD"], ["http-push", "url", "HEAD"]])
def test_bash_push_without_git_push_refused(args):
    assert hook("git " + " ".join(args)) == 2                     # P117 review: send-pack pushes too


@pytest.mark.parametrize("path", [".CLAUDE/SETTINGS.LOCAL.JSON", ".Claude/Settings.json", "TOOLS/Review/new.md",
                                  "Tools/Gates.py", "REVIEWS/abc.json", ".GIT/BT-new-state"])
def test_gate_paths_any_case(monkeypatch, path):
    """P117 review: Windows opens .CLAUDE/SETTINGS.LOCAL.JSON as .claude/settings.local.json, and resolve() does not
    fix the case of a file that does not exist yet. Every case is protected, here and in the boot."""
    monkeypatch.setattr(gates, "current_branch", lambda: "claude/x")
    assert gates.hook(json.dumps({"tool_name": "Write", "tool_input": {"file_path": path, "content": ""}})) == 2
    assert hook(f"echo x > {path}") == 2
    import gates_boot
    if not path.upper().startswith(("REVIEWS", ".GIT")):
        assert gates_boot._gate_file(path) and gates_boot._gate_file(str(ROOT / path))


@pytest.mark.skipif(os.name != "nt", reason="drive letters and case-blind paths are Windows")
def test_gate_paths_upper_case_root(monkeypatch):
    monkeypatch.setattr(gates, "current_branch", lambda: "claude/x")
    p = str(ROOT).upper() + "\\.CLAUDE\\SETTINGS.LOCAL.JSON"
    assert gates.hook(json.dumps({"tool_name": "Write", "tool_input": {"file_path": p, "content": ""}})) == 2


def test_run_bounded_kills_the_whole_tree(tmp_path):
    """P117: on Windows the gate killed uv but not its pytest child, which held the pipes, so the hook ran past
    Claude Code's timeout and the push went through. The timeout must hold with a grandchild on the pipes."""
    child = ("import subprocess, sys, time; subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)']); "
             "time.sleep(60)")
    t0 = time.monotonic()
    with pytest.raises(subprocess.TimeoutExpired):
        gates.run_bounded([sys.executable, "-c", child], tmp_path, 2)
    assert time.monotonic() - t0 < 30 and not gates.LIVE_PIDS


WATCHED = """import sys, threading, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import gates_boot, gates
beat, wt = Path(sys.argv[2]), Path(sys.argv[3])
gates.LIVE_WORKTREES.add(wt)
grand = ("import sys, time\\nfrom pathlib import Path\\nb = Path(sys.argv[1])\\nn = 0\\n"
         "while True:\\n    n += 1\\n    b.write_text(str(n))\\n    time.sleep(0.1)\\n")
threading.Thread(target=gates.run_bounded, args=([sys.executable, "-c", grand, str(beat)], wt, 60), daemon=True).start()
end = time.monotonic() + 30                  # the grandchild beats first: on a loaded laptop it took over 3 s to start
while not beat.exists() and time.monotonic() < end:
    time.sleep(0.05)
gates_boot.watchdog(3)
time.sleep(60)
"""


def test_hook_watchdog_kills_children_and_blocks(tmp_path):
    """A hook Claude Code kills for time lets the command through (P117), so the boot ends a slow hook with exit 2,
    and first kills the gate's pytest or review tree and drops its push worktree (P117 review)."""
    beat, wt = tmp_path / "beat", tmp_path / "bt-push-x"
    wt.mkdir()
    t0 = time.monotonic()
    r = subprocess.run([sys.executable, "-c", WATCHED, str(ROOT / "tools"), str(beat), str(wt)],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 2 and "did not finish" in r.stderr and time.monotonic() - t0 < 45, r.stderr
    assert beat.exists() and not wt.exists()
    n = beat.read_text()
    time.sleep(1.5)
    assert beat.read_text() == n                                          # the grandchild is dead
    s = json.loads((ROOT / ".claude" / "settings.json").read_text())["hooks"]
    import gates_boot
    limit = s["PreToolUse"][0]["hooks"][0]["timeout"]
    assert gates_boot.HOOK_DEADLINE + gates_boot.CLEANUP_SECONDS < limit
    assert gates.PUSH_DEADLINE + 2 * gates.KILL_SECONDS <= gates_boot.HOOK_DEADLINE   # the gate decides first


def test_parser_crash_leaves_edit_open_on_gates_branch(monkeypatch):
    def boom(cmd, _depth=0):
        raise RuntimeError("parser bug")
    monkeypatch.setattr(gates, "find_calls", boom)
    monkeypatch.setattr(gates, "current_branch", lambda: "claude/gates-fix-w1.8")
    assert gates.hook(json.dumps({"tool_name": "Edit", "tool_input": {"file_path": "tools/gates.py"}})) == 0
    with pytest.raises(RuntimeError):
        gates.hook(json.dumps({"tool_name": "Bash", "tool_input": {"command": "ls"}}))  # cli() turns this into 2


def test_cached_review_must_match_base_and_model(repo, monkeypatch):
    calls = []
    monkeypatch.setattr(gates, "run_review", fake_review(["ship", "ship"], calls))
    change(repo)
    base = review.default_base(repo, "claude/builder-w1.5")
    rec = fake_review(["ship"])(repo, "claude/builder-w1.5", base, 10)
    rec.update(base="0" * 40, model=review.planned_models(repo, base))
    review.save_cached(repo, rec)
    assert push(repo) == [] and calls == ["ship"]                               # wrong base: reviewed again
    change(repo, text="x = 7\n")
    rec = fake_review(["ship"])(repo, "claude/builder-w1.5", base, 10)
    rec.update(base=base, model=["haiku-but-wrong"])
    review.save_cached(repo, rec)
    assert push(repo) == [] and calls == ["ship", "ship"]                       # wrong model: reviewed again


def test_gate_state_not_writable(monkeypatch):
    monkeypatch.setattr(gates, "current_branch", lambda: "claude/gates-w1.8")
    assert gates.hook(json.dumps({"tool_name": "Write", "tool_input": {
        "file_path": str(ROOT / ".git" / "bt-reviews" / "abc.json")}})) == 2
    assert hook("echo '{}' > .git/bt-reviews/abc.json") == 2
    assert hook("rm .git/bt-session-x") == 2


def gates_record(repo, branch):
    """The push gate's record commit on top of HEAD, as a gates push leaves it; returns the new head."""
    rec = {"tree": review.review_tree(repo), "branch": branch, "verdict": "ship", "findings": []}
    return gates.commit_record(rec, branch)


def principal_repo(repo, line_for):
    """A gates branch changing tools/gates.py, merged into the integration branch with a Principal-Review line."""
    base = g(repo, "rev-parse", "HEAD")
    g(repo, "checkout", "-q", "-b", "claude/gates-w9.9")
    (repo / "tools").mkdir(exist_ok=True)
    change(repo, name="tools/gates.py", text="# v2\n", msg="W9.9: gate change")
    gates_head = gates_record(repo, "claude/gates-w9.9")
    g(repo, "update-ref", "refs/remotes/origin/claude/gates-w9.9", "HEAD")
    g(repo, "checkout", "-q", "-b", review.INTEGRATION_BRANCH, base)
    (repo / "b.py").write_text("y = 1\n")
    g(repo, "add", "-A")
    g(repo, "commit", "-q", "-m", "W1.5: other work")
    g(repo, "merge", "-q", "--no-ff", "claude/gates-w9.9", "-m", f"Merge gates\n\n{line_for(gates_head)}")
    rec = {"tree": review.review_tree(repo), "branch": review.INTEGRATION_BRANCH, "verdict": "ship", "findings": []}
    gates.commit_record(rec, review.INTEGRATION_BRANCH)
    return base, gates_head


@pytest.mark.parametrize("line,ok", [(lambda h: f"Principal-Review: ship {h}", 0),
                                     (lambda h: f"Principal-Review: ship {h[:9]}", 0),
                                     (lambda h: "Principal-Review: ship", 1),
                                     (lambda h: "Principal-Review: ship 0000000", 1)])
def test_principal_review_line(repo, capsys, line, ok):
    base, _ = principal_repo(repo, line)
    assert gates.ci(f"{base}..HEAD", review.INTEGRATION_BRANCH) == ok
    capsys.readouterr()


def test_principal_review_line_ignored_on_gates_branch(repo, capsys):
    base = g(repo, "rev-parse", "HEAD")
    g(repo, "checkout", "-q", "-b", "claude/gates-w9.9")
    (repo / "tools").mkdir(exist_ok=True)
    change(repo, name="tools/gates.py", text="# v2\n", msg="W9.9: gate change")
    h1 = g(repo, "rev-parse", "HEAD")
    g(repo, "checkout", "-q", "-b", "side", base)
    change(repo, name="c.py", text="z = 1\n", msg="W9.9: side")
    g(repo, "checkout", "-q", "claude/gates-w9.9")
    g(repo, "merge", "-q", "--no-ff", "side", "-m", f"Merge side\n\nPrincipal-Review: ship {h1}")
    g(repo, "update-ref", "refs/remotes/origin/claude/gates-w9.9", "HEAD")
    assert gates.principal_reviewed_heads(g(repo, "rev-list", f"{base}..HEAD").split()) == []
    capsys.readouterr()


def test_later_gates_commit_needs_new_review(repo, capsys):
    base, gates_head = principal_repo(repo, lambda h: f"Principal-Review: ship {h}")
    g(repo, "checkout", "-q", "claude/gates-w9.9")
    change(repo, name="tools/gates.py", text="# v3\n", msg="W9.9: later change")
    g(repo, "update-ref", "refs/remotes/origin/claude/gates-w9.9", "HEAD")
    g(repo, "checkout", "-q", review.INTEGRATION_BRANCH)
    g(repo, "merge", "-q", "--no-ff", "claude/gates-w9.9", "-m", f"Merge again\n\nPrincipal-Review: ship {gates_head}")
    rec = {"tree": review.review_tree(repo), "branch": review.INTEGRATION_BRANCH, "verdict": "ship", "findings": []}
    gates.commit_record(rec, review.INTEGRATION_BRANCH)
    assert gates.ci(f"{base}..HEAD", review.INTEGRATION_BRANCH) == 1
    assert "Principal-Review" in capsys.readouterr().err


def test_evil_merge_changing_gate_file_fails(repo, capsys):
    base = g(repo, "rev-parse", "HEAD")
    g(repo, "checkout", "-q", "-b", "claude/gates-w9.9")
    (repo / "tools").mkdir(exist_ok=True)
    change(repo, name="tools/gates.py", text="# v2\n", msg="W9.9: gate change")
    head = gates_record(repo, "claude/gates-w9.9")
    g(repo, "update-ref", "refs/remotes/origin/claude/gates-w9.9", "HEAD")
    g(repo, "checkout", "-q", "-b", review.INTEGRATION_BRANCH, base)
    change(repo, name="b.py", text="y = 1\n", msg="W1.5: other work")
    g(repo, "merge", "-q", "--no-ff", "--no-commit", "claude/gates-w9.9")
    (repo / "tools" / "gates.py").write_text("# changed inside the merge\n")
    g(repo, "add", "-A")
    g(repo, "commit", "-q", "-m", f"Merge gates\n\nPrincipal-Review: ship {head}")
    rec = {"tree": review.review_tree(repo), "branch": review.INTEGRATION_BRANCH, "verdict": "ship", "findings": []}
    gates.commit_record(rec, review.INTEGRATION_BRANCH)
    assert gates.ci(f"{base}..HEAD", review.INTEGRATION_BRANCH) == 1
    capsys.readouterr()


@pytest.mark.parametrize("named", ["claude/builder-w9.9", "claude/gates-w9.9"])
def test_forged_principal_merge_of_other_branch_fails(repo, capsys, named):
    """A gate change made on a non-gates branch, merged with a Principal-Review line naming that branch's head,
    is refused while the branch is on the remote and after it is deleted. A record that claims a gates branch it
    is not on is refused too while that gates branch exists."""
    base = g(repo, "rev-parse", "HEAD")
    g(repo, "update-ref", "refs/remotes/origin/claude/gates-w9.9", base)
    g(repo, "checkout", "-q", "-b", "claude/builder-w9.9")
    (repo / "tools").mkdir(exist_ok=True)
    change(repo, name="tools/gates.py", text="# forged\n", msg="W9.9: gate change off gates")
    head = gates_record(repo, named)
    g(repo, "update-ref", "refs/remotes/origin/claude/builder-w9.9", "HEAD")
    g(repo, "checkout", "-q", "-b", review.INTEGRATION_BRANCH, base)
    change(repo, name="b.py", text="y = 1\n", msg="W1.5: other work")
    g(repo, "merge", "-q", "--no-ff", "claude/builder-w9.9", "-m", f"Merge\n\nPrincipal-Review: ship {head}")
    rec = {"tree": review.review_tree(repo), "branch": review.INTEGRATION_BRANCH, "verdict": "ship", "findings": []}
    gates.commit_record(rec, review.INTEGRATION_BRANCH)
    assert gates.ci(f"{base}..HEAD", review.INTEGRATION_BRANCH) == 1
    assert "Principal-Review" in capsys.readouterr().err
    g(repo, "update-ref", "-d", "refs/remotes/origin/claude/builder-w9.9")
    assert gates.ci(f"{base}..HEAD", review.INTEGRATION_BRANCH) == 1
    capsys.readouterr()


def test_reviewed_gates_merge_after_branch_deleted(repo, capsys):
    """Branch gone: the merge counts once it is on origin/<integration>, for a later range (a PR into main); the
    integration range that holds the merge itself fails closed (the cleanup runs only after its CI passed)."""
    base, _ = principal_repo(repo, lambda h: f"Principal-Review: ship {h}")
    g(repo, "update-ref", "-d", "refs/remotes/origin/claude/gates-w9.9")
    assert gates.ci(f"{base}..HEAD", "main") == 1                       # merge not on origin/<integration> yet
    g(repo, "update-ref", f"refs/remotes/origin/{review.INTEGRATION_BRANCH}", "HEAD")
    assert gates.ci(f"{base}..HEAD", "main") == 0
    assert gates.ci(f"{base}..HEAD", review.INTEGRATION_BRANCH) == 1
    capsys.readouterr()


def test_record_naming_an_invented_gates_branch_fails(repo, capsys):
    """A record that names a claude/gates-* branch that never existed, with no earlier reviewed merge, never counts."""
    base = g(repo, "rev-parse", "HEAD")
    g(repo, "checkout", "-q", "-b", "claude/builder-w9.9")
    (repo / "tools").mkdir(exist_ok=True)
    change(repo, name="tools/gates.py", text="# forged\n", msg="W9.9: gate change off gates")
    head = gates_record(repo, "claude/gates-invented")
    g(repo, "checkout", "-q", "-b", review.INTEGRATION_BRANCH, base)
    change(repo, name="b.py", text="y = 1\n", msg="W1.5: other work")
    g(repo, "merge", "-q", "--no-ff", "claude/builder-w9.9", "-m", f"Merge\n\nPrincipal-Review: ship {head}")
    rec = {"tree": review.review_tree(repo), "branch": review.INTEGRATION_BRANCH, "verdict": "ship", "findings": []}
    gates.commit_record(rec, review.INTEGRATION_BRANCH)
    assert gates.ci(f"{base}..HEAD", review.INTEGRATION_BRANCH) == 1
    g(repo, "update-ref", f"refs/remotes/origin/{review.INTEGRATION_BRANCH}", "HEAD")   # pushed past the gate
    assert gates.ci(f"{base}..HEAD", review.INTEGRATION_BRANCH) == 1                    # CI still refuses it
    assert "Principal-Review" in capsys.readouterr().err


def test_plain_head_is_not_a_reviewed_gates_head(repo):
    change(repo, name="c.py", text="z = 1\n", msg="W9.9: plain")
    assert gates.gates_record_branch(g(repo, "rev-parse", "HEAD")) is None
    assert gates.gates_record_branch(gates_record(repo, "claude/gates-w9.9")) == "claude/gates-w9.9"


def github_merge_repo(repo, evil=False):
    """main <- PR merge of the integration branch, GitHub style (W1.23). The integration branch holds a gate change
    that passed there. Returns the merge commit."""
    integ = review.INTEGRATION_BRANCH
    (repo / "tools").mkdir(exist_ok=True)
    g(repo, "checkout", "-q", "-b", integ)
    change(repo, name="tools/gates.py", text="# checked on the integration branch\n", msg="W9.9: gate change")
    g(repo, "update-ref", f"refs/remotes/origin/{integ}", "HEAD")
    g(repo, "checkout", "-q", "main")
    change(repo, name="m.md", text="main only\n", msg="W9.8: on main")
    g(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    g(repo, "merge", "-q", "--no-ff", "--no-commit", integ)
    if evil:
        (repo / "tools" / "gates.py").write_text("# slipped in by the merge\n")
        g(repo, "add", "-A")
    g(repo, "commit", "-q", "-m", f"Merge pull request #1 from o/{integ}")
    return g(repo, "rev-parse", "HEAD")


def test_github_pr_merge_back_into_integration_passes(repo):
    m = github_merge_repo(repo)
    assert gates.checked_merge(m)
    assert gates.range_problems([m], review.INTEGRATION_BRANCH) == []


def test_merge_that_changes_a_gate_file_itself_fails(repo):
    m = github_merge_repo(repo, evil=True)
    assert not gates.checked_merge(m)
    assert any("gate file changed off" in p for p in gates.range_problems([m], review.INTEGRATION_BRANCH))


def test_checked_merge_fails_closed(repo):
    m = github_merge_repo(repo)
    g(repo, "update-ref", "-d", f"refs/remotes/origin/{review.INTEGRATION_BRANCH}")      # no integration ref
    assert not gates.checked_merge(m)
    assert gates.range_problems([m], "claude/x")


def test_checked_merge_needs_parents_on_main_or_integration(repo):
    base = g(repo, "rev-parse", "HEAD")
    (repo / "tools").mkdir(exist_ok=True)
    g(repo, "checkout", "-q", "-b", "claude/builder-w9.9")
    change(repo, name="tools/gates.py", text="# never checked\n", msg="W9.9: gate change off gates")
    g(repo, "update-ref", f"refs/remotes/origin/{review.INTEGRATION_BRANCH}", base)
    g(repo, "checkout", "-q", "main")
    change(repo, name="m.md", text="x\n", msg="W9.8: on main")
    g(repo, "merge", "-q", "--no-ff", "claude/builder-w9.9", "-m", "Merge pull request #2 from o/claude/builder-w9.9")
    m = g(repo, "rev-parse", "HEAD")
    assert not gates.checked_merge(m)                          # second parent is on neither branch
    g(repo, "update-ref", "refs/remotes/origin/main", m)       # even with the merge itself on main:
    assert not gates.checked_merge(m)                          # its gate file is from no integration parent
    assert gates.range_problems([m], review.INTEGRATION_BRANCH)


# ---------- boot: a broken gates.py must not lock a gates session out ----------

def boot_repo(tmp_path, branch, broken=True):
    r = tmp_path / "boot"
    (r / "tools").mkdir(parents=True)
    for f in ("gates_boot.py", "gates.py", "review.py"):
        (r / "tools" / f).write_text((ROOT / "tools" / f).read_text())
    if broken:
        (r / "tools" / "gates.py").write_text("def broken(:\n")
    git_init(r, branch)
    return r


def boot(r, mode, data):
    return subprocess.run([sys.executable, str(r / "tools" / "gates_boot.py"), mode], input=json.dumps(data),
                          capture_output=True, text=True, timeout=60).returncode


def edit(path):
    return {"tool_name": "Edit", "tool_input": {"file_path": path}}


def bash(cmd):
    return {"tool_name": "Bash", "tool_input": {"command": cmd}}


def test_boot_lists_same_gate_files():
    import gates_boot
    assert gates_boot.GATE_PATHS == gates.GATE_PATHS


def test_boot_repair_on_gates_branch(tmp_path):
    r = boot_repo(tmp_path, "claude/gates-w1.8")
    assert boot(r, "hook", edit("tools/gates.py")) == 0
    assert boot(r, "hook", edit(str(r / "tools" / "review" / "code.md"))) == 0
    assert boot(r, "hook", bash("git checkout -- tools/gates.py")) == 0
    assert boot(r, "hook", bash("git restore --staged tools/gates.py")) == 0
    for bad in (bash("ls"), edit("takeoff/x.py"), bash("git checkout -- tools/gates.py; git push"),
                bash("git checkout -- takeoff/x.py"), bash("git checkout main -- tools/gates.py"), "not json"):
        data = bad if isinstance(bad, dict) else {}
        assert boot(r, "hook", data) == 2, bad
    assert boot(r, "stop", {"session_id": "x"}) == 0                    # never loops
    assert boot(r, "session-start", {}) == 2


def test_boot_blocks_all_off_gates_branch(tmp_path):
    r = boot_repo(tmp_path, "claude/builder-w1.5")
    assert boot(r, "hook", edit("tools/gates.py")) == 2
    assert boot(r, "hook", bash("git checkout -- tools/gates.py")) == 2


def test_boot_runs_gates_when_it_imports(tmp_path):
    r = boot_repo(tmp_path, "claude/builder-w1.5", broken=False)
    assert boot(r, "hook", bash("ls")) == 0
    assert boot(r, "hook", {"tool_name": "Bash", "tool_input": {}}) == 2


# ---------- the push gate applies the same Principal-Review rule as CI ----------

@pytest.mark.parametrize("line,ok", [(lambda h: f"Principal-Review: ship {h}", True),
                                     (lambda h: f"Principal-Review: ship {h[:9]}", True),
                                     (lambda h: "Principal-Review: ship", False),
                                     (lambda h: "Principal-Review: ship 0000000", False)])
def test_push_gate_reviewed_gates_merge_into_integration(repo, monkeypatch, line, ok):
    calls = []
    monkeypatch.setattr(gates, "run_review", fake_review(["ship"], calls))
    principal_repo(repo, line)
    g(repo, "reset", "-q", "--hard", "HEAD~1")                              # drop the record: the gate reviews
    out = push(repo)
    if ok:
        assert out == [] and calls == ["ship"]
        assert gates.record_for(review.review_tree(repo))["verdict"] == "ship"
    else:
        assert any("Principal-Review" in p for p in out) and calls == []


def test_push_gate_and_ci_share_the_range_rule():
    import inspect
    assert "range_problems(commits, branch)" in inspect.getsource(gates.push_gate)
    assert "range_problems(commits, branch)" in inspect.getsource(gates.ci)


# ---------- a push must have its own Bash call (309bc5a went out unreviewed) ----------

ANDREI_309BC5A = ('git add -A && git commit -q -m "W1.13, W1.12: brief" && git fetch -q origin claude/modest-gates-qavxkg'
                  ' && git merge -q origin/claude/modest-gates-qavxkg; git push -q origin claude/modest-gates-qavxkg'
                  ' 2>&1 | tail -3; git log --oneline -3')


@pytest.mark.parametrize("cmd", [
    ANDREI_309BC5A,
    'git commit -q -m "W1.5: x" && git push',
    "git merge -q origin/x; git push",
    "git push $(git commit -q -m 'W1.5: x')",
    "python3 tools/x.py && git push",
    "bash -c 'git commit -m W1.5:x; git push'",
    "git push; git push",
    "git pull && git push",
    "cd /tmp && git push",
    "git -C /tmp/other push",
    "GIT_DIR=/tmp/x git push",
    "env GIT_WORK_TREE=/tmp/x git push",
])
def test_push_not_alone_blocks_before_any_review(repo, monkeypatch, cmd):
    ran = []
    monkeypatch.setattr(gates, "push_gate", lambda call, t0: ran.append(1) or [])
    monkeypatch.setattr(gates, "check_commit", lambda call: [])
    assert hook(cmd) == 2
    assert ran == []


@pytest.mark.parametrize("cmd", [
    "git push -q origin claude/builder-w1.5 2>&1 | tail -3; git log --oneline -3",
    "git push -u origin claude/builder-w1.5",
    "git status && git push && git log -1",
])
def test_push_alone_reaches_push_gate(repo, monkeypatch, cmd):
    ran = []
    monkeypatch.setattr(gates, "push_gate", lambda call, t0: ran.append(1) or [])
    assert hook(cmd) == 0 and ran == [1]
    assert hook(f"cd {repo.as_posix()} && {cmd}") == 0 and ran == [1, 1]   # as bash sees it (P117)


def test_309bc5a_shape_real_repo_is_blocked_and_head_unchanged(repo, monkeypatch):
    """The exact shape on a real repo whose HEAD is already reviewed: before the fix the gate passed on the old HEAD."""
    monkeypatch.setattr(gates, "run_review", fake_review(["ship"]))
    change(repo)
    assert push(repo) == []                                  # HEAD reviewed and recorded
    (repo / "a.py").write_text("x = 3\n")                    # new unreviewed work, to be committed in the same call
    assert hook(ANDREI_309BC5A.replace("claude/modest-gates-qavxkg", "claude/builder-w1.5")) == 2


def test_session_start_finds_a_shared_brief(repo, monkeypatch, capsys):
    (repo / "requirements" / "briefs").mkdir(parents=True)
    (repo / "requirements" / "briefs" / "W1.13-W1.12.md").write_text("# Brief W1.13, then W1.12\n")
    g(repo, "checkout", "-q", "-b", "claude/gates-w1.13")
    monkeypatch.setattr(gates, "install", lambda quiet=False: 0)
    assert gates.session_start(json.dumps({"session_id": "s2"})) == 0
    out = capsys.readouterr().out
    assert "Brief W1.13 (requirements/briefs/W1.13-W1.12.md)" in out


# ---------- merged branches: auto-delete selection, CI check, gated manual delete ----------

INTEG = review.INTEGRATION_BRANCH


@pytest.fixture
def remote_repo(tmp_path, monkeypatch):
    """A clone with a bare origin: main, the integration branch, and claude/* branches in every state."""
    origin = tmp_path / "origin.git"
    git_init(origin, bare=True)
    r = tmp_path / "work"
    g(tmp_path, "clone", "-q", str(origin), str(r))
    g(r, "config", "user.email", "t@example.com")
    g(r, "config", "user.name", "t")
    g(r, "checkout", "-q", "-b", "main")
    (r / "a.py").write_text("x = 1\n")
    g(r, "add", "-A")
    g(r, "commit", "-q", "-m", "W0.1: start")
    g(r, "push", "-q", "origin", "main")
    g(r, "checkout", "-q", "-b", INTEG)
    g(r, "push", "-q", "origin", INTEG)
    g(r, "push", "-q", "origin", f"{INTEG}:claude/fresh-w2.1")             # just created: on the first-parent chain
    for name, merge in (("claude/builder-w1.5", True), ("claude/open-w1.9", False), ("other/merged", True)):
        g(r, "checkout", "-q", "-b", name, INTEG)
        (r / f"{name.replace('/', '_')}.py").write_text("y = 1\n")
        g(r, "add", "-A")
        g(r, "commit", "-q", "-m", "W1.5: work")
        g(r, "push", "-q", "origin", name)
        g(r, "checkout", "-q", INTEG)
        if merge:
            g(r, "merge", "-q", "--no-ff", "-m", "Merge branch x", name)
    g(r, "push", "-q", "origin", INTEG)
    g(r, "fetch", "-q", "origin")
    monkeypatch.setattr(gates, "ROOT", r)
    return r


def test_merged_branches_selection(remote_repo):
    tip = g(remote_repo, "rev-parse", "origin/claude/builder-w1.5")
    assert gates.merged_branches() == [("claude/builder-w1.5", tip)]   # not unmerged, just created, integ, main, other/


def lease(repo, b):
    return f"--force-with-lease=refs/heads/{b}:{g(repo, 'rev-parse', 'origin/' + b)}"


def test_manual_delete_of_a_merged_branch(remote_repo):
    cmd = f"git push {lease(remote_repo, 'claude/builder-w1.5')} origin --delete claude/builder-w1.5"
    assert hook(cmd) == 0
    assert "delete claude/builder-w1.5" in (remote_repo / ".git" / "bt-loop.log").read_text()
    g(remote_repo, *cmd.split()[1:])                                   # the shape git itself accepts
    assert "claude/builder-w1.5" not in g(remote_repo, "ls-remote", "--heads", "origin")


def test_lease_refuses_a_branch_that_moved(remote_repo, tmp_path):
    old = lease(remote_repo, "claude/builder-w1.5")
    other = tmp_path / "other"                                          # a worker pushes new work after the check
    g(tmp_path, "clone", "-q", "-b", "claude/builder-w1.5", g(remote_repo, "remote", "get-url", "origin"), str(other))
    g(other, "-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "W1.5: more")
    g(other, "push", "-q", "origin", "claude/builder-w1.5")
    assert hook(f"git push {old} origin --delete claude/builder-w1.5") == 2   # gate: not merged any more
    r = subprocess.run(["git", "push", old, "origin", "--delete", "claude/builder-w1.5"], cwd=remote_repo,
                       capture_output=True, text=True)
    assert r.returncode != 0                                            # git: the lease refuses it too
    assert "claude/builder-w1.5" in g(remote_repo, "ls-remote", "--heads", "origin")


@pytest.mark.parametrize("cmd", [
    "git push origin --delete claude/builder-w1.5",                 # no lease
    "git push --force-with-lease=refs/heads/claude/builder-w1.5:" + "0" * 40 + " origin --delete claude/builder-w1.5",
    "git push --force-with-lease origin --delete claude/builder-w1.5",
    "git push origin --delete claude/open-w1.9",                    # unmerged
    "git push origin --delete claude/fresh-w2.1",                   # just created
    f"git push origin --delete {INTEG}",
    "git push origin --delete main",
    "git push origin --delete other/merged",                        # not claude/*
    "git push origin --delete claude/builder-w1.5 claude/open-w1.9",  # one bad name refuses all
    "git push origin --delete claude/gone",                         # not on the remote: fetch fails
    "git push --force origin --delete claude/builder-w1.5",
    "git push other --delete claude/builder-w1.5",
    "git push origin :claude/builder-w1.5",
    "git fetch -q origin && git push origin --delete claude/builder-w1.5",   # not alone
])
def test_manual_delete_refused(remote_repo, cmd):
    for b in ("claude/open-w1.9", "claude/fresh-w2.1"):         # a true lease, so only the merge rule refuses
        if cmd == f"git push origin --delete {b}":
            cmd = f"git push {lease(remote_repo, b)} origin --delete {b}"
    assert hook(cmd) == 2
    log = remote_repo / ".git" / "bt-loop.log"
    assert not log.exists() or "delete" not in log.read_text()


def test_check_fails_while_a_merged_branch_is_left(remote_repo, capsys):
    assert gates.main(["merged-branches", "--check"]) == 1
    assert "claude/builder-w1.5 " in capsys.readouterr().out
    g(remote_repo, "push", "-q", "origin", "--delete", "claude/builder-w1.5")
    g(remote_repo, "fetch", "-q", "--prune", "origin")
    assert gates.main(["merged-branches", "--check"]) == 0


def test_ci_reviewed_gates_merge_after_the_branch_is_deleted(remote_repo, monkeypatch):
    """Cleanup deletes claude/gates-* after the merge (only after CI passed). Then the merge counts for later
    ranges such as a PR into main; a re-run of the same integration range fails closed (W1.13b, Andrei)."""
    r = remote_repo
    g(r, "checkout", "-q", "-b", "claude/gates-w9.9", INTEG)
    (r / "tools").mkdir(exist_ok=True)
    (r / "tools" / "gates.py").write_text("# gate change\n")
    g(r, "add", "-A")
    g(r, "commit", "-q", "-m", "W9.9: gate change")
    head = gates_record(r, "claude/gates-w9.9")                        # the pushed head is the push gate's record
    g(r, "push", "-q", "origin", "claude/gates-w9.9")
    g(r, "checkout", "-q", INTEG)
    g(r, "merge", "-q", "--no-ff", "-m", f"Merge branch 'claude/gates-w9.9'\n\nPrincipal-Review: ship {head}",
      "claude/gates-w9.9")
    g(r, "fetch", "-q", "origin")
    real = gates.record_for                                             # no record for the merge itself: say ship
    monkeypatch.setattr(gates, "record_for", lambda tree, head="HEAD": real(tree, head) or {"verdict": "ship"})
    assert gates.ci("HEAD~1..HEAD", INTEG) == 0
    g(r, "push", "-q", "origin", "--delete", "claude/gates-w9.9")
    g(r, "fetch", "-q", "--prune", "origin")
    g(r, "branch", "-q", "-D", "claude/gates-w9.9")
    assert gates.ci("HEAD~1..HEAD", INTEG) == 1                         # fail closed: no branch, no earlier merge
    g(r, "push", "-q", "origin", INTEG)
    g(r, "fetch", "-q", "origin")
    assert gates.ci("HEAD~1..HEAD", INTEG) == 1                         # the merge being checked is not "earlier"
    assert gates.ci("HEAD~1..HEAD", "main") == 0                        # a PR into main: merge already on INTEG
    g(r, "commit", "-q", "--amend", "-m", "Merge branch 'claude/gates-w9.9'")   # no Principal-Review line
    assert gates.ci("HEAD~1..HEAD", "main") == 1


def test_ci_workflow_cleans_up_then_checks():
    yaml = pytest.importorskip("yaml")
    wf = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text())
    clean, test = wf["jobs"]["cleanup"], wf["jobs"]["test"]
    assert wf["permissions"] == {"contents": "read"} and clean["permissions"] == {"contents": "write"}
    assert f"refs/heads/{INTEG}" in clean["if"] and "push" in clean["if"]
    assert "gates.py merged-branches" in clean["steps"][1]["run"] and "GITHUB_STEP_SUMMARY" in clean["steps"][1]["run"]
    assert clean["needs"] == "test" and clean["if"].startswith("success()") and "needs" not in test
    steps = [st.get("run", "") for st in clean["steps"]]
    assert "--force-with-lease=" in steps[1] and "skipped" in steps[1]
    assert "--prune" in steps[2] and "merged-branches --check" in steps[2]


# ---------- record commits are signed when this environment signs commits ----------

@pytest.mark.parametrize("signing", [True, False])
def test_record_commit_signed_like_git_commit(repo, tmp_path, signing):
    if signing and git_version() < (2, 34):       # gpg.format ssh came in git 2.34 (P117: this laptop has 2.26)
        pytest.skip(f"ssh commit signing needs git 2.34 or later; this git is {'.'.join(map(str, git_version()))}")
    if signing:                                    # a stand-in ssh signer: git calls it as `-Y sign ... <file>`
        signer = tmp_path / "fake-ssh-keygen"
        signer.write_text('#!/bin/sh\nfor f; do :; done\nprintf -- "-----BEGIN SSH SIGNATURE-----\\nZmFrZQ==\\n'
                          '-----END SSH SIGNATURE-----\\n" > "$f.sig"\n')
        signer.chmod(0o755)
        (tmp_path / "k.pub").write_text("ssh-ed25519 AAAA test\n")
        g(repo, "config", "gpg.format", "ssh")
        g(repo, "config", "gpg.ssh.program", str(signer))
        g(repo, "config", "user.signingkey", str(tmp_path / "k.pub"))
        g(repo, "config", "commit.gpgsign", "true")
    else:
        g(repo, "config", "commit.gpgsign", "false")
    change(repo)
    new = gates.commit_record({"tree": review.review_tree(repo), "verdict": "ship", "findings": []},
                              "claude/builder-w1.5")
    raw = g(repo, "cat-file", "-p", new)
    assert ("gpgsig " in raw) is signing
    assert "committer t <t@example.com>" in raw                      # the committer comes from git config


# ---------- where first (W1.34) ----------

@pytest.fixture
def where_env(tmp_path, monkeypatch):
    log = tmp_path / "bt-where.log"
    monkeypatch.setenv("BT_WHERE_LOG", str(log))
    monkeypatch.setattr(gates, "_session_file", lambda sid: tmp_path / f"bt-session-{sid}")
    monkeypatch.setattr(gates, "_log", lambda msg: None)
    return log


def _edit_as(sid, path):
    return gates.hook(json.dumps({"session_id": sid, "tool_name": "Write", "tool_input": {"file_path": path}}))


def test_where_first_blocks_the_first_edit_until_a_query_is_logged(where_env, capsys):
    p = str(ROOT / "architecture" / "flows.md")
    assert _edit_as("s-new", p) == 2
    err = capsys.readouterr().err
    assert "python tools/where.py <topic>" in err and "bt-where.log" in err
    where_env.write_text(json.dumps({"session": "s-other", "topic": "judge"}) + "\n")
    assert _edit_as("s-new", p) == 2                                  # another session's query does not count
    with open(where_env, "a") as f:
        f.write("not json s-new\n" + json.dumps({"session": "s-new", "topic": "judge", "hits": {}}) + "\n")
    assert _edit_as("s-new", p) == 0


def test_where_first_a_bash_call_to_where_opens_edits(where_env):
    p = str(ROOT / "evals" / "x.py")
    assert _edit_as("s-bash", p) == 2
    assert gates.hook(json.dumps({"session_id": "s-bash", "tool_name": "Bash",
                                  "tool_input": {"command": "python tools/where.py judge"}})) == 0
    assert _edit_as("s-bash", p) == 0


def test_where_first_skips_files_outside_the_repo_and_hooks_without_a_session(where_env, tmp_path):
    assert _edit_as("s-out", str(tmp_path / "notes.md")) == 0
    assert gates.hook(json.dumps({"tool_name": "Edit", "tool_input": {"file_path": str(ROOT / "README.md")}})) == 0


def test_where_py_logs_every_query(tmp_path, monkeypatch):
    sys.path.insert(0, str(ROOT / "tools"))
    import where
    log = tmp_path / "w.log"
    monkeypatch.setenv("BT_WHERE_LOG", str(log))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "s-log")
    where.log_query("key set", {"Doc sections": ["a", "b"], "Code": []})
    row = json.loads(log.read_text().splitlines()[-1])
    assert row["session"] == "s-log" and row["topic"] == "key set" and row["hits"] == {"Doc sections": 2}
    assert row["time"] and "branch" in row
    monkeypatch.setenv("BT_WHERE_LOG", str(tmp_path / "no" / "such" / "dir" / "w.log"))
    where.log_query("x", {})                                          # a failed write never raises

def test_review_base_is_nearest_origin_branch(repo):
    main = g(repo, "rev-parse", "HEAD").strip()
    assert review.default_base(repo, "claude/builder-w1.5") == main          # nothing new: origin/main
    change(repo, text="x = 3\n", msg="W1.5: shared work")
    shared = g(repo, "rev-parse", "HEAD").strip()
    g(repo, "update-ref", "refs/remotes/origin/claude/shared", "HEAD")          # a pushed shared branch
    g(repo, "checkout", "-q", "-b", "claude/gates-new")
    change(repo, text="x = 4\n", msg="W1.5: gate fix")
    assert review.default_base(repo, "claude/gates-new") == shared           # its own commit only, not since main
    g(repo, "update-ref", "refs/remotes/origin/claude/gates-new", "HEAD")
    change(repo, text="x = 5\n", msg="W1.5: more")
    assert review.default_base(repo, "claude/gates-new") == g(repo, "rev-parse", "HEAD~1").strip()  # own branch first


def test_review_diff_leaves_out_merged_main(repo):
    """W1.70: a long-lived branch merges a big main change, then adds a small one: the review diff holds only its
    own change, not main's (the 441 KB block). Pushed branch work is left out too."""
    change(repo, name="b.py", text="y = 1\n", msg="W1.5: own pushed work")
    g(repo, "update-ref", "refs/remotes/origin/claude/builder-w1.5", "HEAD")      # the branch is on origin
    g(repo, "checkout", "-q", "-b", "side", "refs/remotes/origin/main")
    change(repo, name="big.md", text="main line\n" * 50_000, msg="W0.2: big main change")
    g(repo, "update-ref", "refs/remotes/origin/main", "HEAD")                      # main moved on
    g(repo, "checkout", "-q", "claude/builder-w1.5")
    g(repo, "merge", "-q", "--no-edit", "refs/remotes/origin/main")
    change(repo, name="c.py", text="z = 1\n", msg="W1.5: small own change")
    base = review.default_base(repo, "claude/builder-w1.5")
    assert review.changed_files(repo, base) == ["c.py"]                           # not big.md, not b.py
    assert review.default_base(repo, "claude/builder-w1.5") == base               # the same base each time (cache)
    assert len(g(repo, "diff", base, "HEAD")) < 1000                              # under any cap


def test_review_diff_shows_a_deleted_file_by_name_only(repo):
    """W1.152: a deleted file's text is not reviewed; its diff is the header alone, so a clean-up that
    deletes 6 MB of old code fits under the cap."""
    change(repo, name="old.py", text="dead = 1\n" * 50_000, msg="W1.5: big old file")
    base = g(repo, "rev-parse", "HEAD")
    g(repo, "rm", "-q", "old.py")
    g(repo, "commit", "-q", "-m", "W1.5: delete it")
    (d,) = [d for f, d in review.file_diffs(repo, base) if f == "old.py"]
    assert "deleted file" in d and "dead = 1" not in d and len(d) < 500
    assert sum(len(d.encode()) for _, d in review.file_diffs(repo, base)) < review.HARD_BYTES


def test_review_diff_collapses_removed_doc_lines(repo):
    """W1.153: a doc that drops most of its lines shows what it now says; each run of removed lines is one marker.
    The clean slate's docs were 616 KB of diff, mostly removed lines."""
    change(repo, name="doc.md", text="# head\n" + "".join(f"old {i}\n" for i in range(3000)) + "keep\n" + "".join(f"gone {i}\n" for i in range(5)),
           msg="W1.5: doc")
    base = g(repo, "rev-parse", "HEAD")
    change(repo, name="doc.md", text="# head\nnew line\nkeep\n", msg="W1.5: trim it")
    ((f, d),) = review.file_diffs(repo, base)
    assert f == "doc.md" and "old 7" not in d and "gone 2" not in d
    assert "-[... 3000 lines removed ...]" in d and "-[... 5 lines removed ...]" in d
    assert "+new line" in d and " keep" in d and "--- a/doc.md" in d and len(d) < 600


def test_review_diff_keeps_removed_code_lines(repo):
    """W1.153: only docs collapse; a code file keeps every removed line."""
    change(repo, name="calc.py", text="".join(f"x{i} = {i}\n" for i in range(50)), msg="W1.5: code")
    base = g(repo, "rev-parse", "HEAD")
    change(repo, name="calc.py", text="y = 1\n", msg="W1.5: trim it")
    ((f, d),) = review.file_diffs(repo, base)
    assert "-x7 = 7" in d and "lines removed" not in d


def test_review_diff_shows_a_move_as_a_rename(repo):
    """W1.152: a moved file is one change under its new path, with only its edits; not the whole text
    deleted and added again (a 421 KB data file moved was 842 KB of diff)."""
    change(repo, name="data.json", text="".join(f'"line {i}"\n' for i in range(20_000)), msg="W1.5: data")
    base = g(repo, "rev-parse", "HEAD")
    (repo / "method").mkdir()
    g(repo, "mv", "data.json", "method/data.json")
    g(repo, "commit", "-q", "-m", "W1.5: move it")
    assert review.changed_files(repo, base) == ["method/data.json"]
    ((f, d),) = review.file_diffs(repo, base)
    assert f == "method/data.json" and "rename from data.json" in d and '"line 7"' not in d and len(d) < 500


def test_review_diff_shows_no_markers_for_a_resolved_conflict(repo):
    """W1.132: a branch and main each add a row at the same place; the branch merges main keeping both. The W1.70
    base kept git's conflict markers, so the diff showed '-<<<<<<<' lines and the reviewer read them as committed
    markers (W1.127, 16 Dec: fix first twice). The base takes main's side of a conflicted file: the diff is the
    branch's own row only, no marker lines; a file without a conflict keeps the merged base."""
    change(repo, name="t.md", text="| head |\n| row 0 |\n", msg="W0.2: table")
    g(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    g(repo, "update-ref", "refs/remotes/origin/claude/builder-w1.5", "HEAD")       # the branch is on origin
    change(repo, name="t.md", text="| head |\n| row 0 |\n| row B |\n", msg="W1.5: branch row")
    change(repo, name="b.py", text="y = 1\n", msg="W1.5: own code")
    g(repo, "checkout", "-q", "-b", "side", "refs/remotes/origin/main")
    change(repo, name="t.md", text="| head |\n| row 0 |\n| row M |\n", msg="W0.3: main row")
    change(repo, name="m.py", text="m = 1\n", msg="W0.3: main code")
    g(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    g(repo, "checkout", "-q", "claude/builder-w1.5")
    g(repo, "update-ref", "refs/remotes/origin/claude/builder-w1.5", "HEAD")       # pushed before the merge
    subprocess.run(["git", "merge", "-q", "--no-edit", "refs/remotes/origin/main"], cwd=repo, capture_output=True)
    (repo / "t.md").write_text("| head |\n| row 0 |\n| row B |\n| row M |\n")       # both rows kept
    g(repo, "commit", "-qam", "W1.5: merge main")
    base = review.default_base(repo, "claude/builder-w1.5")
    d = g(repo, "diff", base, "HEAD")
    assert "<<<<<<<" not in d and ">>>>>>>" not in d and "=======" not in d, d
    assert g(repo, "diff", "--name-only", base, "HEAD").split() == ["t.md"]
    assert "+| row B |" in d and "+| row M |" not in d and "-| row M |" not in d       # main's row is context only
    assert review.default_base(repo, "claude/builder-w1.5") == base                # the same base each time (cache)


def test_touches_gate_names_gate_files_and_their_tests():
    for p in ("tools/gates.py", "tools/review/x.py", ".claude/settings.json", "tests/test_gates.py",
              "tests/test_sync.py", "pyproject.toml"):
        assert gates.touches_gate([p]), p
    assert not gates.touches_gate(["evals/x.py", "docs/a.md"])


def test_run_pytest_leaves_gate_suite_out_only_when_asked(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(gates.shutil, "which", lambda _: "uv")
    monkeypatch.setattr(gates, "run_bounded", lambda cmd, cwd, timeout: seen.append(cmd) or
                        subprocess.CompletedProcess(cmd, 0, "", ""))
    (tmp_path / "pyproject.toml").write_text("[tool.pytest.ini_options]\naddopts = \"-m 'not live'\"\n")
    assert gates.run_pytest(tmp_path, 10, gate_suite=False) is None
    assert gates.run_pytest(tmp_path, 10, gate_suite=True) is None
    assert seen[0][-2:] == gates.not_gate_suite(tmp_path) and "gate_suite" not in " ".join(seen[1])


def test_gate_suite_filter_is_pyprojects_own_plus_gate_suite():
    """W1.152: the push gate deselects exactly what a plain pytest deselects (pyproject addopts), plus gate_suite;
    the hand-copied list had gone stale."""
    addopts = re.search(r"""addopts\s*=\s*"-m '([^']*)'""", (ROOT / "pyproject.toml").read_text()).group(1)
    assert gates.not_gate_suite() == ["-m", f"{addopts} and not gate_suite"]


def test_gate_suite_filter_refuses_a_missing_or_unreadable_pyproject(tmp_path, monkeypatch):
    """W1.152, code guidelines rule 7: no silent default. No pyproject or no addopts -m: the push is blocked."""
    with pytest.raises(ValueError, match="cannot read"):
        gates.not_gate_suite(tmp_path)
    (tmp_path / "pyproject.toml").write_text("[tool.pytest.ini_options]\naddopts = \"-q\"\n")
    with pytest.raises(ValueError, match="no addopts"):
        gates.not_gate_suite(tmp_path)
    monkeypatch.setattr(gates.shutil, "which", lambda _: "uv")
    assert "cannot pick the tests" in gates.run_pytest(tmp_path, 10, gate_suite=False)


def test_push_runs_gate_suite_only_for_gate_changes_and_fails_closed(repo, monkeypatch):
    got = []
    monkeypatch.setattr(gates, "run_pytest", lambda cwd, timeout, gate_suite=True: got.append(gate_suite))
    monkeypatch.setattr(gates, "run_review", fake_review(["ship", "ship"]))
    change(repo)
    assert push(repo) == [] and got == [False]                                # a.py only: CI runs the gate's tests
    (repo / "tests").mkdir()
    change(repo, name="tests/test_sync.py", text="# gate test\n")
    assert push(repo) == [] and got == [False, True]                          # the gate's tests changed: run them
    base = review.default_base(repo, "claude/builder-w1.5")
    real = gates._git

    def broken(*args, **kw):
        if args[:2] == ("diff", "--name-only"):
            raise RuntimeError("git diff failed")
        return real(*args, **kw)
    monkeypatch.setattr(gates, "_git", broken)
    assert gates.wants_gate_suite(base) is True                               # git error: run them (fail closed)
    monkeypatch.setattr(gates, "_git", lambda *a, **k: "" if a[:2] == ("diff", "--name-only") else real(*a, **k))
    assert gates.wants_gate_suite(base) is True                               # empty list: run them
    assert gates.wants_gate_suite(review.EMPTY_TREE) is True


# ---------- W1.43: what is on origin/main has passed (ADR 0011) ----------

def _branch_merges_main_with_gate_change(repo, monkeypatch):
    """A worker branch already pushed once, then main gains a gate-file commit (a gated PR merge), then the branch
    merges main. Returns the commit sha of the gate change on main."""
    monkeypatch.setattr(gates, "run_review", fake_review(["ship", "ship"]))
    branch = "claude/builder-w1.5"
    change(repo, msg="W1.5: work")
    g(repo, "update-ref", f"refs/remotes/origin/{branch}", "HEAD")         # pushed before main moved
    g(repo, "checkout", "-q", "main")
    (repo / "tools").mkdir()
    change(repo, name="tools/gates.py", text="# reviewed on a gates branch\n", msg="W1.40: gate change")
    gate_sha = g(repo, "rev-parse", "HEAD")
    g(repo, "merge", "-q", "--no-ff", "-m", "Merge pull request #11", "HEAD~1")   # a merge commit on main too
    g(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    g(repo, "checkout", "-q", branch)
    g(repo, "merge", "-q", "--no-edit", "main")
    return gate_sha


def test_push_merging_main_with_gate_change_passes(repo, monkeypatch):
    _branch_merges_main_with_gate_change(repo, monkeypatch)
    assert push(repo) == []


def test_ci_push_range_merging_main_with_gate_change_passes(repo, monkeypatch, capsys):
    _branch_merges_main_with_gate_change(repo, monkeypatch)
    before = g(repo, "rev-parse", "refs/remotes/origin/claude/builder-w1.5")
    assert push(repo) == []
    assert gates.ci(f"{before}..HEAD", "claude/builder-w1.5") == 0, capsys.readouterr().err


def test_gate_change_on_branch_after_merging_main_still_refused(repo, monkeypatch, capsys):
    _branch_merges_main_with_gate_change(repo, monkeypatch)
    before = g(repo, "rev-parse", "refs/remotes/origin/claude/builder-w1.5")
    change(repo, name="tools/gates.py", text="# sneak on the branch\n", msg="W1.5: sneak")
    sneak = g(repo, "rev-parse", "HEAD")[:9]
    probs = push(repo)
    assert len([p for p in probs if "gate file" in p]) == 1 and sneak in " ".join(probs)
    rec = {"tree": review.review_tree(repo), "branch": "claude/builder-w1.5", "verdict": "ship", "findings": []}
    gates.commit_record(rec, "claude/builder-w1.5")
    assert gates.ci(f"{before}..HEAD", "claude/builder-w1.5") == 1
    assert "gate file" in capsys.readouterr().err


def test_ci_on_main_still_judges_its_own_range(repo, monkeypatch, capsys):
    base = g(repo, "rev-parse", "HEAD")
    g(repo, "checkout", "-q", "main")
    (repo / "tools").mkdir()
    change(repo, name="tools/gates.py", text="# direct\n", msg="W1.5: direct to main")
    g(repo, "update-ref", "refs/remotes/origin/main", "HEAD")              # CI on main: origin/main is the head
    assert gates.ci(f"{base}..HEAD", "main") == 1
    assert "gate file" in capsys.readouterr().err


def test_merge_of_main_that_rewrites_a_gate_file_refused(repo, monkeypatch):
    _branch_merges_main_with_gate_change(repo, monkeypatch)
    (repo / "tools" / "gates.py").write_text("# changed inside the merge\n")
    g(repo, "add", "-A")
    g(repo, "commit", "-q", "--amend", "--no-edit")                        # an evil merge: still two parents
    merge = g(repo, "rev-parse", "HEAD")
    assert not gates.main_merge(merge)
    assert any(merge[:9] in p and "gate file" in p for p in push(repo))
