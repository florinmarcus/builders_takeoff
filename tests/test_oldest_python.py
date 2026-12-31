"""pyproject.toml promises Python 3.11, and every machine that runs our tests has 3.12, where a file that 3.11 cannot even start looks sound (W1.487, 31 Dec 2026).
So the f-strings are read token by token: up to 3.11 an f-string may not hold, inside its braces, its own quote sign, a backslash or a comment.

Not found here: what else came with 3.12, such as `type X = ...`, `def f[T](...)`, or a name of the standard library that is new there."""
import io
import tokenize
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FOLDERS = ("ai", "bim", "evals", "proto", "takeoff", "tests", "tools")
by_token = pytest.mark.skipif(not hasattr(tokenize, "FSTRING_START"), reason="an older Python stops at such a line by itself")


def too_new(source: str) -> list[int]:
    """The lines of f-strings that Python 3.11 does not take."""
    out: set[int] = set()
    quotes: list[str] = []                                                       # of the f-strings we are in, the outermost first
    for t in tokenize.generate_tokens(io.StringIO(source).readline):
        name = tokenize.tok_name[t.type]
        inside = len(quotes) > (name in ("FSTRING_MIDDLE", "FSTRING_END"))         # an f-string's own text is no part of its braces
        if inside and (name == "COMMENT" or "\\" in t.string):
            out.add(t.start[0])
        if name in ("FSTRING_START", "STRING"):
            sign = t.string.lstrip("rRbBfFuU")
            sign = sign[:3] if sign[:3] in ('"""', "'''") else sign[:1]
            if sign in quotes:
                out.add(t.start[0])
            if name == "FSTRING_START":
                quotes.append(sign)
        elif name == "FSTRING_END":
            quotes.pop()
    return sorted(out)


@by_token
@pytest.mark.parametrize("folder", FOLDERS)
def test_every_file_starts_on_the_oldest_python_we_promise(folder):
    files = sorted((ROOT / folder).rglob("*.py"))
    assert files and [f"{p.relative_to(ROOT)}:{n}" for p in files for n in too_new(p.read_text(encoding="utf-8"))] == []


@by_token
@pytest.mark.parametrize(("line", "found"), [
    ('f"{d["a"]}"', True), ("f'{d['a']}'", True), ('f"{f"{y}"}"', True), ("f\"{'\\n'.join(y)}\"", True), ("f\"{f'{y}\\n'}\"", True), ('f"""{x  # why\n}"""', True),
    ("f\"{d['a']}\"", False), ("f\"{f'{y}'}\" + \"b\"", False), ('f"""{d["a"]}"""', False), ('f"{x}\\n"', False), ('f"{x:>{n}}" + "\\n"', False), ('"a" "b"', False)])
def test_the_search_knows_one_when_it_sees_it(line, found):
    assert bool(too_new(f"z = {line}\n")) is found
