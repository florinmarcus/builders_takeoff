"""Release check and workflows (W1.25; ADR 0013 section 1, ADR 0014)."""
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gates  # noqa: E402
import release  # noqa: E402
from tests.gitinit import git_init  # noqa: E402

PYPROJECT = '[project]\nname = "x"\nversion = "{v}"\n'


REPO = "o/r"


def g(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """A git repo for the versions; tags live in a fake GitHub (gh api git/matching-refs). Returns
    (tags, commit): tags is a set of version strings, commit(text) commits pyproject.toml."""
    r = tmp_path / "repo"
    git_init(r)
    g(r, "config", "user.email", "t@example.com")
    g(r, "config", "user.name", "t")
    monkeypatch.chdir(r)
    tags = set()
    calls = []

    def fake_gh(path):
        calls.append(path)
        prefix = path.rsplit("/tags/", 1)[1]
        return [{"ref": f"refs/tags/{t}"} for t in sorted("v" + v for v in tags) if t.startswith(prefix)]
    monkeypatch.setattr(release, "gh_api", fake_gh)

    def commit(text):
        (r / "pyproject.toml").write_text(text)
        g(r, "add", "-A")
        g(r, "commit", "-q", "-m", "W1.25: v")
        return g(r, "rev-parse", "HEAD")
    commit.calls = calls
    return tags, commit


def test_untagged_version_releases_even_if_unchanged(repo, capsys):
    """0.1.0 reached main before the workflow: the first push after it lands still releases it."""
    tags, commit = repo
    a = commit(PYPROJECT.format(v="0.1.0"))
    b = commit(PYPROJECT.format(v="0.1.0") + "# other change\n")
    assert release.check(a, b, REPO) == "0.1.0"
    assert commit.calls[-1] == "repos/o/r/git/matching-refs/tags/v0.1.0"
    assert release.main(["check", a, b, "--repo", REPO]) == 0
    assert capsys.readouterr().out.strip() == "0.1.0"


def test_changed_version_releases(repo):
    tags, commit = repo
    a = commit(PYPROJECT.format(v="0.1.0"))
    tags.add("0.1.0")
    b = commit(PYPROJECT.format(v="0.2.0"))
    assert release.check(a, b, REPO) == "0.2.0"


def test_prefix_tag_is_not_the_tag(repo):
    """matching-refs finds v0.1.01 for v0.1.0: only the exact ref counts."""
    tags, commit = repo
    a = commit(PYPROJECT.format(v="0.1.0"))
    tags.add("0.1.01")
    assert release.check(a, a, REPO) == "0.1.0"


def test_tagged_and_unchanged_does_nothing(repo, capsys):
    tags, commit = repo
    a = commit(PYPROJECT.format(v="0.1.0"))
    tags.add("0.1.0")
    b = commit(PYPROJECT.format(v="0.1.0") + "# later work\n")
    assert release.check(a, b, REPO) is None
    assert release.main(["check", a, b, "--repo", REPO]) == 0
    assert capsys.readouterr().out.strip() == ""


def test_existing_tag_refused_when_version_changed(repo, capsys):
    tags, commit = repo
    commit(PYPROJECT.format(v="0.2.0"))
    tags.add("0.2.0")
    c = commit(PYPROJECT.format(v="0.1.0"))
    d = commit(PYPROJECT.format(v="0.2.0"))                   # back to a released version on another commit
    with pytest.raises(release.Refuse, match="already exists"):
        release.check(c, d, REPO)
    assert release.main(["check", c, d, "--repo", REPO]) == 1
    assert "no release" in capsys.readouterr().err


@pytest.mark.parametrize("before", ["0" * 40, "abc", "", "1" * 40])
def test_missing_before_releases_untagged_refuses_tagged(repo, before):
    tags, commit = repo
    b = commit(PYPROJECT.format(v="0.2.0"))
    assert release.check(before, b, REPO) == "0.2.0"          # no tag: the version alone decides
    tags.add("0.2.0")
    with pytest.raises(release.Refuse, match="cannot be read"):
        release.check(before, b, REPO)


@pytest.mark.parametrize("text", ["not = [toml", '[project]\nname = "x"\n', PYPROJECT.format(v="1.0"),
                                  PYPROJECT.format(v="v1.0.0"), PYPROJECT.format(v="1.0.0rc1"),
                                  PYPROJECT.format(v="01.0.0")])
def test_bad_version_fails_closed(repo, text):
    tags, commit = repo
    a = commit(PYPROJECT.format(v="0.1.0"))
    b = commit(text)
    with pytest.raises(release.Refuse):
        release.check(a, b, REPO)


def test_unknown_commit_and_bad_repo_fail_closed(repo):
    tags, commit = repo
    a = commit(PYPROJECT.format(v="0.1.0"))
    with pytest.raises(release.Refuse):
        release.check(a, "1" * 40, REPO)
    with pytest.raises(release.Refuse, match="owner/name"):
        release.check(a, a, "not a repo")


@pytest.mark.parametrize("answer", [{"message": "Not Found"}, [{"no": "ref"}], "x"])
def test_odd_github_answer_fails_closed(repo, monkeypatch, answer):
    tags, commit = repo
    a = commit(PYPROJECT.format(v="0.1.0"))
    monkeypatch.setattr(release, "gh_api", lambda path: answer)
    with pytest.raises(release.Refuse, match="unexpected answer"):
        release.check(a, a, REPO)


def test_gh_api_errors_refuse(monkeypatch):
    monkeypatch.setattr(release.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 1, "", "HTTP 502"))
    with pytest.raises(release.Refuse, match="failed"):
        release.gh_api("repos/o/r/git/matching-refs/tags/v1.0.0")
    monkeypatch.setattr(release.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, "<html>", ""))
    with pytest.raises(release.Refuse, match="not JSON"):
        release.gh_api("repos/o/r/git/matching-refs/tags/v1.0.0")


