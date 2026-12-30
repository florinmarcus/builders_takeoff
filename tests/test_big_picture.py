"""Big picture first (W4.2): pages opened before an edit, a commit or a worker, and briefs that name principles.
Each rule has a must-refuse and a must-pass. The hook is fed JSON; no real hook is installed."""
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.gate_suite   # tests of the gate itself, as tests/test_gates.py

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gates  # noqa: E402
from tests.gitinit import git_init  # noqa: E402

ARCH = "architecture/ARCHITECTURE.md"
BIM, MODEL = "architecture/design/bim.md", "architecture/design/bim-model.md"
READER = "architecture/design/bim-reader.md"
FLOWS = ("# Flow map\n\n| Code path | Flow doc |\n|---|---|\n| `bim/` | `architecture/design/bim.md` |\n"
         "| `bim/reader/` | `architecture/design/bim-reader.md` |\n| `evals/` | `architecture/design/unwritten.md` |\n")
PAGE = "# Architecture\n\n## Principles\n\nThe route: PDF -> draft.\n\n1. **Valid.** See ([x](y.md)).\n2. **Read.**\n\n## Next\n"
GOOD = "# Brief\n\n## Principles that apply\n- Principle 2: the new count is read from the BIM model.\n\n## Report\n"


def g(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True).stdout.strip()


def put(repo, name, text):
    p = repo / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def commit(repo, msg, **files):
    for name, text in files.items():
        put(repo, name.replace("__", "/"), text)
    g(repo, "add", "-A")
    g(repo, "commit", "-q", "-m", msg)
    return g(repo, "rev-parse", "HEAD")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    r = tmp_path / "repo"
    git_init(r)
    g(r, "config", "user.email", "t@example.com")
    g(r, "config", "user.name", "t")
    for name, text in {ARCH: PAGE, "architecture/flows.md": FLOWS, BIM: "b\n", MODEL: "m\n", READER: "r\n",
                       "bim/plans.py": "x = 1\n", "bim/reader/walls.py": "x = 1\n", "README.md": "hi\n",
                       "evals/a.py": "x = 1\n", "requirements/briefs/W0.1.md": "# Old brief, no section\n",
                       "requirements/briefs/W0.7-W0.8.md": "# Old shared brief\n"}.items():
        put(r, name, text)
    commit(r, "W0.1: start")
    g(r, "update-ref", "refs/remotes/origin/main", "HEAD")
    g(r, "checkout", "-q", "-b", "claude/builder-w1.5")
    monkeypatch.setattr(gates, "ROOT", r)
    monkeypatch.setattr(gates, "where_asked", lambda sid: True)       # where first has its own tests
    return r


def call(repo, tool, ti, agent=None, cwd=None, sid="s1", mode=gates.hook):
    data = {"session_id": sid, "tool_name": tool, "tool_input": ti, "cwd": str(cwd or repo)}
    if agent:
        data |= {"agent_id": agent, "agent_type": "general-purpose"}
    return mode(json.dumps(data))


def edit(repo, name, tool="Edit", **kw):
    return call(repo, tool, {"file_path": str(repo / name)}, **kw)


def bash(repo, cmd, **kw):
    return call(repo, "Bash", {"command": cmd}, **kw)


def read(repo, *names, **kw):
    for n in names:
        assert call(repo, "Read", {"file_path": str(repo / n)}, mode=gates.opened, **kw) == 0


# ---------- edits ----------

@pytest.mark.parametrize("tool", gates.EDIT_TOOLS)
def test_an_edit_waits_for_the_architecture_and_the_mapped_page(repo, tool, capsys):
    assert edit(repo, "bim/reader/walls.py", tool) == 2
    err = capsys.readouterr().err
    assert ARCH in err and READER in err and BIM not in err           # the exact pages: the longest row wins
    read(repo, ARCH)
    assert edit(repo, "bim/reader/walls.py", tool) == 2
    err = capsys.readouterr().err
    assert READER in err and ARCH not in err
    read(repo, READER)
    assert edit(repo, "bim/reader/walls.py", tool) == 0
    assert edit(repo, "bim/plans.py", tool) == 2                      # another folder, another page


