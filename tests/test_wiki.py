"""The job that carries a ticket's text to the wiki (W1.594), run as it stands in the workflow, with a made-up GitHub."""
import json
import os
import subprocess
from pathlib import Path

import pytest
import yaml

FLOW = Path(__file__).resolve().parents[1] / ".github/workflows/wiki.yml"
JOB = yaml.safe_load(FLOW.read_text())["jobs"]["page"]


def git(*words, cwd):
    return subprocess.run(["git", *words], cwd=cwd, check=True, capture_output=True, text=True).stdout


@pytest.fixture
def run(tmp_path):
    """A wiki with one page, and a `gh` that answers with the ticket. Gives a call: title, body -> the finished job."""
    seed, far, work, tools = (tmp_path / n for n in ("seed", "far.git", "work", "tools"))
    for d in (seed, work, tools):
        d.mkdir()
    git("init", "-q", "-b", "master", cwd=seed)
    (seed / "Home.md").write_text("home\n")
    git("add", "-A", cwd=seed)
    git("-c", "user.name=a", "-c", "user.email=a@example.com", "commit", "-qm", "first", cwd=seed)
    git("clone", "-q", "--bare", str(seed), str(far), cwd=tmp_path)
    (tools / "gh").write_text(f"#!/bin/sh\ncat '{tmp_path}/ticket.json'\n")
    (tools / "gh").chmod(0o755)

    def call(title, body):
        (tmp_path / "ticket.json").write_text(json.dumps({"title": title, "body": body}))
        here = work / str(len(list(work.iterdir())))
        here.mkdir()
        env = {**os.environ, "PATH": f"{tools}:{os.environ['PATH']}", "GH_TOKEN": "none", "NUMBER": "7",
               "GITHUB_REPOSITORY": "o/r", "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": f"url.{far}.insteadOf",
               "GIT_CONFIG_VALUE_0": "https://x-access-token:none@github.com/o/r.wiki.git"}
        return subprocess.run(["bash", "-c", JOB["steps"][0]["run"]], cwd=here, env=env, capture_output=True, text=True)
    call.far = far
    call.pages = lambda: git("ls-tree", "--name-only", "HEAD", cwd=far).split()
    call.read = lambda page: git("show", f"HEAD:{page}", cwd=far)
    call.count = lambda: int(git("rev-list", "--count", "HEAD", cwd=far))
    return call


def test_the_page_is_the_tickets_text_and_the_other_pages_stay(run):
    text = "# Us\n$(touch hacked) `id` \"x\"\n| a | b |"
    assert run("Wiki: Us vs competitor", text).returncode == 0
    assert run.pages() == ["Home.md", "Us-vs-competitor.md"] and run.read("Us-vs-competitor.md") == text + "\n"


def test_the_same_text_again_writes_nothing(run):
    run("Wiki: A page", "one")
    assert "as it was" in run("Wiki: A page", "one").stdout and run.count() == 2
    run("Wiki: A page", "two")
    assert run.read("A-page.md") == "two\n" and run.count() == 3


@pytest.mark.parametrize("title", ["A page", "Wiki: ../x", "Wiki: _Sidebar", "Wiki: a/b", "Wiki: a;b", "Wiki: a\nb"])
def test_another_title_writes_nothing(run, title):
    assert run(title, "text").returncode == 1 and run.count() == 1


def test_a_page_that_goes_in_at_the_same_moment_is_kept(run, tmp_path):
    other = tmp_path / "other"
    git("clone", "-q", str(run.far), str(other), cwd=tmp_path)
    (other / "Other.md").write_text("other\n")
    git("add", "-A", cwd=other)
    git("-c", "user.name=b", "-c", "user.email=b@example.com", "commit", "-qm", "other", cwd=other)
    sha = git("rev-parse", "HEAD", cwd=other).strip()
    git("push", "-q", "origin", "HEAD:refs/heads/aside", cwd=other)
    hook = run.far / "hooks/update"           # the first push finds the other page already in, and is refused
    hook.write_text(f"#!/bin/sh\nrm -f hooks/update\ngit update-ref refs/heads/master {sha}\nexit 1\n")
    hook.chmod(0o755)
    done = run("Wiki: A page", "one")
    assert done.returncode == 0, done.stderr
    assert run.pages() == ["A-page.md", "Home.md", "Other.md"]


def test_a_run_waits_only_for_its_own_ticket():
    flow = yaml.safe_load(FLOW.read_text())
    assert "concurrency" not in flow                       # or any label on any ticket would push a waiting page out
    assert JOB["concurrency"] == {"group": "wiki-${{ github.event.issue.number }}", "cancel-in-progress": False}


def test_only_the_owners_ticket_with_the_label_and_no_text_of_it_in_the_script():
    assert all(w in JOB["if"] for w in ("'wiki'", "author_association == 'OWNER'", "github.actor == github.repository_owner"))
    assert "${{" not in JOB["steps"][0]["run"] and len(JOB["steps"]) == 1
    assert yaml.safe_load(FLOW.read_text())["permissions"] == {"contents": "write", "issues": "read"}
