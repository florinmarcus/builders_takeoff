"""W1.13, ADR 0010: the pull-request review workflow runs our reviewer, pinned, read-only, failing closed."""
import re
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
    run = by_name(wf, "install")["run"]
    assert '@anthropic-ai/claude-code@${CLAUDE_CODE_VERSION}' in run


def test_review_step_runs_our_reviewer_with_the_secret(wf):
    st = by_name(wf, "review (")
    assert st["run"].startswith("python tools/review.py --ci --base \"$BASE_SHA\" --branch \"$HEAD_REF\"")
    assert st["env"]["CLAUDE_CODE_OAUTH_TOKEN"] == "${{ secrets.CLAUDE_CODE_OAUTH_TOKEN }}"
    assert st["env"]["BASE_SHA"] == "${{ github.event.pull_request.base.sha }}"
    assert "${{" not in st["run"]                                    # PR fields go in by env, never inline
    assert "continue-on-error" not in st                             # fail closed: its exit fails the job


def test_checkout_is_the_pr_head_without_a_stored_token(wf):
    co = steps(wf)[0]
    assert co["uses"].startswith("actions/checkout@")
    assert co["with"]["ref"] == "${{ github.event.pull_request.head.sha }}" and co["with"]["fetch-depth"] == 0
    assert co["with"]["persist-credentials"] is False


def test_comment_posted_even_when_the_review_fails(wf):
    st = by_name(wf, "PR comment")
    assert "always()" in st["if"]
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
