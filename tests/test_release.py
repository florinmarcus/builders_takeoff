"""Release check and workflows (W1.25; ADR 0013 section 1, ADR 0014)."""
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gates  # noqa: E402
import release  # noqa: E402

PYPROJECT = '[project]\nname = "x"\nversion = "{v}"\n'


def g(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """A clone with a bare origin; returns (repo, commit) where commit(text) commits pyproject.toml."""
    origin, r = tmp_path / "origin.git", tmp_path / "repo"
    g(tmp_path, "init", "-q", "--bare", str(origin))
    g(tmp_path, "init", "-q", "-b", "main", str(r))
    g(r, "config", "user.email", "t@example.com")
    g(r, "config", "user.name", "t")
    g(r, "remote", "add", "origin", str(origin))
    monkeypatch.chdir(r)

    def commit(text):
        (r / "pyproject.toml").write_text(text)
        g(r, "add", "-A")
        g(r, "commit", "-q", "-m", "W1.25: v")
        return g(r, "rev-parse", "HEAD")
    return r, commit


def tag(r, version):
    g(r, "tag", f"v{version}")
    g(r, "push", "-q", "origin", f"v{version}")


def test_untagged_version_releases_even_if_unchanged(repo, capsys):
    """0.1.0 reached main before the workflow: the first push after it lands still releases it."""
    r, commit = repo
    a = commit(PYPROJECT.format(v="0.1.0"))
    b = commit(PYPROJECT.format(v="0.1.0") + "# other change\n")
    assert release.check(a, b) == "0.1.0"
    assert release.main(["check", a, b]) == 0
    assert capsys.readouterr().out.strip() == "0.1.0"


def test_changed_version_releases(repo):
    r, commit = repo
    a = commit(PYPROJECT.format(v="0.1.0"))
    tag(r, "0.1.0")
    b = commit(PYPROJECT.format(v="0.2.0"))
    assert release.check(a, b) == "0.2.0"


def test_tagged_and_unchanged_does_nothing(repo, capsys):
    r, commit = repo
    a = commit(PYPROJECT.format(v="0.1.0"))
    tag(r, "0.1.0")
    b = commit(PYPROJECT.format(v="0.1.0") + "# later work\n")
    assert release.check(a, b) is None
    assert release.main(["check", a, b]) == 0
    assert capsys.readouterr().out.strip() == ""


def test_existing_tag_refused_when_version_changed(repo, capsys):
    r, commit = repo
    commit(PYPROJECT.format(v="0.1.0"))
    commit(PYPROJECT.format(v="0.2.0"))
    tag(r, "0.2.0")
    c = commit(PYPROJECT.format(v="0.1.0"))
    d = commit(PYPROJECT.format(v="0.2.0"))                   # back to a released version on another commit
    with pytest.raises(release.Refuse, match="already exists"):
        release.check(c, d)
    assert release.main(["check", c, d]) == 1
    assert "no release" in capsys.readouterr().err


@pytest.mark.parametrize("before", ["0" * 40, "abc", "", "1" * 40])
def test_missing_before_releases_untagged_refuses_tagged(repo, before):
    r, commit = repo
    b = commit(PYPROJECT.format(v="0.2.0"))
    assert release.check(before, b) == "0.2.0"               # no tag: the version alone decides
    tag(r, "0.2.0")
    with pytest.raises(release.Refuse, match="cannot be read"):
        release.check(before, b)


@pytest.mark.parametrize("text", ["not = [toml", '[project]\nname = "x"\n', PYPROJECT.format(v="1.0"),
                                  PYPROJECT.format(v="v1.0.0"), PYPROJECT.format(v="1.0.0rc1"),
                                  PYPROJECT.format(v="01.0.0")])
def test_bad_version_fails_closed(repo, text):
    r, commit = repo
    a = commit(PYPROJECT.format(v="0.1.0"))
    b = commit(text)
    with pytest.raises(release.Refuse):
        release.check(a, b)


def test_unknown_commit_and_remote_fail_closed(repo):
    r, commit = repo
    a = commit(PYPROJECT.format(v="0.1.0"))
    b = commit(PYPROJECT.format(v="0.2.0"))
    with pytest.raises(release.Refuse):
        release.check(a, "1" * 40)
    with pytest.raises(release.Refuse):
        release.check(a, b, remote="no-such-remote")


def test_usage(capsys):
    assert release.main([]) == 1
    assert release.main(["check", "a"]) == 1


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
    pin = _pin()
    wf = _wf("release.yml")
    assert wf.get("on", wf.get(True)) == {"push": {"branches": ["main"]}}
    assert wf["permissions"] == {"contents": "read"}
    job = wf["jobs"]["release"]
    assert job["if"] == "github.ref == 'refs/heads/main'" and job["permissions"] == {"contents": "write"}
    steps = job["steps"]
    assert _uv_version(steps) == [pin]
    check, build, rel = steps[2], steps[3], steps[4]
    assert 'tools/release.py check "$BEFORE" "$AFTER"' in check["run"] and "set -euo pipefail" in check["run"]
    assert check["env"] == {"BEFORE": "${{ github.event.before }}", "AFTER": "${{ github.sha }}"}
    for st in (build, rel):
        assert st["if"] == "steps.check.outputs.version != ''" and "set -euo pipefail" in st["run"]
    assert "uv build --wheel" in build["run"] and '[ "$n" = 1 ]' in build["run"]
    assert "dist/builders_takeoff_core-${VERSION}-py3-none-any.whl" in build["run"]
    assert "dist/builders_takeoff_core-${VERSION}-py3-none-any.whl" in rel["run"]
    assert 'gh release create "v${VERSION}"' in rel["run"] and '--target "$GITHUB_SHA"' in rel["run"]


def test_push_gate_runs_tests_with_uv(monkeypatch, tmp_path):
    seen = {}

    def fake_run(cmd, **kw):
        seen["cmd"] = cmd
        return subprocess.CompletedProcess(cmd, 0, "1 passed", "")
    monkeypatch.setattr(gates.shutil, "which", lambda name: "/usr/bin/uv")
    monkeypatch.setattr(gates.subprocess, "run", fake_run)
    assert gates.run_pytest(tmp_path, 10) is None
    assert seen["cmd"][:3] == ["uv", "run", "--locked"] and "pytest" in seen["cmd"]
    monkeypatch.setattr(gates.shutil, "which", lambda name: None)
    assert "uv is not installed" in gates.run_pytest(tmp_path, 10)
