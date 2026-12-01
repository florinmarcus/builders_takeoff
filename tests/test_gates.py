import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import gates  # noqa: E402


def test_message_ids():
    for ok in ["W1.2: add skill", "P3: fix", "W1.2, P4: both", "W1.6b: part", "Merge branch x", "Work plan: add W2"]:
        assert gates.message_ok(ok) is None, ok
    for bad in ["add skill", "w1.2: lower", "W1: no item", ""]:
        assert gates.message_ok(bad), bad


def test_files():
    assert gates.file_problem("drawings/plan.pdf")
    assert gates.file_problem("x/House.DWG")
    assert gates.file_problem("samples/notes.md")
    assert gates.file_problem("context/scan.png")
    assert gates.file_problem("takeoff.xlsx")
    assert gates.file_problem("architecture/img/arch.png") is None
    assert gates.file_problem("plugin/icon.png") is None
    assert gates.file_problem("README.md") is None


def test_secrets():
    key = "AKIA" + "ABCDEFGHIJKLMNOP"
    assert gates.secret_problem("a.py", f"k = '{key}'")
    assert gates.secret_problem("a.py", "password = " + "'hunter2hunter2'")
    assert gates.secret_problem("a.py", "password = os.environ['X']") is None


def test_commit_message_parsing():
    assert gates.commit_message_from('git commit -m "W1.1: x"') == "W1.1: x"
    assert gates.commit_message_from("git commit --message='P2: y'") == "P2: y"
    assert gates.commit_message_from("git commit -F msg.txt") is None


def test_hook_ignores_other_commands(capsys):
    assert gates.hook(json.dumps({"tool_input": {"command": "ls -la"}})) == 0
    assert gates.hook("not json") == 0


def test_hook_blocks_bad_message(monkeypatch):
    monkeypatch.setattr(gates, "files_check", lambda staged_only: [])
    assert gates.hook(json.dumps({"tool_input": {"command": 'git commit -m "no id"'}})) == 2
    assert gates.hook(json.dumps({"tool_input": {"command": 'git add -A && git commit -m "W1.1: ok"'}})) == 0


def test_push_runs_tests(monkeypatch):
    monkeypatch.setattr(gates, "run_tests", lambda: "pytest failed")
    assert gates.hook(json.dumps({"tool_input": {"command": "git push -u origin b"}})) == 2
    monkeypatch.setattr(gates, "run_tests", lambda: None)
    assert gates.hook(json.dumps({"tool_input": {"command": "git push"}})) == 0