def test_a_file_with_no_mapped_page_needs_the_architecture_only(repo):
    assert edit(repo, "README.md") == 2
    read(repo, ARCH)
    assert edit(repo, "README.md") == 0
    assert edit(repo, "evals/a.py") == 0                              # its page is not written yet: nobody locked out


def test_edits_outside_the_repo_and_input_without_a_session_are_not_checked(repo, tmp_path):
    assert edit(tmp_path, "notes.md") == 0
    data = {"tool_name": "Edit", "tool_input": {"file_path": str(repo / "README.md")}}
    assert gates.hook(json.dumps(data)) == 0


def test_where_first_still_comes_first(repo, monkeypatch, capsys):
    monkeypatch.setattr(gates, "where_asked", lambda sid: False)
    read(repo, ARCH)
    assert edit(repo, "README.md") == 2
    assert "tools/where.py" in capsys.readouterr().err


# ---------- what counts as opened ----------

@pytest.mark.parametrize("cmd,counts", [
    (f"cat {ARCH}", True), (f"cat {{r}}/{ARCH}", True), (f"head -50 ./{ARCH}", True),
    (f"cd {{r}} && sed -n 1,20p {ARCH}", True), (f"cd bim && cat {{r}}/{ARCH}", True), (f"cat $PWD/{ARCH}", False),
    ("cd architecture && cat ARCHITECTURE.md", False), (f"cd /tmp && cat {ARCH}", False),
    (f"cat {ARCH} | wc -l", False), (f"cat {ARCH} > /dev/null", False), (f"sed -i s/a/a/ {ARCH}", False),
    (f"ls {ARCH}", False), (f"grep x {ARCH}", False), ("cat architecture/NOPE.md", False), (f"echo {ARCH}", False)])
def test_a_plain_cat_counts_as_opened(repo, cmd, counts):
    assert bash(repo, cmd.replace("{r}", repo.as_posix())) == 0
    assert edit(repo, "README.md") == (0 if counts else 2)


def test_a_helper_agent_does_not_inherit_its_parents_reading(repo, capsys):
    read(repo, ARCH)
    assert edit(repo, "README.md") == 0
    assert edit(repo, "README.md", agent="a1") == 2
    assert "its parent's reading does not count" in capsys.readouterr().err
    read(repo, ARCH, agent="a1")
    assert edit(repo, "README.md", agent="a1") == 0
    assert edit(repo, "README.md", agent="a2") == 2                   # nor its sister's
    assert edit(repo, "README.md", sid="s2") == 2                     # nor another session's


@pytest.mark.parametrize("stdin", ["not json", "[]", "{}", '{"session_id": "s", "tool_input": {"file_path": 3}}'])
def test_reading_is_never_blocked(repo, stdin, monkeypatch):
    assert gates.opened(stdin) == 0
    monkeypatch.setattr(gates, "opened_pages", lambda *a: 1 / 0)      # notes that crash still let reads through
    read(repo, ARCH)
    assert bash(repo, f"cat {ARCH}") == 0


def test_a_broken_line_in_the_log_is_skipped(repo):
    read(repo, ARCH)
    log = repo / ".git" / gates.OPENED_LOG
    log.write_text("s1 not json\n[\"s1\"]\n" + log.read_text())
    assert edit(repo, "README.md") == 0


def test_the_log_is_written_only_by_the_gate(repo):
    assert bash(repo, f"echo x >> .git/{gates.OPENED_LOG}") == 2


# ---------- commits ----------