def test_usage(capsys):
    assert release.main([]) == 1
    assert release.main(["check", "a", "b"]) == 1
    assert release.main(["check", "a", "b", "--remote", "origin"]) == 1


# ---------- uv (ADR 0014) ----------

def _pin():
    """The uv version pinned in pyproject.toml, after checking the uv set-up."""
    py = tomllib.loads((ROOT / "pyproject.toml").read_text())
    pin = py["tool"]["uv"]["required-version"]
    assert pin.startswith("==")
    assert "optional-dependencies" not in py["project"]          # one dependency list: the dev group
    assert any(d.startswith("pytest") for d in py["dependency-groups"]["dev"])
    assert py["project"]["dependencies"] == []                   # the core stays standard library (ADR 0006)
    assert py["project"]["name"] == "builders-takeoff-core"
    assert py["build-system"]["build-backend"] == "setuptools.build_meta"
    assert (ROOT / "uv.lock").is_file()
    assert (ROOT / ".python-version").read_text().strip() == "3.12"
    return pin[2:]


def test_uv_pinned_and_locked():
    assert _pin()


def _wf(name):
    yaml = pytest.importorskip("yaml")
    return yaml.safe_load((ROOT / ".github" / "workflows" / name).read_text())


def _uv_version(steps):
    return [st["with"]["version"] for st in steps if st.get("uses", "").startswith("astral-sh/setup-uv@")]


def test_ci_uses_pinned_uv():
    pin = _pin()
    steps = _wf("ci.yml")["jobs"]["test"]["steps"]
    runs = [st.get("run", "") for st in steps]
    assert _uv_version(steps) == [pin]
    assert "uv lock --check" in runs and "uv run --locked pytest -q" in runs
    assert any("uv run --locked python tools/gates.py ci" in r for r in runs)
    assert not any("pip install" in r for r in runs)


def test_release_workflow():
    """Two jobs: no write token near third-party build code (principal engineer, W1.25)."""
    pin = _pin()
    wf = _wf("release.yml")
    assert wf.get("on", wf.get(True)) == {"push": {"branches": ["main"]}}
    assert wf["permissions"] == {"contents": "read"}
    build, rel = wf["jobs"]["build"], wf["jobs"]["release"]
    assert build["if"] == "github.ref == 'refs/heads/main'" and build["permissions"] == {"contents": "read"}
    steps = build["steps"]
    assert steps[0]["with"]["persist-credentials"] is False
    assert _uv_version(steps) == [pin]
    check, make, keep = steps[2], steps[3], steps[4]
    assert 'tools/release.py check "$BEFORE" "$AFTER" --repo "$GITHUB_REPOSITORY"' in check["run"]
    assert check["env"]["GH_TOKEN"] == "${{ github.token }}" and "set -euo pipefail" in check["run"]
    tokened = [st.get("name") for st in steps if "GH_TOKEN" in (st.get("env") or {})]
    assert tokened == [check["name"]]                                  # only the tag lookup sees a token
    assert "uv build --wheel" in make["run"] and '[ "$n" != 1 ]' in make["run"] and "set -euo pipefail" in make["run"]
    assert "dist/builders_takeoff_core-${VERSION}-py3-none-any.whl" in make["run"]
    assert keep["uses"].startswith("actions/upload-artifact@") and keep["with"]["if-no-files-found"] == "error"
    for st in (make, keep):
        assert st["if"] == "steps.check.outputs.version != ''"
    assert rel["needs"] == "build" and rel["if"] == "needs.build.outputs.version != ''"
    assert rel["permissions"] == {"contents": "write"}
    uses = [st.get("uses", "") for st in rel["steps"]]
    assert not any(u.startswith(("actions/checkout", "astral-sh/setup-uv")) for u in uses)
    assert any(u.startswith("actions/download-artifact@") for u in uses)
    run = rel["steps"][-1]["run"]
    assert "uv " not in run and "set -euo pipefail" in run
    assert 'gh release create "v${VERSION}" "dist/builders_takeoff_core-${VERSION}-py3-none-any.whl"' in run
    assert '--target "$GITHUB_SHA"' in run and '--repo "$GITHUB_REPOSITORY"' in run


def test_build_backend_pinned_exactly():
    py = tomllib.loads((ROOT / "pyproject.toml").read_text())
    reqs = py["build-system"]["requires"]
    assert len(reqs) == 1 and re.fullmatch(r"setuptools==\d+\.\d+\.\d+", reqs[0])


def test_push_gate_runs_tests_with_uv(monkeypatch, tmp_path):
    seen = {}

    def fake_run(cmd, cwd, timeout):
        seen["cmd"] = cmd
        return subprocess.CompletedProcess(cmd, 0, "1 passed", "")
    monkeypatch.setattr(gates.shutil, "which", lambda name: "/usr/bin/uv")
    monkeypatch.setattr(gates, "run_bounded", fake_run)
    assert gates.run_pytest(tmp_path, 10) is None
    assert seen["cmd"][:3] == ["uv", "run", "--locked"] and "pytest" in seen["cmd"]
    c = " ".join(gates.PYTEST_CMD)
    assert " -x" in c and " -n auto" in c       # stop at the first failure; parallel, or the gate runs out of time (P117)
    monkeypatch.setattr(gates.shutil, "which", lambda name: None)
    assert "uv is not installed" in gates.run_pytest(tmp_path, 10)
