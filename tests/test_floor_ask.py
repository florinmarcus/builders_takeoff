"""W1.482: one place asks the AI, `bim/reader/floor/`, and no old copy of it is left in proto/ (design: architecture/design/model-calls.md)."""
import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FLOOR = ROOT / "bim" / "reader" / "floor"
MOVED = {"once", "said", "one_object", "wrong", "lacks", "ask", "_tried", "displayed", "text_lines", "page_texts", "around", "tiles"}


def functions(path):
    return [n for n in ast.walk(ast.parse(path.read_text())) if isinstance(n, ast.FunctionDef)]


def test_what_was_moved_stands_once_and_is_short():
    here = {n.name: n.end_lineno - n.lineno + 1 for p in FLOOR.glob("*.py") for n in functions(p)}
    assert MOVED <= set(here) and max(here.values()) <= 60
    old = [f"{p.relative_to(ROOT)}: {n.name}" for of in ("w1228", "w1232", "w1268", "w1332") for p in (ROOT / "proto" / of).glob("*.py") for n in ast.parse(p.read_text()).body if getattr(n, "name", None) in MOVED - {"said"}]          # sheet.py has another one of that name
    assert old == []
    assert not (ROOT / "proto" / "w1232" / "prompts").exists()


def test_every_prompt_a_step_names_is_there():
    named = {x for p in (ROOT / "proto" / "w1232").glob("*.py") for x in re.findall(r'PROMPTS / "([\w.]+\.md)"', p.read_text())}
    assert len(named) >= 7 and all((FLOOR / "prompts" / x).is_file() for x in named)