def test_a_commit_waits_for_the_page_of_every_file_in_it(repo, capsys):
    (repo / ".git" / "hooks" / "commit-msg").write_text("gates.py")
    put(repo, "bim/plans.py", "x = 2\n")                              # as a shell edit would
    put(repo, "bim/reader/new.py", "x = 2\n")                         # untracked: a git add may be in the same call
    read(repo, ARCH, BIM)
    assert bash(repo, "git add -A && git commit -m 'W1.5: x'") == 2
    err = capsys.readouterr().err
    assert f"{READER} (for bim/reader/new.py)" in err and BIM not in err
    read(repo, READER)
    assert bash(repo, "git add -A && git commit -m 'W1.5: x'") == 0


def test_an_amend_counts_the_files_of_the_last_commit(repo):
    commit(repo, "W1.5: x", bim__plans="x = 3\n")
    read(repo, ARCH)
    assert bash(repo, "git commit --amend -m 'W1.5: y'") == 2
    assert bash(repo, "git commit --am -m 'W1.5: y'") == 2             # git takes a short form
    read(repo, BIM)
    assert bash(repo, "git commit --amend -m 'W1.5: y'") == 0


@pytest.fixture
def worktree(repo):
    """A helper agent's worktree inside the main checkout, as Claude Code makes them, with a file changed."""
    wt = repo / ".claude" / "worktrees" / "agent-1"
    g(repo, "worktree", "add", "-q", "-b", "claude/bim-w1.6", str(wt))
    put(wt, "bim/plans.py", "x = 9\n")
    return wt


HEREDOC = "git add -A && git commit -m \"$(cat <<'EOF'\nW1.6: x (y)\n\ncd /tmp && git -C /x push; it's fine\nEOF\n)\""


@pytest.mark.parametrize("cmd", [
    "git commit -m 'W1.6: x'", "git add -A && git commit -m 'W1.6: cd /tmp && git -C /x'", HEREDOC,
    "git add -A && git commit -qF /tmp/msg && git log --oneline -1", "git commit -C HEAD",
    "cd {wt} && git commit -m 'W1.6: x'", "cd {wt} && " + HEREDOC, "cd '{wt}'\ngit commit -m 'W1.6: x'",
    "cd /no/such/folder; git commit -m 'W1.6: x'", "cd /tmp && ls & git commit -m 'W1.6: x'"])
def test_a_commit_is_judged_in_the_checkout_it_runs_in(repo, worktree, cmd, capsys):
    """The normal ways to commit, from the hook input's folder or after one leading cd. A leading cd that did not
    take hold (no such folder, a background list) leaves the commit in the first folder: both are judged."""
    (repo / ".git" / "hooks" / "commit-msg").write_text("gates.py")
    cwd = repo if "{wt}" in cmd else worktree
    cmd = cmd.replace("{wt}", worktree.as_posix())
    assert bash(repo, cmd, cwd=cwd, agent="a1") == 2
    assert f"{BIM} (for bim/plans.py)" in capsys.readouterr().err
    read(worktree, ARCH, BIM, agent="a1")                             # the worktree's own copy counts
    assert bash(repo, cmd, cwd=cwd, agent="a1") == 0


def test_an_edit_in_a_worktree_has_the_page_of_its_own_path(repo, worktree, capsys):
    assert edit(worktree, "bim/plans.py", agent="a1") == 2
    err = capsys.readouterr().err
    assert "edit bim/plans.py" in err and BIM in err


@pytest.mark.parametrize("cmd", [
    "(cd {o} && ls) && {c}", "bash -c 'cd {o} && ls'; {c}", "pushd {o} && popd && {c}", "cd {o}; cd -; {c}",
    "echo $(cd {o}; ls); {c}", "cd {o} && cd {r} && {c}", "cd $X && {c}", "cd bim && {c}", "cd {r}/bim/.. && {c}",
    "ls && cd {o} && {c}", "cd {o} || {c}", "git -C {o} commit -m 'W1.5: x'", "git -C {o} status; {c}",
    "bash -c \"cd {o}; {c}\"", "env -C {o} {c}", "env --chdir={o} {c}", "GIT_DIR=/x/.git {c}",
    "export GIT_WORK_TREE=/x; {c}", "git --git-dir=/x/.git commit -m 'W1.5: x'",
    "git --work-tree /x commit -m 'W1.5: x'"])
