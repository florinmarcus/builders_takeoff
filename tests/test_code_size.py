"""W1.499: the code and the design pages get no harder to read. `code_size.txt` holds what is over a limit today: a part may get better, never worse, and
nothing new may be over (design: architecture/design/code-guidelines.md, "Size")."""
import ast
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LIST = Path(__file__).with_name("code_size.txt")
CODE = ("bim", "proto/w1232", "proto/w1272", "proto/w1451")          # the product, and what the single run starts
PAGES = "architecture/design"
LOOKED_UP = "rules-register.md"                                      # a table: each rule needs its row there, and its evidence is never cut to fit
WIDE, STEP = 160, 100                                                # a line's characters; a page's words are counted up to the next hundred
LIMITS = {"lines": 60, "branches": 25, "wide lines": 0, "words": 10000}
BRANCH = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.IfExp, ast.BoolOp, ast.comprehension, ast.ExceptHandler)


def over(sizes):
    return {k: n for k, n in sizes.items() if n > LIMITS[k[1]]}


def of_code(source):
    """What is over a limit in one file, by the function's name ("" for the file) and what is counted. An inner function counts in the outer one too."""
    out = {("", "wide lines"): sum(len(x) > WIDE for x in source.splitlines())}

    def look(node, name):
        for n in ast.iter_child_nodes(node):
            is_function = isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
            its = f"{name}.{n.name}".lstrip(".") if is_function or isinstance(n, ast.ClassDef) else name
            if is_function:
                for unit, size in (("lines", n.end_lineno - n.lineno + 1), ("branches", 1 + sum(isinstance(x, BRANCH) for x in ast.walk(n)))):
                    out[its, unit] = max(size, out.get((its, unit), 0))
            look(n, its)
    look(ast.parse(source), "")
    return over(out)


def of_page(text):
    return over({("", "words"): -(-len(text.split()) // STEP) * STEP})


def today():
    found = {p: of_code(p.read_text(encoding="utf-8")) for folder in CODE for p in (ROOT / folder).rglob("*.py")}
    found |= {p: of_page(p.read_text(encoding="utf-8")) for p in (ROOT / PAGES).rglob("*.md") if p.name != LOOKED_UP}
    return {p.relative_to(ROOT).as_posix(): its for p, its in found.items() if its}


def line(path, its):
    return f"{path}: " + ", ".join(f"{name} {n} {unit}".strip() for (name, unit), n in sorted(its.items()))


def listed(text):
    rows = (row.split(": ") for row in text.splitlines())
    return {path: {(name, unit): int(n) for name, n, unit in re.findall(r"(?:(\S+) )?(\d+) ([a-z ]+)", its)} for path, its in rows}


def wrong(now, then):
    """What to do, a line for each part that is worse than its limit, or better than its line in the list."""
    out = []
    old, new = ({(p, *k): n for p, its in x.items() for k, n in its.items()} for x in (then, now))
    freed = {u: sum(max(n - new.get(k, 0), 0) for k, n in old.items() if k[2] == u) for u in LIMITS}          # by parts that shrank or went
    for k in sorted({*old, *new}):
        path, name, unit = k
        limit, n = old.get(k, LIMITS[unit]), new.get(k, 0)
        part = f"{path}{name and f', {name}'}"
        what = f"lines over {WIDE} characters" if unit == "wide lines" else unit
        its = f"Write its line: {line(path, now[path])}" if path in now else "Take its line out"
        if n > limit and k not in old and n <= freed[unit]:
            freed[unit] -= n
            out.append(f"{part}: {n} {what}, not in the list, and other parts lost as many. If it was moved or cut out of them: {its}")
        elif n > limit:
            out.append(f"{part}: {n} {what}, and the limit is {limit}. Make it shorter; the list never goes up")
        elif n < limit and k in old:
            out.append(f"{part}: better than its {limit} {what} in the list. {its}")
    return out


def test_no_part_is_harder_to_read_than_the_list_says():
    rows = LIST.read_text(encoding="utf-8")
    assert rows.splitlines() == sorted(set(rows.splitlines())), "one line a file, sorted, so that two branches seldom change the same place"
    todo = wrong(today(), listed(rows))
    assert not todo, f"{LIST.name}:\n" + "\n".join(todo)


def drawn(lines=61, branches=26, wide=1):
    body = ["    if x: pass"] * (branches - 1) + ["    x = 1"] * (lines - branches)
    return "\n".join(["class A:", "  def f(x):", *body, *["#" * (WIDE + 1)] * wide]).replace("\n    ", "\n      ")


def test_what_is_over_is_counted_and_what_is_at_the_limit_is_not():
    assert of_code(drawn()) == {("A.f", "lines"): 61, ("A.f", "branches"): 26, ("", "wide lines"): 1}
    assert of_code(drawn(60, 25, 0)) == {} and of_page("a " * 10000) == {} and of_page("a " * 10001) == {("", "words"): 10100}


@pytest.mark.parametrize("more", [{"lines": 62}, {"branches": 27}, {"wide": 2}])
def test_a_part_made_worse_is_refused_and_one_made_better_asks_for_a_lower_number(more):
    old, new = {"a.py": of_code(drawn())}, {"a.py": of_code(drawn(**more))}
    assert listed(line("a.py", old["a.py"])) == old and wrong(old, old) == []
    worse, = wrong(new, old)
    assert "a.py" in worse and "Make it shorter" in worse
    better, = wrong(old, new)
    assert line("a.py", old["a.py"]) in better
    assert len(wrong(new, {})) == 3 and all("Make it shorter" in x for x in wrong(new, {}))                      # a new file over the limits
    assert all("Take its line out" in x for x in wrong({}, new))


def test_a_page_that_grows_is_refused_and_one_cut_in_two_is_told_what_to_write():
    old = {"a.md": of_page("a " * 30000)}
    assert "Make it shorter" in wrong({"a.md": of_page("a " * 30001)}, old)[0]
    first, second = wrong({name: of_page("a " * 15000) for name in ("a.md", "b.md")}, old)
    three = wrong({name: of_page("a " * 15000) for name in ("a.md", "b.md", "c.md")}, old)
    assert "Make it shorter" in three[2]                        # what one part lost is taken along once
    assert "a.md: 15000 words" in first and "moved or cut out" in second and "b.md: 15000 words" in second
