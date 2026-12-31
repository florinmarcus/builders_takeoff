"""uv packaging and the CI workflow (W1.25; ADR 0014). The release of the old take-off core is gone (ADR 0095)."""
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gates  # noqa: E402


def _pin():
    """The uv version pinned in pyproject.toml, after checking the uv set-up."""
    py = tomllib.loads((ROOT / "pyproject.toml").read_text())
    pin = py["tool"]["uv"]["required-version"]
    assert pin.startswith("==")
    assert "optional-dependencies" not in py["project"]          # one dependency list: the dev group
    assert any(d.startswith("pytest") for d in py["dependency-groups"]["dev"])
    assert py["project"]["dependencies"] == []                   # the core stays standard library (ADR 0006)
    assert py["project"]["name"] == "builders-takeoff"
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
    jobs = _wf("ci.yml")["jobs"]
    halves, test = jobs["tests"], jobs["test"]
    assert halves["strategy"]["matrix"]["half"] == [1, 2]
    assert test["needs"] == "tests" and "if" not in test                # a red half: `test` is skipped, and the merge gate wants it green
    steps = test["steps"]
    tested = [st.get("run", "") for st in halves["steps"]]
    assert "uv run --locked --group bim pytest -q -n auto --no-missing-tools --half ${{ matrix.half }}" in tested
    assert _uv_version(halves["steps"]) == [pin] and "uv lock --check" in tested
    runs = [st.get("run", "") for st in steps]
    assert _uv_version(steps) == [pin]
    assert "uv lock --check" in runs
    assert any("uv run --locked python tools/gates.py ci" in r for r in runs)
    assert not any("pip install" in r for r in runs + tested)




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
    assert "--group" not in c and " -rsfE" in c  # the tools are CI's: a push does not wait for them, and says what it left out (W1.473)
    assert " -x" in c and " -n auto" in c       # stop at the first failure; parallel, or the gate runs out of time (P117)
    monkeypatch.setattr(gates.shutil, "which", lambda name: None)
    assert "uv is not installed" in gates.run_pytest(tmp_path, 10)


def test_the_push_gate_says_how_many_tests_it_left_out_for_a_missing_tool(monkeypatch, tmp_path, capsys):
    out = ("SKIPPED [122] tests/test_a.py:58: could not import 'pymupdf': No module named 'pymupdf'\n"
           "SKIPPED [1] tests/test_b.py:9: missing tool: node\nSKIPPED [4] tests/test_c.py:1: Windows only\n9 passed, 127 skipped")
    logged = []
    monkeypatch.setattr(gates, "_log", logged.append)
    monkeypatch.setattr(gates.shutil, "which", lambda name: "/usr/bin/uv")
    monkeypatch.setattr(gates, "run_bounded", lambda cmd, cwd, timeout: subprocess.CompletedProcess(cmd, 0, out, ""))
    assert gates.run_pytest(tmp_path, 10) is None
    err = capsys.readouterr().err
    assert "left out 123 tests" in err and err.count("\n") == 1 and "GitHub" in err and len(logged) == 1
    monkeypatch.setattr(gates, "run_bounded", lambda cmd, cwd, timeout: subprocess.CompletedProcess(cmd, 0, "9 passed", ""))
    assert gates.run_pytest(tmp_path, 10) is None and capsys.readouterr().err == ""


def test_every_gate_suite_test_file_is_in_the_push_gates_list():
    """W4.3b: a push that changes only a marked file must run it. This test is not marked, so every push runs it."""
    marked = [p.relative_to(ROOT).as_posix() for p in sorted((ROOT / "tests").rglob("*.py"))
              if re.search(r"\bmark\.gate_suite\b", p.read_text(encoding="utf-8"))]
    assert "tests/test_gates.py" in marked                             # the search still finds the marker
    assert [p for p in marked if not gates.touches_gate([p])] == []