def test_a_commit_beside_any_other_change_of_folder_is_refused(repo, tmp_path, cmd, capsys):
    read(repo, ARCH, BIM, MODEL, READER)                              # refused for its shape, whatever was opened
    cmd = cmd.format(o=(tmp_path / "other").as_posix(), r=repo.as_posix(), c="git commit -m 'W1.5: x'")
    assert bash(repo, cmd) == 2
    assert "in its own call" in capsys.readouterr().err
    assert bash(repo, cmd.replace("commit -m 'W1.5: x'", "status")) == 0       # with no commit: never blocked


def test_a_call_with_no_commit_is_never_blocked_by_its_folders(repo):
    assert bash(repo, "cd bim && ls && cd .. && cd evals && ls && cd .. && cd architecture && cd .. && cat $X") == 0
    assert bash(repo, "; ".join(["cd bim", "cd .."] * 40)) == 0


def test_a_page_read_in_a_blocked_call_does_not_count(repo):
    put(repo, "bim/plans.py", "x = 2\n")
    cmd = f"cat {ARCH} && cat {BIM} && git commit -am 'W1.5: x'"
    assert bash(repo, cmd) == 2
    assert bash(repo, cmd) == 2                                       # the first call never ran


def test_a_commit_in_another_repo_is_not_checked(repo, tmp_path):
    git_init(tmp_path / "other")
    assert bash(repo, f"cd {(tmp_path / 'other').as_posix()} && git commit -m 'W1.5: x'") == 0


def test_a_merge_leaves_out_what_the_other_side_brought(repo):
    g(repo, "checkout", "-q", "main")
    commit(repo, "W0.2: main moves", **{"bim__plans.py": "x = 5\n", "README.md": "main\n"})
    g(repo, "checkout", "-q", "claude/builder-w1.5")
    commit(repo, "W1.5: mine", **{"README.md": "mine\n"})
    subprocess.run(["git", "merge", "main"], cwd=repo, capture_output=True)      # README.md conflicts
    read(repo, ARCH)
    assert bash(repo, "git add -A && git commit -m 'Merge main'") == 0           # bim/plans.py is main's work
    put(repo, "bim/plans.py", "x = 6\n")
    assert bash(repo, "git add -A && git commit -m 'Merge main'") == 2           # now it is ours too


# ---------- workers ----------

@pytest.mark.parametrize("tool,ti", [
    ("Agent", {"subagent_type": "general-purpose"}), ("Task", {"subagent_type": "fork"}), ("Agent", {}),
    ("Workflow", {"script": "x"}), ("mcp__claude-code-remote__create_session", {"prompt": "Work: other, x"})])
def test_a_worker_waits_for_three_pages(repo, tool, ti, capsys):
    read(repo, ARCH, BIM)
    assert call(repo, tool, ti) == 2
    err = capsys.readouterr().err
    assert MODEL in err and ARCH not in err
    read(repo, MODEL)
    assert call(repo, tool, ti) == 0


@pytest.mark.parametrize("kind", ["Explore", "web-fetch", "claude-code-guide", "statusline-setup"])
def test_read_only_helpers_are_free(repo, kind):
    assert call(repo, "Agent", {"subagent_type": kind}) == 0


def test_a_read_only_name_frees_no_session(repo):
    assert call(repo, "mcp__claude-code-remote__create_session", {"subagent_type": "Explore"}) == 2


# ---------- briefs ----------

def problems(repo, base="origin/main"):
    return gates.range_problems(g(repo, "rev-list", "--reverse", f"{base}..HEAD").split(), "claude/builder-w1.5")


@pytest.mark.parametrize("brief,why", [
    (None, "has no brief"), ("# Brief\n", "has no section"),
    ("## Principles that apply\nAll of them.\n## Next\n- Principle 2: not in the section at all, so no.\n", "names no principle"),
    ("## Principles that apply\n- Principle 9: a principle nobody ever wrote down.\n", "not in"),
    ("## Principles that apply\n- Principle 2: yes\n", "in a sentence")])
