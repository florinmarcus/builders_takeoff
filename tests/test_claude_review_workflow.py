"""W1.13, ADR 0010: the pull-request review workflow runs our reviewer, pinned, read-only, failing closed."""
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml  # dev dependency (pyproject.toml): a missing package fails the run, never skips it

ROOT = Path(__file__).resolve().parents[1]
WF = ROOT / ".github" / "workflows" / "claude-review.yml"
sys.path.insert(0, str(ROOT / "tools"))
import review  # noqa: E402


@pytest.fixture
def wf():
    return yaml.safe_load(WF.read_text())


def steps(wf):
    return wf["jobs"]["review"]["steps"]


def by_name(wf, word):
    return next(s for s in steps(wf) if word in s.get("name", ""))


def test_runs_on_pull_requests_into_main_only(wf):
    on = wf[True] if True in wf else wf["on"]                         # yaml reads a bare `on:` as True
    assert list(on) == ["pull_request"] and on["pull_request"]["branches"] == ["main"]


def test_permissions_are_the_two_adr_0010_names(wf):
    assert wf["permissions"] == {"contents": "read", "pull-requests": "write"}
    assert "permissions" not in wf["jobs"]["review"]


def test_cli_pinned_to_an_exact_version(wf):
    assert re.fullmatch(r"\d+\.\d+\.\d+", wf["env"]["CLAUDE_CODE_VERSION"])
    run = by_name(wf, "Claude Code CLI")["run"]
    assert '@anthropic-ai/claude-code@${CLAUDE_CODE_VERSION}' in run


def checkout(wf, path):
    return next(s for s in steps(wf) if s.get("uses", "").startswith("actions/checkout@") and
                s["with"]["path"] == path)


def test_review_step_runs_mains_reviewer_on_the_pr_head(wf):
    """Trusted code on untrusted data: the step with the secret runs review.py from the base checkout only."""
    st = by_name(wf, "review (")
    run = " ".join(st["run"].split())
    assert run.startswith('python trusted/tools/review.py --ci --repo pr --base "$BASE_SHA" --branch "$HEAD_REF"')
    assert "pr/" not in run and "cd pr" not in run and "working-directory" not in st
    assert st["env"]["CLAUDE_CODE_OAUTH_TOKEN"] == "${{ secrets.CLAUDE_CODE_OAUTH_TOKEN }}"
    assert st["env"]["BASE_SHA"] == "${{ github.event.pull_request.base.sha }}"
    assert "${{" not in st["run"]                                    # PR fields go in by env, never inline
    assert "continue-on-error" not in st                             # fail closed: its exit fails the job


def test_two_checkouts_base_trusted_head_data(wf):
    t, h = checkout(wf, "trusted"), checkout(wf, "pr")
    assert t["with"]["ref"] == "${{ github.event.pull_request.base.sha }}"
    assert h["with"]["ref"] == "${{ github.event.pull_request.head.sha }}" and h["with"]["fetch-depth"] == 0
    assert t["with"]["persist-credentials"] is False and h["with"]["persist-credentials"] is False
    names = [s.get("name", "") for s in steps(wf)]
    assert names.index(t["name"]) < names.index("install from main's pyproject")
    assert by_name(wf, "main's pyproject")["run"] == "pip install ./trusted"


def test_nothing_from_the_pr_head_is_run(wf):
    for st in steps(wf):
        run = st.get("run", "")
        assert not re.search(r"(^|[\s/])pr/[\w./-]+\.(py|sh)\b|pip install[^\n]*\bpr\b|cd pr\b", run), st.get("name")
        assert st.get("working-directory") is None


def test_bootstrap_fails_closed_when_main_has_no_reviewer(wf, tmp_path):
    st = by_name(wf, "bootstrap")
    assert "trusted/tools/review.py" in st["run"] and "exit 1" in st["run"]
    names = [s.get("name", "") for s in steps(wf)]
    assert names.index(st["name"]) < names.index(by_name(wf, "review (")["name"])
    (tmp_path / "trusted").mkdir()                                  # run it: main without the reviewer
    # the bash on PATH (a bare "bash" on Windows is System32's WSL launcher) and paths as bash writes them (P117)
    r = subprocess.run([shutil.which("bash") or "bash", "-c", st["run"]], cwd=tmp_path, capture_output=True,
                       text=True, env={"RUNNER_TEMP": tmp_path.as_posix(),
                                       "GITHUB_STEP_SUMMARY": (tmp_path / "s.md").as_posix(), "PATH": "/usr/bin:/bin"})
    assert r.returncode == 1
    text = (tmp_path / "comment.md").read_text()
    assert text.startswith(review.CI_MARK)
    assert "reviewer not on main yet: first merge is Florin's manual review" in text + r.stdout


def test_ci_mode_isolates_the_cli_from_the_pr_checkout(tmp_path, monkeypatch):
    """--ci passes isolated=True, so the PR's project settings and MCP servers are not loaded."""
    seen = []
    monkeypatch.setattr(review, "run", lambda *a, **k: seen.append(k) or {"verdict": "ship", "findings": []})
    review.main(["--repo", str(ROOT), "--ci", "--base", "HEAD", "--summary", str(tmp_path / "s")])
    review.main(["--repo", str(ROOT), "--base", "HEAD", "--no-save"])
    assert seen[0]["isolated"] is True and seen[1].get("isolated", False) is False


def test_isolated_call_line(monkeypatch, tmp_path):
    calls = []

    def fake(cmd, **kw):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, stdout="{}", stderr="")
    monkeypatch.setattr(review.shutil, "which", lambda _: "/bin/claude")
    monkeypatch.setattr(review.subprocess, "run", fake)
    for iso in (True, False):
        review.call_claude(model="haiku", system="s", prompt="p", budget=0.1, timeout=5, cwd=tmp_path, isolated=iso)
    assert "--strict-mcp-config" in calls[0] and calls[0][calls[0].index("--setting-sources") + 1] == "user"
    assert "--setting-sources" not in calls[1] and calls[0][-1] == calls[1][-1] == "p"


def test_comment_posted_even_when_the_review_fails(wf):
    st = by_name(wf, "PR comment")
    assert st["if"].replace(" ", "") == "${{always()}}"
    assert review.CI_MARK in st["run"] and "comment.md" in st["run"]
    assert "${{" not in st["run"]


def test_no_secret_reaches_any_other_step(wf):
    for st in steps(wf):
        if "review (" not in st.get("name", ""):
            assert "secrets." not in str(st)


def test_review_cli_shape_matches_the_workflow(tmp_path):
    """The flags the workflow passes are the ones review.py takes (dry run of the argument parser)."""
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "review.py"), "--help"], capture_output=True, text=True)
    for flag in ("--ci", "--base", "--branch", "--comment"):
        assert flag in r.stdout


def test_ci_runs_a_pinned_actionlint():
    ci = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text())
    uses = [s.get("uses", "") for s in ci["jobs"]["actionlint"]["steps"]]
    assert any(re.fullmatch(r"docker://rhysd/actionlint:\d+\.\d+\.\d+", u) for u in uses)
