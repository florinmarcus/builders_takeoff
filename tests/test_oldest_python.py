"""pyproject.toml promises Python 3.11. From 3.12 on an f-string may hold its own quote sign inside; on 3.11 such a file does not start at all, and every machine of ours runs a
newer one (W1.487, 31 Dec 2026)."""
import io
import tokenize
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def reused(source: str) -> list[int]:
    """The lines where a string inside an f-string takes the f-string's own quote sign."""
    out, open_ = [], []
    for t in tokenize.generate_tokens(io.StringIO(source).readline):
        name = tokenize.tok_name[t.type]
        if name in ("FSTRING_START", "STRING"):
            quote = t.string.lstrip("rRbBfFuU")
            quote = quote[:3] if quote[:3] in ('"""', "'''") else quote[:1]
            out += [t.start[0]] if quote in open_ else []
            if name == "FSTRING_START":
                open_.append(quote)
        elif name == "FSTRING_END":
            open_.pop()
    return out


@pytest.mark.parametrize("folder", ["bim", "proto"])
def test_every_file_can_start_on_the_oldest_python_we_promise(folder):
    assert [f"{p.relative_to(ROOT)}:{n}" for p in sorted((ROOT / folder).rglob("*.py")) for n in reused(p.read_text(encoding="utf-8"))] == []


@pytest.mark.skipif(not hasattr(tokenize, "FSTRING_START"), reason="an older Python stops at such a line by itself")
def test_the_search_knows_one_when_it_sees_it():
    assert reused("""x = f"{d["a"]}" """) == [1] and not reused("""x = f"{d['a']} {f'{y}'}" + "b" """) and not reused('x = f"""{d["a"]}"""')