def test_a_code_commit_without_principles_in_its_brief_is_refused(repo, brief, why):
    commit(repo, "W1.5: x", **{"bim__plans.py": "x = 2\n"}, **({"requirements__briefs__W1.5.md": brief} if brief else {}))
    (p,) = problems(repo)
    assert why in p and "Principle 4: <how" in p


def test_a_code_file_with_an_accent_in_its_name_is_code(repo):
    commit(repo, "W1.5: x", **{"bim__caf\u00e9.py": "x = 2\n"})          # git quotes such a name unless asked not to
    assert "has no brief" in problems(repo)[0]


def test_a_code_commit_with_principles_in_its_brief_passes(repo):
    commit(repo, "W1.5: x", **{"bim__plans.py": "x = 2\n"})
    commit(repo, "W1.5: the brief, put right later", **{"requirements__briefs__W1.5.md": GOOD})
    assert problems(repo) == []


def test_every_w_item_of_the_subject_needs_its_brief(repo):
    commit(repo, "W1.5, W1.9: x", **{"bim__plans.py": "x = 2\n", "requirements__briefs__W1.5.md": GOOD})
    assert "W1.9 has no brief" in problems(repo)[0]
    commit(repo, "W1.9: brief", **{"requirements__briefs__W1.9.md": GOOD})
    assert problems(repo) == []


def test_a_parking_lot_item_needs_a_brief_too_and_a_code_commit_an_item(repo):
    commit(repo, "P3: x", **{"bim__plans.py": "x = 2\n"})
    commit(repo, "Work plan: x", **{"bim__plans.py": "x = 3\n"})
    a, b = problems(repo)
    assert "P3 has no brief" in a and "names no item ID" in b
    assert gates.brief_problem("W1.5, P3: x", ["README.md"], "HEAD") is None


def test_docs_ledgers_reverts_and_merges_need_no_brief(repo):
    commit(repo, "W1.5: docs", **{"README.md": "x\n", "evals__scores.csv": "a\n"})
    g(repo, "checkout", "-q", "-b", "side", "origin/main")
    commit(repo, "W0.1: old item", **{"bim__plans.py": "x = 4\n"})
    g(repo, "revert", "--no-edit", "HEAD")
    commit(repo, "W0.1: old item", **{"bim__plans.py": "x = 5\n"})
    g(repo, "checkout", "-q", "claude/builder-w1.5")
    g(repo, "merge", "-q", "--no-ff", "-m", "Merge side", "side")
    assert problems(repo) == []


def test_briefs_on_main_when_the_rule_landed_are_exempt_and_later_ones_are_not(repo):
    commit(repo, "W0.1, W0.8: x", **{"bim__plans.py": "x = 2\n"})      # its briefs are on main: one alone, one shared
    assert problems(repo) == []
    g(repo, "checkout", "-q", "-b", "rule", "main")                    # the rule lands through a pull request merge
    commit(repo, "W0.3: rule", **{gates.BRIEF_RULE_LANDED.replace("/", "__"): "x\n"})
    g(repo, "checkout", "-q", "main")
    g(repo, "merge", "-q", "--no-ff", "-m", "Merge pull request #1", "rule")
    commit(repo, "W0.4: a brief after the rule", **{"requirements__briefs__W0.4.md": "# no section\n"})
    commit(repo, "W0.5: the ADR is touched again", **{gates.BRIEF_RULE_LANDED.replace("/", "__"): "y\n"})
    g(repo, "update-ref", "refs/remotes/origin/main", "main")
    assert gates.grandfathered("requirements/briefs/W0.1.md")
    assert not gates.grandfathered("requirements/briefs/W0.4.md")


def test_ci_on_main_does_not_judge_briefs_again(repo):
    c = commit(repo, "W1.5: x", **{"bim__plans.py": "x = 2\n"})
    assert gates.range_problems([c], "main") == []


