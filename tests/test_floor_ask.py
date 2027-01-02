"""W1.482: one place asks the AI, `bim/reader/floor/`, and no old copy of it is left in proto/ (design: architecture/design/model-calls.md)."""
import ast
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FLOOR = ROOT / "bim" / "reader" / "floor"
MOVED = {"once", "said", "one_object", "wrong", "lacks", "ask", "_tried", "displayed", "text_lines", "page_texts", "around", "tiles",
         "units", "kept", "heights", "fitted", "stem", "rough", "traced", "at_faces", "square_cut", "boxed", "gaps_of", "ends_of", "word_at"}


def functions(path):
    return [n for n in ast.walk(ast.parse(path.read_text())) if isinstance(n, ast.FunctionDef)]


def test_what_was_moved_stands_once_and_is_short():
    here = {n.name: n.end_lineno - n.lineno + 1 for p in FLOOR.glob("*.py") for n in functions(p)}
    assert MOVED <= set(here) and max(here.values()) <= 60
    old = [f"{p.relative_to(ROOT)}: {n.name}" for of in ("w1228", "w1232", "w1268", "w1332") for p in (ROOT / "proto" / of).glob("*.py") for n in ast.parse(p.read_text()).body if getattr(n, "name", None) in MOVED - {"said"}]          # sheet.py has another one of that name
    assert old == []
    assert not (ROOT / "proto" / "w1232" / "prompts").exists() and not (ROOT / "proto" / "w1232" / "find.py").exists()


def test_the_product_takes_nothing_from_the_prototype():
    assert [p.name for p in (ROOT / "bim").rglob("*.py") if re.search(r"^\s*(?:from|import) proto\b", p.read_text(encoding="utf-8"), re.MULTILINE)] == []


def test_every_prompt_a_step_names_is_there():
    named = {x for of in (ROOT / "proto" / "w1232", FLOOR) for p in of.glob("*.py") for x in re.findall(r'PROMPTS / "([\w.]+\.md)"', p.read_text())}
    assert len(named) >= 7 and all((FLOOR / "prompts" / x).is_file() for x in named)


def test_the_call_leaves_no_record_on_the_machine_and_the_prompt_is_its_last_word(tmp_path, monkeypatch):
    """Without the flag `claude -p` keeps all it read under ~/.claude/projects/."""
    from ai import slots
    from bim.reader.floor import ask
    seen = []
    monkeypatch.setattr(slots.subprocess, "run", lambda cmd, **_: seen.append(cmd) or subprocess.CompletedProcess(cmd, 0, '{"result": "{}", "modelUsage": {"a version": {}}}', ""))
    assert ask.once(tmp_path, "the prompt", "a version", "said") == {}
    of_program, cmd = seen
    assert of_program == ["claude", "--version"]
    assert cmd[:2] == ["claude", "-p"] and "--no-session-persistence" in cmd and cmd[-1] == "the prompt" and cmd[cmd.index("--model") + 1] == "a version"
