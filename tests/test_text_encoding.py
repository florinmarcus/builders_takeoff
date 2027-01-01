"""W1.487: every text file the product reads or writes names its encoding. With none, Windows takes its own: the pound sign of the words file is then
misread, and a page that prints a price is not left out, with nothing said (design: architecture/design/code-guidelines.md, "Text files")."""
import ast
import runpy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ON_THE_ROUTE = ("bim", "proto/w1232", "proto/w1272", "proto/w1451")          # what the single run starts
NO_TEXT = {"pymupdf", "ifcopenshell", "zipfile", "FloorBuild"}                             # their open() is no text file's


def without(source: str) -> list[int]:
    """The lines that read or write text and name no encoding."""
    out = []
    for n in ast.walk(ast.parse(source)):
        if not isinstance(n, ast.Call) or any(k.arg == "encoding" for k in n.keywords):
            continue
        of = n.func.value if isinstance(n.func, ast.Attribute) else None
        name = n.func.attr if of is not None else getattr(n.func, "id", "")
        if name == "read_text" and not n.args or name == "write_text" and len(n.args) < 2:
            out.append(n.lineno)
        elif name == "open" and getattr(of, "id", "") not in NO_TEXT:
            mode = next((k.value for k in n.keywords if k.arg == "mode"), None) or next(iter(n.args[0 if of is not None else 1:]), None)
            if not (isinstance(mode, ast.Constant) and "b" in str(mode.value)):
                out.append(n.lineno)
        elif name in ("run", "Popen", "check_output") and any(k.arg in ("text", "universal_newlines") for k in n.keywords) and "sys.executable" not in ast.unparse(n):
            out.append(n.lineno)                                            # a script of ours prints as this machine does, and is read so
    return sorted(out)


@pytest.mark.parametrize("folder", ON_THE_ROUTE)
def test_every_text_file_names_its_encoding(folder):
    files = sorted((ROOT / folder).rglob("*.py"))
    assert files and [f"{p.relative_to(ROOT)}:{n}" for p in files for n in without(p.read_text(encoding="utf-8"))] == []


@pytest.mark.parametrize(("line", "found"), [
    ("p.read_text()", True), ("p.write_text(x)", True), ("open(p)", True), ("open(p, 'w')", True), ("p.open()", True), ("p.open('a')", True), ("subprocess.run(['claude'], text=True)", True),
    ("p.read_text(encoding='utf-8')", False), ("p.write_text(x, encoding='utf-8')", False), ("p.read_text('utf-8')", False), ("open(p, 'rb')", False), ("p.open('a+b')", False), ("pymupdf.open(p)", False),
    ("subprocess.run([sys.executable, 'x.py'], text=True)", False), ("subprocess.run(['claude'], text=True, encoding='utf-8')", False)])
def test_the_search_knows_one_when_it_sees_it(line, found):
    assert bool(without(line)) is found


def test_the_pound_sign_is_read_whatever_the_machine_takes_for_its_own(monkeypatch):
    """As on Windows: a read that names no encoding gets the machine's own, cp1252."""
    monkeypatch.setattr(Path, "read_text", lambda self, encoding=None, errors=None: self.read_bytes().decode(encoding or "cp1252"))
    assert "\u00a3" in runpy.run_path(str(ROOT / "bim/reader/job/opening_tags.py"))["WORDS"]["price"]
