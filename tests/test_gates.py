"""Gates (W1.1, W1.8): fail closed, commit gate bypass shapes, blocked files, gate files, push gate, Stop, CI."""
import base64
import fnmatch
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
    for bad in ["drawings/plan.pdf", "x/House.DWG", "context/scan.png", "takeoff.xlsx",
                "plugin/icon.png", "plugin/assets/icon.png", "out/review.v3.json", "jobs/review.md", "review.csv", "data/prices.csv",
                "evals/lines.csv", "x/evals/scores.csv", "x/history.csv", "examples/x/review.md", "examples/x/review.csv"]:
        assert gates.file_problem(bad), bad
    for ok in ["architecture/img/arch.png", "README.md", "tests/data/review.v1.json",
               "tests/data/review.md", "tests/data/a.csv", "takeoff/review.py",
               "takeoff/review.schema.v0.json", "evals/scores.csv", "evals/totals.csv",
               "evals/history.csv"]:
        assert gates.file_problem(ok) is None, ok


def test_blocked_list_is_one_list_and_gates_md_agrees():
    page = (ROOT / "architecture" / "design" / "gates.md").read_text()
    doc = gates.__doc__
    tokens = sorted(gates.BLOCKED_EXT | gates.IMAGE_EXT) + list(gates.OUTPUT_NAMES[:-1]) + [
        *gates.IMAGE_OK_DIRS, *gates.OUTPUT_OK_DIRS, *gates.LEDGERS]
    for t in tokens:
        assert t in doc, f"{t} missing from the gates.py docstring"
        assert t in page, f"{t} missing from gates.md"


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
          "head": {"ref": "claude/builder-w1.5", "sha": SHA, "repo": {"full_name": "o/r"}}}
    for k, v in kw.items():
        pr[k] = v
    return pr


def _run(name, status="completed", conclusion="success", slug="github-actions"):
    return {"name": name, "status": status, "conclusion": conclusion, "app": {"slug": slug}}


GREEN = [_run("test"), _run("test"), _run("actionlint"), _run("other-event-job", conclusion="skipped")]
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
    assert "merge PR #7 claude/builder-w1.5 -> main" in (tmp_path / "bt-loop.log").read_text()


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


def test_merge_refuses_saved_work_with_every_check_green(gh, capsys):           # W1.448, ADR 0210
    gh["pr"]["head"]["ref"] = "claude/saved-w1.5"
    assert hook(MERGE) == 2
    assert "never reviewed" in capsys.readouterr().err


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
    _pr(base={"ref": "claude/builder-w1.5", "sha": "b" * 40, "repo": {"full_name": "o/r"}}),  # not main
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
    for gate_file in ("tools/gates.py", "tools/review.py", "tools/review/code.md", ".claude/settings.json"):
        gh["files"] = ["tools/x.py", gate_file]                 # W1.157: gate files change the checks too
        assert hook(MERGE) == 2, gate_file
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


def test_a_branch_may_mend_as_often_as_it_needs(repo, monkeypatch):                # W1.450: no cap
    monkeypatch.setattr(gates, "run_review", fake_review(["fix first", "fix first", "fix first", "ship"]))
    for text in ("x = 2\n", "x = 3\n", "x = 4\n"):
        change(repo, text=text)
        assert "fix first" in push(repo)[0]
        assert "said 'fix first' for this tree" in push(repo)[0]                # the same tree is still refused
    change(repo, text="x = 5\n")
    assert push(repo) == []


def test_a_push_names_what_stops_it_and_not_the_remarks():
    f = {"file": "a.py", "problem": "wrong", "fix": "mend"}
    out = gates.findings_text({"findings": [{**f, "kind": "crash"}, {**f, "kind": "remark", "problem": "small"}, f]})
    assert out.count("wrong") == 2 and "small" not in out                       # a record from before kinds shows in full


def on_saved(repo, monkeypatch):
    """A claude/saved-* branch where a test run or a review would fail the test."""
    def never(*a, **k):
        raise AssertionError("a saved push runs no tests and no review")
    monkeypatch.setattr(gates, "run_pytest", never)
    monkeypatch.setattr(gates, "run_review", never)
    g(repo, "checkout", "-q", "-b", "claude/saved-w1.5")


def test_saved_branch_goes_up_with_no_review(repo, monkeypatch):                 # W1.448, ADR 0210
    monkeypatch.setattr(gates, "run_review", fake_review(["fix first"]))
    change(repo)
    assert "fix first" in push(repo)[0]                                        # turned down on its own branch
    on_saved(repo, monkeypatch)
    change(repo, text="x = 4\n")
    assert push(repo) == []
    assert gates.record_for(review.review_tree(repo)) is None                   # nothing says it was reviewed


@pytest.mark.parametrize("name, text, why", [
    ("plan.pdf", "x\n", "never go in git"), ("prices.csv", "a,b\n", "firm's storage"),
    ("k.py", "k = '" + "AKIA" + "A" * 16 + "'\n", "secret"), ("tools/gates.py", "# x\n", "gate file"),
    ("reviews/abc.json", "{}\n", "not a review record")])
def test_saved_branch_still_refuses_what_never_goes_up(repo, monkeypatch, name, text, why):
    on_saved(repo, monkeypatch)
    (repo / name).parent.mkdir(exist_ok=True)
    change(repo, name=name, text=text)
    g(repo, "rm", "-q", name)
    g(repo, "commit", "-q", "-m", "W1.5: taken out again")                      # still in the history that goes up
    assert any(why in p for p in push(repo))


def _record(tree="a" * 40, **kw):
    return json.dumps({"tree": tree, "verdict": "fix first", "findings": [], **kw})


@pytest.mark.parametrize("name, text, why", [
    ("abc.json", "{}\n", "not a review record"), ("a" * 40 + ".json", "{}\n", "not a review record"),
    ("a" * 40 + ".json", "not json\n", "not a review record"), ("a" * 40 + ".json", _record("b" * 40), "not a review record"),
    ("plan.pdf", "x\n", "not a review record"), ("a" * 40 + ".json", _record(note="AKIA" + "A" * 16), "secret")])
def test_saved_branch_reads_every_file_under_reviews(repo, monkeypatch, name, text, why):
    on_saved(repo, monkeypatch)                                                 # alone in its commit, and left there
    (repo / "reviews").mkdir()
    change(repo, name=f"reviews/{name}", text=text)
    assert any(why in p for p in push(repo))


ODD = "plan \u2013 caf\u00e9"                                                      # git quotes such a name unless asked with -z; legal on Windows