def test_dropping_the_architecture_page_does_not_drop_the_rule(repo):
    (repo / ARCH).unlink()
    commit(repo, "W1.5: x", **{"bim__plans.py": "x = 2\n", "requirements__briefs__W1.5.md": GOOD})
    assert "not in" in problems(repo)[0]


def test_the_commit_msg_hook_judges_the_staged_brief(repo, tmp_path, capsys):
    msg = tmp_path / "MSG"
    msg.write_text("W1.5: x\n")
    put(repo, "bim/plans.py", "x = 2\n")
    put(repo, "requirements/briefs/W1.5.md", GOOD)
    g(repo, "add", "bim/plans.py")
    assert gates.main(["commit-msg", str(msg)]) == 1                  # the brief is not staged
    assert "W1.5 has no brief" in capsys.readouterr().err
    g(repo, "add", "-A")
    assert gates.main(["commit-msg", str(msg)]) == 0


# ---------- the one list, SessionStart, settings ----------

def test_the_real_principles_are_few_and_linked():
    body = gates.section((ROOT / ARCH).read_text(encoding="utf-8"), "Principles")
    lines = re.findall(r"(?m)^\d+\. .*$", body)
    assert 1 <= len(lines) <= 9 and [int(ln.split(".")[0]) for ln in lines] == list(range(1, len(lines) + 1))
    for ln in lines:
        links = re.findall(r"\]\(([^)#]+)(?:#([^)]+))?\)", ln)
        assert links, ln
        for page, anchor in links:
            text = (ROOT / "architecture" / page).read_text(encoding="utf-8")
            slugs = {re.sub(r"[^\w\- ]", "", h.lower()).replace(" ", "-") for h in re.findall(r"(?m)^#+ (.*)$", text)}
            assert not anchor or anchor in slugs, f"{page}#{anchor}"


def test_session_start_prints_the_principles_from_the_page(repo, capsys, monkeypatch):
    monkeypatch.setattr(gates, "install", lambda quiet=False: 0)
    assert gates.session_start(json.dumps({"session_id": "s1"})) == 0
    out = capsys.readouterr().out
    assert "The route: PDF -> draft." in out and "1. Valid. See (x)." in out and "Rules digest" in out
    put(repo, ARCH, "# Architecture\n")
    assert "Tell the manager" in gates.principles_digest()            # a missing list is said, not hidden


def test_the_real_digest_is_short_and_plain_ascii(capsys):
    text = gates.principles_digest()
    assert text.isascii() and "?" not in text and len(text) < 1800    # a cp1252 console prints it (Windows)
    assert "draft take-off" in text and "8. " in text


def test_settings_hook_workers_closed_and_reads_open():
    pre = json.loads((ROOT / ".claude" / "settings.json").read_text())["hooks"]["PreToolUse"]
    workers, reads = pre[1], pre[2]
    for t in ("Agent", "Task", "Workflow", "mcp__claude-code-remote__create_session"):
        assert re.search(workers["matcher"], t) and gates.WORKER_TOOL.fullmatch(t), t
    assert not re.search(workers["matcher"], "TaskStop") and not gates.WORKER_TOOL.fullmatch("TaskStop")
    assert workers["hooks"][0]["command"].endswith("hook || exit 2")
    assert reads["matcher"] == "Read" and reads["hooks"][0]["command"].endswith("opened || exit 0")


def test_the_brief_template_and_this_items_brief_have_the_section():
    known = gates.principle_numbers((ROOT / ARCH).read_text(encoding="utf-8"))
    briefs = ROOT / "requirements" / "briefs"
    assert gates.section((briefs / "TEMPLATE.md").read_text(encoding="utf-8"), gates.BRIEF_SECTION)
    assert gates.brief_text_problem((briefs / "W4.2.md").read_text(encoding="utf-8"), known) is None
    assert (ROOT / gates.BRIEF_RULE_LANDED).is_file()                 # the file the exemption is counted from
