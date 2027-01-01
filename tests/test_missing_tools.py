"""A test left out for a missing tool fails where the run says `--no-missing-tools`, and skips elsewhere (W1.473)."""
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent
CASES = {
    "a whole file": "import pytest\npytest.importorskip('no_such_tool')\ndef test_a(): pass\n",
    "one test": "import pytest\ndef test_a(): pytest.importorskip('no_such_tool')\n",
    "a fixture": "import pytest\n@pytest.fixture\ndef f(): pytest.importorskip('no_such_tool')\ndef test_a(f): pass\n",
    "a program": "import pytest\ndef test_a(): pytest.skip('missing tool: node')\n",
}


def ran(folder: Path, text: str, *options: str) -> subprocess.CompletedProcess:
    shutil.copy(TESTS / "conftest.py", folder)
    (folder / "test_x.py").write_text(text)
    return subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *options], cwd=folder,
                          capture_output=True, text=True, timeout=180, check=False)


@pytest.mark.parametrize("workers", [[], ["-n", "1"]], ids=["one process", "workers"])
@pytest.mark.parametrize("case", CASES)
def test_left_out_for_a_missing_tool_fails_with_the_option(tmp_path, case, workers):
    r = ran(tmp_path, CASES[case], "--no-missing-tools", *workers)
    assert r.returncode in (1, 2), r.stdout
    assert re.search("no_such_tool|node", r.stdout)


@pytest.mark.parametrize("case", CASES)
def test_without_the_option_it_still_skips(tmp_path, case):
    r = ran(tmp_path, CASES[case])
    assert r.returncode in (0, 5) and "1 skipped" in r.stdout, r.stdout


def test_a_skip_for_another_reason_stays_a_skip(tmp_path):
    r = ran(tmp_path, "import pytest\n@pytest.mark.skipif(True, reason='Windows only')\ndef test_a(): pass\n", "--no-missing-tools")
    assert r.returncode == 0 and "1 skipped" in r.stdout, r.stdout


def test_no_test_skips_for_a_program_in_words_the_option_does_not_know():
    """A test that looks for a program with shutil.which and skips must say `missing tool: `."""
    bad = [f"{p.name}: {m[0]}" for p in sorted(TESTS.glob("test_*.py"))
           for m in re.finditer(r"shutil\.which\([^)]*\)[^\n]*\n\s*pytest\.skip\(f?\"(?!missing tool: )[^\"]*", p.read_text(encoding="utf-8"))]
    assert bad == []


def test_the_two_halves_hold_every_test_once(tmp_path):
    text = "import pytest\n@pytest.mark.parametrize('n', range(40))\ndef test_a(n): pass\n"

    def names(*options):
        return [l for l in ran(tmp_path, text, "--collect-only", *options).stdout.splitlines() if "::" in l]
    one, two = names("--half", "1"), names("--half", "2")
    assert one and two and sorted(one + two) == sorted(names()) and len(names()) == 40