@pytest.mark.parametrize("name, text, why", [
    (f"{ODD}.pdf", "x\n", "never go in git"), (f"{ODD}.py", "k = '" + "AKIA" + "A" * 16 + "'\n", "secret"),
    (f"reviews/{ODD}.json", _record(), "not a review record"), (f"{ODD}.csv", "a,b\n", "firm's storage")])
def test_a_name_git_quotes_is_still_checked(repo, monkeypatch, name, text, why):          # W1.449
    on_saved(repo, monkeypatch)
    (repo / "reviews").mkdir()
    (repo / name).write_text(text)
    if not name.startswith("reviews/"):
        assert any(why in p for p in gates.files_check(False))                  # before the commit: not yet staged
        g(repo, "add", "-A")
        assert any(why in p for p in gates.files_check(True))                   # and staged
        g(repo, "reset", "-q")
    change(repo, name=name, text=text)
    assert any(why in p for p in push(repo))
    g(repo, "checkout", "-q", "-b", "claude/bim-w1.6")                          # an ordinary branch: the same check
    if not name.startswith("reviews/"):
        assert any(why in p for p in push(repo))


def test_saved_branch_takes_the_push_gates_own_records(repo, monkeypatch):
    on_saved(repo, monkeypatch)
    (repo / "reviews").mkdir()
    change(repo, name="reviews/" + "a" * 40 + ".json", text=_record())
    assert push(repo) == []


def test_saved_branch_is_red_in_ci_and_ends_the_turn_once_pushed(repo, monkeypatch, capsys):
    base = g(repo, "rev-parse", "HEAD").strip()
    on_saved(repo, monkeypatch)
    change(repo)
    assert gates.stop_reasons({"start": base})                                  # not up yet
    g(repo, "update-ref", "refs/remotes/origin/claude/saved-w1.5", "HEAD")
    assert gates.stop_reasons({"start": base}) == []
    assert gates.ci(f"{base}..HEAD", "claude/saved-w1.5") == 1
    assert "never reviewed" in capsys.readouterr().err


def test_stop_does_not_ask_for_mains_own_work(repo):                               # W1.450
    base = g(repo, "rev-parse", "HEAD").strip()
    change(repo)
    assert "1 commit(s) of yours" in gates.stop_reasons({"start": base})[0]
    g(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    assert gates.stop_reasons({"start": base}) == []                            # a new branch at main: nothing to push


def test_a_branch_cut_from_saved_work_is_reviewed_in_full(repo, monkeypatch):
    main = g(repo, "rev-parse", "HEAD").strip()
    on_saved(repo, monkeypatch)
    change(repo)
    g(repo, "update-ref", "refs/remotes/origin/claude/saved-w1.5", "HEAD")
    g(repo, "checkout", "-q", "-b", "claude/bim-w1.6")
    change(repo, text="x = 3\n")
    assert review.default_base(repo, "claude/bim-w1.6") == main                 # not the saved branch
    assert review.SAVED_REFS == "refs/remotes/origin/" + gates.SAVED_BRANCH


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
    monkeypatch.setattr(gates, "REVIEWER", tools / "review.py")
    orig = gates.run_review
    monkeypatch.setattr(gates, "REVIEW_TIMEOUT", 3)

    def run_review(cwd, branch, base, timeout):
        return orig(cwd, branch, base, timeout)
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
    monkeypatch.setattr(gates, "REVIEWER", slow / "review.py")
    rec = gates.run_review(repo, "claude/x", "HEAD", timeout=1)
    assert rec["verdict"] == "unavailable" and "longer than" in rec["reason"]


def test_review_crash_is_unavailable(repo, monkeypatch, tmp_path):
    bad = tmp_path / "tools"
    bad.mkdir()
    (bad / "review.py").write_text("print('reviewer: no blockers')\n")
    monkeypatch.setattr(gates, "REVIEWER", bad / "review.py")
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


def pr_into_main(repo, branch="claude/gates-w9.9", evil=False):
    """A claude/* branch with a gate change, merged into main by a pull request, GitHub style. Returns the base."""
    base = g(repo, "rev-parse", "HEAD")
    g(repo, "checkout", "-q", "-b", branch)
    (repo / "tools").mkdir(exist_ok=True)
    change(repo, name="tools/gates.py", text="# v2\n", msg="W9.9: gate change")
    gates_record(repo, branch)
    g(repo, "checkout", "-q", "main")
    change(repo, name="m.md", text="main only\n", msg="W9.8: on main")
    g(repo, "merge", "-q", "--no-ff", "--no-commit", branch)
    if evil:
        (repo / "tools" / "gates.py").write_text("# slipped in by the merge\n")
        g(repo, "add", "-A")
    g(repo, "commit", "-q", "-m", f"Merge pull request #1 from o/{branch}")
    g(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    return base


def test_ci_on_main_takes_a_gates_pr_merge(repo, capsys):
    """W1.157: gate changes reach main only by a pull request merge; the PR's own CI judged them on its head."""
    base = pr_into_main(repo)
    assert gates.ci(f"{base}..HEAD", "main") == 0
    capsys.readouterr()


def test_ci_on_main_refuses_a_merge_that_rewrites_a_gate_file(repo, capsys):
    base = pr_into_main(repo, evil=True)
    assert gates.ci(f"{base}..HEAD", "main") == 1
    assert "gate file changed off" in capsys.readouterr().err


def test_ci_on_main_refuses_a_gate_commit_made_on_main(repo, capsys):
    base = g(repo, "rev-parse", "HEAD")
    (repo / "tools").mkdir(exist_ok=True)
    change(repo, name="tools/gates.py", text="# straight onto main\n", msg="W9.9: gate change")
    g(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    assert gates.ci(f"{base}..HEAD", "main") == 1
    assert "gate file changed off" in capsys.readouterr().err


def test_gate_commit_off_a_gates_branch_still_refused(repo, capsys):
    """The pull request's own CI: a gate change on a non-gates branch fails there, so the merge gate never takes it."""
    base = g(repo, "rev-parse", "HEAD")
    g(repo, "checkout", "-q", "-b", "claude/builder-w9.9")
    (repo / "tools").mkdir(exist_ok=True)
    change(repo, name="tools/gates.py", text="# off gates\n", msg="W9.9: gate change")
    gates_record(repo, "claude/builder-w9.9")
    assert gates.ci(f"{base}..HEAD", "claude/builder-w9.9") == 1
    assert "gate file changed off" in capsys.readouterr().err


def test_ci_range_already_on_main_is_skipped(repo, capsys):
    """L10 (W1.157): a range wholly on origin/main used to print 'checked 0 commit(s)'."""
    base = g(repo, "rev-parse", "HEAD")
    change(repo, msg="W9.8: on main")
    g(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    assert gates.ci(f"{base}..HEAD", "claude/builder-w9.9") == 0
    out = capsys.readouterr().out
    assert "range on main: skipped" in out and "checked 0" not in out


def test_no_integration_branch_left():
    """W1.157: work goes on a branch and a PR into main; no integration branch, no Principal-Review merges."""
    import inspect
    assert not hasattr(review, "INTEGRATION_BRANCH")
    src = inspect.getsource(gates)
    for gone in ("Principal-Review", "merged_branches", "integration branch"):
        assert gone not in src, gone
    assert gates.main(["merged-branches"]) == 1
    yaml = pytest.importorskip("yaml")
    wf = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text())
    assert set(wf["jobs"]) == {"actionlint", "tests", "test"}             # `tests`: the two halves (W1.473)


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


# ---------- the push gate applies the same range rule as CI ----------

def test_push_gate_and_ci_share_the_range_rule():
    import inspect
    assert "range_problems(commits, branch)" in inspect.getsource(gates.push_gate)
    assert "range_problems(commits, branch)" in inspect.getsource(gates.ci)


# ---------- a push must have its own Bash call (309bc5a went out unreviewed) ----------

SHAPE_309BC5A = ('git add -A && git commit -q -m "W1.13, W1.12: brief" && git fetch -q origin claude/shared-w1.1'
                  ' && git merge -q origin/claude/shared-w1.1; git push -q origin claude/shared-w1.1'
                  ' 2>&1 | tail -3; git log --oneline -3')


@pytest.mark.parametrize("cmd", [
    SHAPE_309BC5A,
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
    assert hook(SHAPE_309BC5A.replace("claude/shared-w1.1", "claude/builder-w1.5")) == 2


def test_session_start_finds_a_shared_brief(repo, monkeypatch, capsys):
    (repo / "requirements" / "briefs").mkdir(parents=True)
    (repo / "requirements" / "briefs" / "W1.13-W1.12.md").write_text("# Brief W1.13, then W1.12\n")
    g(repo, "checkout", "-q", "-b", "claude/gates-w1.13")
    monkeypatch.setattr(gates, "install", lambda quiet=False: 0)
    assert gates.session_start(json.dumps({"session_id": "s2"})) == 0
    out = capsys.readouterr().out
    assert "Brief W1.13 (requirements/briefs/W1.13-W1.12.md)" in out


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
    monkeypatch.setattr(gates, "unopened", lambda *a: [])          # big picture first: tests/test_big_picture.py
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


# ---------- a join of main that is not committed yet (W1.590) ----------

GATE = "tools/gates.py"


def _joining(repo, *texts):
    """main gets a gate file, once for each text, and a branch that has none of it joins main, not committed yet."""
    branch = g(repo, "rev-parse", "--abbrev-ref", "HEAD")
    change(repo, name="own.txt", text="the branch's own\n", msg="W1.5: own")
    g(repo, "checkout", "-q", "main")
    (repo / "tools").mkdir(exist_ok=True)
    for text in texts:
        change(repo, name=GATE, text=text, msg="W1.5: gates")
    g(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    g(repo, "checkout", "-q", branch)
    g(repo, "merge", "-q", "--no-commit", "--no-ff", "main")


def _refused():
    """What the hook says before the commit, and git's own hook of what is staged."""
    return [[p for p in gates.files_check(staged) if "gate files change only" in p] for staged in (False, True)]


def test_a_join_of_main_with_mains_own_gate_file_passes(repo):
    _joining(repo, "# on main\n")
    assert _refused() == [[], []]
    g(repo, "commit", "-q", "-m", "W1.5: main joined")
    assert gates.main_merge(g(repo, "rev-parse", "HEAD"))                 # the push gate and CI say the same


def test_a_gate_file_of_main_with_one_byte_other_is_refused_staged_or_not(repo):
    _joining(repo, "# on main\n")
    (repo / GATE).write_text("# on main \n")
    assert _refused()[0]                                                   # `git commit -a` would take it
    g(repo, "add", "-A")
    assert all(_refused())
    (repo / GATE).write_text("# on main\n")                                # put back in the folder alone: the staged one counts
    assert all(_refused())


def test_a_gate_file_changed_beside_the_join_is_refused(repo):
    _joining(repo, "# on main\n")
    (repo / "tools" / "review.py").write_text("# the branch's own\n")
    g(repo, "add", "-A")
    assert [[p.split(":")[0] for p in x] for x in _refused()] == [["tools/review.py"]] * 2


def test_the_gate_file_of_an_older_main_is_refused(repo):
    _joining(repo, "# on main\n", "# on main, later\n")
    g(repo, "merge", "--abort")
    g(repo, "merge", "-q", "--no-commit", "--no-ff", "main~1")
    assert (repo / GATE).read_text() == "# on main\n" and all(_refused())


def test_a_gate_file_that_main_took_away_still_blocks_a_join(repo):
    _joining(repo, "# on main\n")
    g(repo, "commit", "-q", "-m", "W1.5: main joined")
    branch = g(repo, "rev-parse", "--abbrev-ref", "HEAD")
    g(repo, "checkout", "-q", "main")
    g(repo, "rm", "-q", GATE)
    g(repo, "commit", "-q", "-m", "W1.5: gone")
    g(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    g(repo, "checkout", "-q", branch)
    g(repo, "merge", "-q", "--no-commit", "--no-ff", "main")
    assert not (repo / GATE).exists() and all(_refused())


def test_a_gate_file_that_is_gone_or_a_link_in_its_place_is_refused(repo):
    _joining(repo, "# on main\n")
    (repo / "same.txt").write_text("# on main\n")
    (repo / GATE).unlink()
    assert _refused()[0]
    if os.name != "nt":
        (repo / GATE).symlink_to(repo / "same.txt")                         # its bytes are main's, and it is no file of main's
        assert _refused()[0]


def test_with_no_origin_main_a_join_is_refused(repo):
    _joining(repo, "# on main\n")
    g(repo, "update-ref", "-d", "refs/remotes/origin/main")
    assert all(_refused())


def test_an_ordinary_commit_with_mains_gate_file_is_refused(repo):
    _joining(repo, "# on main\n")
    g(repo, "merge", "--abort")
    g(repo, "checkout", "-q", "main", "--", GATE)
    assert all(_refused())


def test_a_join_of_main_and_another_branch_at_once_is_refused(repo):
    _joining(repo, "# on main\n")
    at = repo / ".git" / "MERGE_HEAD"
    at.write_text(at.read_text() + g(repo, "rev-parse", "HEAD") + "\n")     # git names only the first of them when asked
    assert all(_refused())


def test_a_join_of_another_branch_is_refused_though_the_file_is_mains(repo):
    _joining(repo, "# on main\n")
    g(repo, "merge", "--abort")
    branch = g(repo, "rev-parse", "--abbrev-ref", "HEAD")
    g(repo, "checkout", "-q", "-b", "other", "main")
    change(repo, name="other.txt", text="not on main\n", msg="W1.5: other")
    g(repo, "checkout", "-q", branch)
    g(repo, "merge", "-q", "--no-commit", "--no-ff", "other")
    assert all(_refused())


# ---------- the drawing reader's layers (W1.178) ----------

CORE, HABITS, FINDERS = "bim/reader/core", "bim/reader/habits", "bim/reader/finders"
BAND_TEST = ("from bim.reader.core.bands import Band\n\n\ndef test_two_bands_meet():\n"
             "    a = Band('a', (1, 0), (0, 1), 0, 300, 0, 5000, frozenset({'hatch'}), ('c1',))\n"
             "    assert a.thickness == 300\n")


def put(repo, files: dict, msg: str):
    """One commit writing each path (None deletes it)."""
    for name, text in files.items():
        p = repo / name
        if text is None:
            g(repo, "rm", "-q", name)
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    g(repo, "add", "-A")
    g(repo, "commit", "-q", "-m", msg)


def layer_probs(repo, base):
    commits = g(repo, "rev-list", "--reverse", f"{base}..HEAD").split()
    return gates.layer_problems(commits, "HEAD")


def test_layers_file_is_the_one_list():
    """The gate reads tools/layers.json; the design names the same paths; the merge gate refuses its paths."""
    lay = gates.load_layers()
    assert lay["core"]["path"] == CORE + "/" and lay["habits"]["path"] == HABITS + "/"
    assert lay["finders"]["path"] == FINDERS + "/"
    assert {"bim.reader.finders", "bim.reader.habits", "bim.reader.expert", "bim.reader.labels"} <= set(
        lay["core"]["may_not_import"])
    assert "bim.reader.habits" in lay["finders"]["may_not_import"]
    assert set(lay["florin_merges"]) == {CORE + "/", "tools/layers.json"}
    doc = (ROOT / "architecture" / "design" / "testing.md").read_text()
    assert "## Gates that enforce the layers" in doc
    for p in (CORE, HABITS, FINDERS, "tools/layers.json", "Core change: "):
        assert p in doc, p


def test_layers_absent_paths_pass(repo):
    """Until W1.177 merges there is no core, no habits: the layer gates pass cleanly."""
    base = g(repo, "rev-parse", "HEAD")
    put(repo, {"bim/reader/resolver.py": "from bim.reader.labels import x\n"}, "W1.5: outside the layers")
    assert layer_probs(repo, base) == []
    assert gates.import_problems("HEAD") == []


@pytest.mark.parametrize("path,text", [
    (f"{CORE}/resolve.py", "import bim.reader.habits.duplex\n"),
    (f"{CORE}/resolve.py", "from bim.reader.finders.hatch import find\n"),
    (f"{CORE}/resolve.py", "from bim.reader import labels\n"),
    (f"{CORE}/resolve.py", "from bim.reader.expert import ask\n"),
    (f"{CORE}/resolve.py", "from ..habits import duplex\n"),                      # relative
    (f"{CORE}/sub/deep.py", "from ...finders import hatch\n"),
    (f"{CORE}/__init__.py", "from ..labels import Label\n"),
    (f"{CORE}/resolve.py", "import importlib\nm = importlib.import_module('bim.reader.habits.x')\n"),
    (f"{CORE}/resolve.py", "def f():\n    from bim.reader.finders import two_line\n"),   # inside a function
    (f"{FINDERS}/hatch.py", "from bim.reader.habits.duplex import tweak\n"),
    (f"{FINDERS}/hatch.py", "from ..habits import duplex\n"),
    (f"{HABITS}/duplex.py", "from bim.reader.habits.f005 import tweak\n"),
    (f"{HABITS}/duplex.py", "from . import f005\n"),
    (f"{HABITS}/duplex/__init__.py", "from ..f005 import tweak\n"),
    (f"{CORE}/broken.py", "def (:\n"),                                             # cannot parse: fails closed
])
def test_import_gate_refuses(repo, path, text):
    put(repo, {path: text}, "W1.5: import")
    probs = gates.import_problems("HEAD")
    assert probs and path in probs[0], probs


@pytest.mark.parametrize("path,text", [
    (f"{CORE}/resolve.py", "from bim.reader.core.bands import Band\nfrom .bands import Band\nimport math\n"),
    (f"{CORE}/resolve.py", "from bim.reader import core\nfrom bim.reader.validator import check\n"),
    (f"{FINDERS}/hatch.py", "from bim.reader.core.bands import Band\nfrom .geometry import x\n"),
    (f"{HABITS}/duplex.py", "from bim.reader.core.bands import Band\nfrom bim.reader.finders import hatch\n"),
    (f"{HABITS}/duplex/__init__.py", "from .rules import r\nfrom bim.reader.habits.duplex.rules import r\n"),
    (f"{HABITS}/__init__.py", "from . import duplex, f005\n"),                     # the habits index may list them
])
def test_import_gate_allows(repo, path, text):
    put(repo, {path: text}, "W1.5: import")
    assert gates.import_problems("HEAD") == []


def test_core_change_needs_the_line_and_a_hand_built_band_test(repo):
    put(repo, {f"{CORE}/bands.py": "class Band:\n    pass\n", "tests/test_bands.py": BAND_TEST},
        "W1.5: start the core\n\nCore change: the first core file")
    base = g(repo, "rev-parse", "HEAD")
    put(repo, {f"{CORE}/bands.py": "class Band:\n    x = 1\n"}, "W1.5: tweak the core")
    probs = layer_probs(repo, base)
    assert any("Core change: <reason>" in p for p in probs), probs                 # no line
    assert any("builds Band objects by hand" in p for p in probs), probs          # no test

    g(repo, "reset", "-q", "--hard", base)
    put(repo, {f"{CORE}/bands.py": "class Band:\n    x = 1\n"},
        "W1.5: tweak the core\n\nCore change: walls under 50 mm are noise")
    probs = layer_probs(repo, base)
    assert len(probs) == 1 and "builds Band objects by hand" in probs[0], probs   # the line alone is not enough

    put(repo, {"tests/test_bands.py": BAND_TEST + "\n\ndef test_more():\n    assert True\n"}, "W1.5: its test")
    assert layer_probs(repo, base) == []                                           # a later commit of the same change


@pytest.mark.parametrize("test_text", [
    "def test_x():\n    assert 1\n",                                               # no Band
    "import fitz\n" + BAND_TEST,                                                    # reads a PDF
    BAND_TEST + "\nPLAN = 'tests/data/plan.pdf'\n",                                  # names a drawing
    "from bim.printer import print_sheet\n" + BAND_TEST,                             # draws a sheet
])
def test_core_change_test_must_build_bands_by_hand(repo, test_text):
    base = g(repo, "rev-parse", "HEAD")
    put(repo, {f"{CORE}/bands.py": "class Band:\n    pass\n", "tests/test_bands.py": test_text},
        "W1.5: core\n\nCore change: start")
    assert any("builds Band objects by hand" in p for p in layer_probs(repo, base))


def test_core_and_habits_not_in_one_commit(repo):
    base = g(repo, "rev-parse", "HEAD")
    put(repo, {f"{CORE}/bands.py": "class Band:\n    pass\n", f"{HABITS}/duplex.py": "X = 1\n",
               "tests/test_bands.py": BAND_TEST}, "W1.5: both\n\nCore change: start")
    probs = layer_probs(repo, base)
    assert len(probs) == 1 and "both bim/reader/core/ and bim/reader/habits/" in probs[0], probs
    g(repo, "reset", "-q", "--hard", base)
    put(repo, {f"{CORE}/bands.py": "class Band:\n    pass\n", "tests/test_bands.py": BAND_TEST},
        "W1.5: core\n\nCore change: start")
    put(repo, {f"{HABITS}/duplex.py": "X = 1\n"}, "W1.5: habit")
    assert layer_probs(repo, base) == []                                           # two commits: fine


def test_core_deleted_is_a_core_change(repo):
    put(repo, {f"{CORE}/old.py": "X = 1\n", "tests/test_bands.py": BAND_TEST}, "W1.5: core\n\nCore change: start")
    base = g(repo, "rev-parse", "HEAD")
    put(repo, {f"{CORE}/old.py": None}, "W1.5: drop it")
    assert any("Core change: <reason>" in p for p in layer_probs(repo, base))


def test_ci_runs_the_layer_gates(repo, monkeypatch, capsys):
    monkeypatch.setattr(gates, "run_review", fake_review(["ship"]))
    base = g(repo, "rev-parse", "HEAD")
    put(repo, {f"{CORE}/resolve.py": "from bim.reader.habits import duplex\n"}, "W1.5: core leaks")
    assert any("may not import" in p for p in push(repo))                          # the push gate refuses it too
    rec = {"tree": review.review_tree(repo), "branch": "claude/builder-w1.5", "verdict": "ship", "findings": []}
    gates.commit_record(rec, "claude/builder-w1.5")
    assert gates.ci(f"{base}..HEAD", "claude/builder-w1.5") == 1
    err = capsys.readouterr().err
    assert "may not import" in err and "Core change: <reason>" in err


def test_merge_main_bringing_core_is_not_this_branchs_core_change(repo):
    """A merge of main that brings someone else's core change is judged on main's PR, not again here."""
    g(repo, "checkout", "-q", "-b", "side", "refs/remotes/origin/main")
    put(repo, {f"{CORE}/bands.py": "class Band:\n    pass\n", "tests/test_bands.py": BAND_TEST},
        "W1.6: core\n\nCore change: start")
    g(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    g(repo, "checkout", "-q", "claude/builder-w1.5")
    base = g(repo, "rev-parse", "HEAD")
    put(repo, {"b.py": "y = 1\n"}, "W1.5: own")
    g(repo, "merge", "-q", "--no-edit", "refs/remotes/origin/main")
    commits = g(repo, "rev-list", "--reverse", f"{base}..HEAD", "--not", "refs/remotes/origin/main").split()
    assert gates.layer_problems(commits, "HEAD") == []


def test_merge_refused_when_pr_touches_core_or_the_layers_file(gh):
    for f in (f"{CORE}/resolve.py", f"{CORE}/sub/x.py", "tools/layers.json"):
        gh["files"] = ["tools/x.py", f]
        assert hook(MERGE) == 2, f
    gh["files"] = ["tools/x.py", f"{HABITS}/duplex.py", f"{FINDERS}/hatch.py", "bim/reader/corex.py"]
    assert hook(MERGE) == 0                                    # habits and finders: the manager merges


# ---------- firm take-offs: the answer-key builder only (W1.196) ----------

BKT = "s3://builders-estimate-jobs-090536882862"
AK = "answer-key"                                              # the guarded folder, spelled once here


def test_must_refuse_bash_naming_the_raw_take_offs():
    for cmd in (f"aws s3 ls {BKT}/takeoff/{AK}/",
                f"aws s3 cp {BKT}/takeoff/{AK}/F-002/takeoff.xlsx /tmp/x",
                f"aws s3 cp {BKT}/takeoff/{AK}/F-002/ /tmp/x --recursive --profile default",
                f"aws s3 ls {BKT}/jobs/",
                f"aws s3 ls {BKT}/jobs",
                f"cat ~/bt/{AK}/F-002/takeoff.csv",
                f"ls /home/x/{AK}",
                f"python -m evals.judge_flow --golden ~/bt/{AK}/drawn --runs r",
                f"python -m evals.expected_set sum --golden ~/bt/{AK}/drawn --out e --job F-002 > /tmp/leak",
                f"python -m evals.expected_set sum --golden ~/bt/{AK}/d --out e --job F-002; cat ~/bt/{AK}/d/x",
                f"aws s3 cp {BKT}/takeoff/{AK}/x /tmp/x --profile bt-answer-key && cat /tmp/x",
                f"bash -c 'cat ~/bt/{AK}/x'",
                f"echo $(cat ~/bt/{AK.upper()}/x)"):
        assert hook(cmd) == 2, cmd
        assert gates.firm_raw_bash_problem(cmd), cmd


def test_the_answer_key_build_commands_may_name_them():
    for cmd in ((f"python -m evals.expected_set rewrite --golden ~/bt/{AK}/drawn --keyset k.json --out e "
                 f"--job F-002 --run 1"),
                f"uv run python -m evals.drawn_set --golden ~/bt/{AK}/ideal --out ~/bt/{AK}/drawn --jobs F-002",
                f"cd ~/bt && python3 -m evals.drawn --golden {AK}/ideal --extract x --jobs F-002",
                f"aws s3 sync {BKT}/takeoff/{AK}/ ~/bt/{AK}/ --profile bt-answer-key",
                f"aws s3 ls {BKT}/jobs/ --profile=bt-answer-key"):
        assert gates.firm_raw_bash_problem(cmd) is None, cmd


def test_everyday_commands_and_words_pass():
    for cmd in (f"aws s3 ls {BKT}/takeoff/drawings/F-002/", f"aws s3 ls {BKT}/takeoff/expected/",
                "python -m evals.expected_judge --expected ~/bt/expected --run r --job F-002",
                "git log --grep 'answer key builder'", "echo the answer-key builder", "ls jobs/", "echo answer-keys", "cat my-answer-key/x"):
        assert gates.firm_raw_bash_problem(cmd) is None, cmd


def test_must_refuse_read_grep_glob_and_edit_paths_into_them():
    for tool, ti in (("Read", {"file_path": f"/home/x/bt/{AK}/F-002/takeoff.csv"}),
                     ("Grep", {"pattern": "x", "path": f"/home/x/bt/{AK}"}),
                     ("Glob", {"pattern": f"**/{AK}/**"}),
                     ("Read", {"file_path": f"C:\\bt\\{AK}\\F-002\\t.csv"}),
                     ("Write", {"file_path": f"/home/x/bt/{AK}/F-002/new.csv", "content": "1"}),
                     ("Edit", {"file_path": f"/home/x/bt/{AK}/x.json", "old_string": "a", "new_string": "b"})):
        assert hook(tool_name=tool, tool_input=ti) == 2, (tool, ti)
    for cmd in (f"Get-Content C:\\bt\\{AK}\\F-002\\t.csv", f"Get-ChildItem ~/bt/{AK}",
                f"Select-String -Path ~/bt/{AK}/*.csv -Pattern x"):
        assert hook(tool_name="PowerShell", tool_input={"command": cmd}) == 2, cmd
    assert hook(tool_name="Read", tool_input={"file_path": str(ROOT / "AGENTS.md")}) == 0
    assert hook(tool_name="Grep", tool_input={"pattern": "require", "path": str(ROOT / "evals")}) == 0


def test_settings_send_read_grep_and_glob_to_the_hook():
    s = json.loads((ROOT / ".claude" / "settings.json").read_text())
    m = s["hooks"]["PreToolUse"][0]["matcher"].split("|")
    assert {"Read", "Grep", "Glob", "Bash", "PowerShell", "Edit", "Write", "MultiEdit", "NotebookEdit"} <= set(m)


def test_must_refuse_code_naming_them_outside_the_build_modules(repo):
    put(repo, {"evals/expected_set.py": f"SRC = '{BKT}/takeoff/{AK}/'\n",
               "evals/drawn_set.py": f"D = '~/bt/{AK}/ideal'\n", "tools/ok.py": "X = 'takeoff/drawings/'\n"},
        "W1.196: build modules may")
    assert gates.firm_raw_code_problems("HEAD") == []
    put(repo, {"tools/sneak.py": f"P = '{BKT}/jobs/B-001/'\n"}, "W1.196: sneak")
    probs = gates.firm_raw_code_problems("HEAD")
    assert len(probs) == 1 and probs[0].startswith("tools/sneak.py: 1:"), probs
    put(repo, {"tools/sneak.py": "x = 1\n", "evals/score2.sh": f"aws s3 ls {BKT}/takeoff/{AK}/\n"},
        "W1.196: sneak 2")
    assert [p.split(":")[0] for p in gates.firm_raw_code_problems("HEAD")] == ["evals/score2.sh"]


def test_the_repo_names_them_only_in_the_build_modules():
    assert gates.firm_raw_code_problems("HEAD") == []


def test_the_aws_policies_lock_the_same_prefixes_the_gate_names():
    """tools/aws/: everyday allows only its list and denies the answer-key prefixes; the builder role reads them."""
    every = json.loads((ROOT / "tools" / "aws" / "everyday-policy.json").read_text())
    key = json.loads((ROOT / "tools" / "aws" / "answer-key-policy.json").read_text())
    bucket = "arn:aws:s3:::builders-estimate-jobs-090536882862"
    deny = [s for s in every["Statement"] if s["Effect"] == "Deny"]
    denied = {r for s in deny for r in ([s["Resource"]] if isinstance(s["Resource"], str) else s["Resource"])}
    for p in gates.ANSWER_KEY_S3:
        assert any(fnmatch.fnmatchcase(f"{bucket}/{p}F-002/takeoff.csv", r) for r in denied), p
    allowed = {r for s in every["Statement"] if s["Effect"] == "Allow" and "s3:GetObject" in s["Action"]
               for r in s["Resource"]}
    assert allowed and all(not r.startswith(f"{bucket}/{p}") for r in allowed for p in gates.ANSWER_KEY_S3)
    for s in every["Statement"]:                               # a bare list shows every key name: folders only
        pre = s.get("Condition", {}).get("StringLike", {}).get("s3:prefix", []) + \
            s.get("Condition", {}).get("StringEquals", {}).get("s3:prefix", [])
        if s["Effect"] == "Allow" and ("" in pre or "takeoff/" in pre):
            assert s["Condition"]["StringEquals"].get("s3:delimiter") == "/", s["Sid"]
            assert "StringLike" not in s["Condition"], s["Sid"]
    got = {r for s in key["Statement"] if s["Effect"] == "Allow" and "s3:GetObject" in s["Action"]
           for r in s["Resource"]}
    assert all(any(fnmatch.fnmatchcase(f"{bucket}/{p}F-002/takeoff.csv", r) for r in got) for p in gates.ANSWER_KEY_S3)


# The layout moved (data-map.md, W1.208): the drawings-only and ideal sets sit inside our outputs folder.
MOVED = ("takeoff/bt-cloud/drawn-set-v2", "takeoff/bt-cloud/ideal-tagged-v2")


def test_must_refuse_the_firm_lines_where_they_sit_today():
    for d in MOVED:
        name = d.rsplit("/", 1)[1]
        for cmd in (f"aws s3 ls {BKT}/{d}/", f"aws s3 ls {BKT}/{d}", f"aws s3 sync {BKT}/{d}/ /tmp/x",
                    f"aws s3 cp {BKT}/{d}/F-002/takeoff.csv - --profile default",
                    f"aws s3api get-object --bucket b --key {d}/F-002/takeoff.csv /tmp/x",
                    f"cat ~/bt/{name}/F-002/takeoff.csv", f"cat {name}/F-002/takeoff.csv", f"ls ~/bt/{name};ls",
                    f"cat ~/bt/{name[:-1]}*/F-002/takeoff.csv", f"cat ~/bt/{name[:-3]}/F-002/takeoff.csv",
                    f"python -m evals.judge_flow --golden ~/bt/{name} --runs r",
                    f"python -m evals.expected_judge --golden ~/bt/{name} --run r --job F-002",
                    f"python -m evals.expected_judge --expected {BKT}/{d}/ --run r --job F-002"):
            assert hook(cmd) == 2, cmd
        assert hook(tool_name="Read", tool_input={"file_path": f"/home/x/bt/{name}/F-002/takeoff.csv"}) == 2
        assert hook(tool_name="Grep", tool_input={"pattern": "x", "path": f"/home/x/bt/{name}"}) == 2
        assert hook(tool_name="Glob", tool_input={"pattern": f"**/{name}/**"}) == 2
        assert hook(tool_name="PowerShell", tool_input={"command": f"Get-Content C:\\bt\\{name}\\t.csv"}) == 2


def test_must_refuse_the_drawings_only_prefix_by_its_name_in_s3paths():
    for cmd in ("""python -c "from evals import s3paths as S; print(S.local_dir(S.uri('drawn_set')))" """,
                """python -c 'from evals import s3paths as S; print(S.PREFIXES["drawn_set"])' """):
        assert hook(cmd) == 2, cmd


def test_must_refuse_a_copy_of_a_whole_folder_above_them():
    for above in ("", "/", "/takeoff", "/takeoff/", "/takeoff/bt-cloud", "/takeoff/bt-cloud/"):
        for cmd in (f"aws s3 sync {BKT}{above} /tmp/x", f"aws s3 cp {BKT}{above} /tmp/x --recursive",
                    f"aws s3 cp --recursive '{BKT}{above}' /tmp/x", f"aws s3 mv {BKT}{above} /tmp/x --recursive",
                    f"python -m evals.expected_judge --expected {BKT}{above} --run r --job F-002"):
            assert hook(cmd) == 2, cmd
        assert gates.firm_raw_bash_problem(f"aws s3 sync {BKT}{above} /tmp/x --profile bt-answer-key") is None


def test_must_refuse_the_second_firms_jobs_by_key():
    for cmd in ("aws s3api get-object --bucket b --key jobs/B-001/q.xlsx /tmp/x",
                "aws s3api list-objects-v2 --bucket b --prefix jobs/"):
        assert hook(cmd) == 2, cmd


def test_must_refuse_a_cd_into_the_folder_because_it_outlives_the_call():
    for name in (AK, "drawn-set-v2", "ideal-tagged-v2"):
        assert hook(f"cd ~/bt/{name}") == 2
        assert hook(f"cd ~/bt/{name} && python -m evals.expected_set sum --golden . --out e --job F-002") == 2


def test_the_newer_answer_key_builders_may_name_them():
    for cmd in (f"python -m evals.team prepare --golden ~/bt/drawn-set-v2 --base e --job F-002 --refs R1 --scope s --out t",
                f"uv run python -m evals.answer_key build --base e --edits x --golden ~/bt/{AK}/d --out o --job F-002",
                f"aws s3 sync {BKT}/takeoff/bt-cloud/drawn-set-v2/ ~/bt/drawn-set-v2/ --profile bt-answer-key"):
        assert gates.firm_raw_bash_problem(cmd) is None, cmd
    for m in gates.ANSWER_KEY_FILES:                           # a renamed or removed builder must leave the list
        assert (ROOT / m).exists(), m


def test_everyday_commands_on_todays_layout_pass():
    for cmd in ("python -m evals.expected_judge --run ~/bt/run --job F-002 --job F-007",
                f"aws s3 sync {BKT}/takeoff/bt-cloud/calibrated/ /tmp/c", f"aws s3 ls {BKT}/takeoff/bt-cloud/",
                f"aws s3 cp {BKT}/takeoff/bt-cloud/job-cards/ /tmp/c --recursive", f"aws s3 ls {BKT}/takeoff/",
                f"aws s3 sync /tmp/r {BKT}/takeoff/bt-cloud/real-run-x/", "cat ~/bt/calibrated/expected-set.json",
                "python tools/where.py drawn_set", "uv run pytest -q tests/test_drawn_set.py",
                "git log -- evals/drawn_set.py", "grep -rn drawn-set-v2 architecture", "cat x/drawn-set.json",
                "python tools/real_run.py --upload x"):
        assert gates.firm_raw_bash_problem(cmd) is None, cmd


def test_must_refuse_code_naming_todays_folders_outside_the_build_modules(repo):
    put(repo, {"evals/team.py": f"D = '{MOVED[0]}/'\n", "evals/answer_key.py": f"D = '{MOVED[1]}/'\n",
               "evals/s3paths.py": "P = 'drawn-set-v2/'\n", "evals/drawn_set.py": "M = 'drawn-set.json'\n",
               "tools/ok.py": "M = 'drawn-set.json'\nfrom evals import drawn_set\n"}, "W1.196: builders may")
    assert gates.firm_raw_code_problems("HEAD") == []
    put(repo, {"tools/a.py": f"D = '{MOVED[0]}/'\n", "tools/b.py": "D = S.uri('drawn_set')\n",
               "tools/c.py": f"D = '{MOVED[1]}'\n", "bim/d.py": 'D = S.PREFIXES["drawn_set"]\n'}, "W1.196: sneak")
    assert sorted(p.split(":")[0] for p in gates.firm_raw_code_problems("HEAD")) == [
        "bim/d.py", "tools/a.py", "tools/b.py", "tools/c.py"]


def test_must_refuse_a_guarded_folder_named_bare_and_relative():
    for name in (AK, "drawn-set-v2", "ideal-tagged-v2", "drawn-set*"):
        for cmd in (f"cd {name}", f"pushd {name}", f"ls {name}", f"ls -la '{name}'", f"cp -r {name} /tmp/x",
                    f"mv {name} x", f"tar cf x.tar {name}", f"tar -C {name} -cf x.tar .", f"find {name} -type f",
                    f"grep -r wall {name}", f"grep -A 3 wall {name}", f"grep -rne wall {name}", f"rg wall {name}",
                    f"rg --files {name}", f"git grep --no-index wall {name}", f"git add {name}",
                    f"cd ~/bt && cd {name}; ls", f"D={name}; ls $D", f"for d in {name}; do ls $d; done",
                    f"bash -c 'cd {name}; ls'", f"env -C {name} ls", f"echo {name} | xargs ls",
                    f"python -m evals.judge_flow --golden {name} --runs r",
                    f"python -m evals.judge_flow --golden={name} --runs r",
                    f"cd {name} && python -m evals.expected_set sum --golden . --out e --job F-002"):
            assert gates.firm_raw_bash_problem(cmd), cmd
            assert hook(cmd) == 2, cmd
        for tool, ti in (("Grep", {"pattern": "x", "path": name}), ("Glob", {"pattern": "**/*", "path": name}),
                         ("Glob", {"pattern": name}), ("Grep", {"pattern": "x", "glob": name}),
                         ("Read", {"file_path": name}), ("Write", {"file_path": name, "content": "x"}),
                         ("NotebookEdit", {"notebook_path": name})):
            assert hook(tool_name=tool, tool_input=ti) == 2, (tool, ti)
        for cmd in (f"Get-ChildItem {name}", f"Get-ChildItem -Path '{name}'"):
            assert gates.firm_raw_powershell_problem(cmd), cmd
            assert hook(tool_name="PowerShell", tool_input={"command": cmd}) == 2, cmd


def test_the_names_as_text_pass():
    for cmd in (f"grep -rn {AK} architecture", f"grep -rn -e {AK} architecture", f"rg -A 3 {AK} tools",
                f"git grep {AK}", f"git log --grep {AK}", f"echo {AK}", f"python tools/where.py {AK}",
                "python -m evals.drawn_set --golden drawn-set-v2 --out o --jobs F-002"):    # the builder, bare name
        assert gates.firm_raw_bash_problem(cmd) is None, cmd
    assert gates.firm_raw_path_problem({"pattern": AK, "path": "architecture"}, "Grep") is None
    assert gates.firm_raw_powershell_problem(f"Select-String -Pattern {AK} -Path AGENTS.md") is None


def test_the_push_gate_and_ci_run_the_firm_take_off_code_scan(repo, monkeypatch, capsys):
    """A non-builder file naming a guarded folder stops the push and fails CI; without it both pass."""
    monkeypatch.setattr(gates, "run_review", fake_review(["ship", "ship"]))
    base = g(repo, "rev-parse", "HEAD")
    change(repo)
    assert push(repo) == []
    assert gates.ci(f"{base}..HEAD", "claude/builder-w1.5") == 0
    capsys.readouterr()
    for name, text in (("sneak.py", f"D = '{MOVED[0]}/'\n"), ("sneak.py", f"D = Path('{AK}')\n")):
        change(repo, name=name, text=text, msg="W1.5: sneak")
        probs = push(repo)
        assert len(probs) == 1 and probs[0].startswith("sneak.py: 1:"), probs
        assert gates.ci(f"{base}..HEAD", "claude/builder-w1.5") == 1
        assert "sneak.py: 1:" in capsys.readouterr().err


def test_the_guard_covers_the_s3_map():
    """The guarded folders are the ones evals/s3paths.py and data-map.md name today."""
    from evals import s3paths as S
    assert S.PREFIXES["drawn_set"] in gates.ANSWER_KEY_S3
    text = (ROOT / "architecture" / "design" / "data-map.md").read_text()
    for p in gates.ANSWER_KEY_S3:
        assert f"`{p.removeprefix(S.ROOT)}`" in text, p
        if p != "jobs/":                                       # jobs/ needs the s3:// or --key in front
            assert gates.FIRM_RAW_RE.search(p), p
    for name, p in S.PREFIXES.items():
        assert bool(gates.FIRM_RAW_RE.search(p)) == (name == "drawn_set"), name


def _allows(policy: dict, action: str, key: str = "", delimiter: str = "") -> bool:
    """A small IAM reader for our own policies: an explicit deny wins, else any allow. key is the object, or the
    prefix of a listing."""
    bucket, hit = "arn:aws:s3:::builders-estimate-jobs-090536882862", set()
    for s in policy["Statement"]:
        res = [s["Resource"]] if isinstance(s["Resource"], str) else s["Resource"]
        listing = action.startswith("s3:List")
        ok = action in s["Action"] and any(fnmatch.fnmatchcase(bucket if listing else f"{bucket}/{key}", r) for r in res)
        for op, cond in s.get("Condition", {}).items():
            for k, vals in cond.items():
                vals = [vals] if isinstance(vals, str) else vals
                have = {"s3:prefix": key, "s3:delimiter": delimiter}[k]
                ok = ok and any(have == v if op == "StringEquals" else fnmatch.fnmatchcase(have, v) for v in vals)
        if ok:
            hit.add(s["Effect"])
    return hit == {"Allow"}


def test_the_aws_policies_on_todays_layout():
    from evals import s3paths as S
    every, key = (json.loads((ROOT / "tools" / "aws" / f"{n}-policy.json").read_text()) for n in ("everyday", "answer-key"))
    for p in gates.ANSWER_KEY_S3 + ("takeoff/bt-cloud/drawn-set-v3/",):
        for act in ("s3:GetObject", "s3:PutObject", "s3:DeleteObject", "s3:GetObjectVersion"):
            assert not _allows(every, act, p + "F-002/takeoff.csv"), (act, p)
        assert not _allows(every, "s3:ListBucket", p), p
        assert _allows(key, "s3:GetObject", p + "F-002/takeoff.csv") and _allows(key, "s3:ListBucket", p), p
    for name, p in S.PREFIXES.items():
        if name != "drawn_set":                                # what works on main today still works
            assert _allows(every, "s3:GetObject", p + "F-002/x.json") and _allows(every, "s3:ListBucket", p), name
    assert _allows(every, "s3:PutObject", S.PREFIXES["real_run"] + "x/t.json")
    # a folder nobody listed (the firm's own take-offs' prefix is not recorded in git) is closed, not open
    assert not _allows(every, "s3:GetObject", "takeoff/some-other-folder/takeoff.xlsx")
    for top in ("", "takeoff/", "takeoff/bt-cloud/"):          # folder names only, never every key below
        assert _allows(every, "s3:ListBucket", top, "/") and not _allows(every, "s3:ListBucket", top), top
    stmt = json.loads((ROOT / "tools" / "aws" / "bucket-policy-statement.json").read_text())
    for p in gates.ANSWER_KEY_S3[:-1]:                         # jobs/ is shared with the estimate product
        assert any(fnmatch.fnmatchcase(f"arn:aws:s3:::{S.BUCKET}/{p}x", r) for r in stmt["Resource"]), p
    assert not any("jobs/" in r or r.endswith(("takeoff/*", "bt-cloud/*")) for r in stmt["Resource"])
