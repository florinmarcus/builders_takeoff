"""W1.575: each place that catches an error, or ends a command, stands in `caught.txt` with its reason (design: architecture/design/faults.md, "The way up")."""
import ast
import re
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LIST = Path(__file__).with_name("caught.txt")
CODE = ("ai", "bim", "proto/w1232", "proto/w1272", "proto/w1451")      # the product, and what the single run starts
WIDE = {"ValueError", "KeyError", "TypeError", "AttributeError", "LookupError", "Exception", "BaseException"}          # round our own code these are our bugs
WHY = ("goes on", "adds", "top", "ends a command", "not the run's")
ROW = re.compile(rf"(?P<place>\S+ \S+: [^|]+?)(?: x(?P<n>\d+))? \| (?P<why>{'|'.join(WHY)}): (?P<words>.+)")


def _names(node):
    return {n.id if isinstance(n, ast.Name) else n.attr for n in ast.walk(node) if isinstance(n, (ast.Name, ast.Attribute))}


def found_in(source):
    """The places, by function and what is caught there, never by a line's number; and what is right nowhere."""
    places, wrong = Counter(), []

    def look(node, name):
        for n in ast.iter_child_nodes(node):
            its = f"{name}.{n.name}".lstrip(".") if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) else name
            at = its or "-"
            if isinstance(n, ast.ExceptHandler):
                if n.type is None:
                    wrong.append(f"{at}: a bare except")
                else:
                    places[f"{at}: {ast.unparse(n.type)}"] += 1
            elif isinstance(n, ast.Raise) and isinstance(n.cause, ast.Constant) and n.cause.value is None:
                wrong.append(f"{at}: from None")
            elif isinstance(n, ast.Call) and _names(n.func) & {"suppress"}:
                places[f"{at}: suppress({', '.join(map(ast.unparse, n.args))})"] += 1
            if isinstance(n, ast.Call) and ast.unparse(n.func) in ("SystemExit", "sys.exit", "exit", "quit", "os._exit") or isinstance(n, ast.Raise) and isinstance(n.exc, ast.Name) and n.exc.id == "SystemExit":
                places[f"{at}: {ast.unparse(n.func if isinstance(n, ast.Call) else n.exc)}"] += 1
            look(n, its)
    look(ast.parse(source), "")
    return places, wrong


def today():
    places, wrong = Counter(), []
    for p in sorted(p for of in CODE for p in (ROOT / of).rglob("*.py")):
        its, not_right = found_in(p.read_text(encoding="utf-8"))
        name = p.relative_to(ROOT).as_posix()
        places.update({f"{name} {k}": n for k, n in its.items()})
        wrong += [f"{name} {x}" for x in not_right]
    return places, wrong


def listed():
    rows = [x for x in LIST.read_text(encoding="utf-8").splitlines() if x and not x.startswith("#")]
    got = [ROW.fullmatch(x) for x in rows]
    assert all(got), f"no such row, or no reason: {[x for x, g in zip(rows, got, strict=True) if not g]}"
    return {g["place"]: (int(g["n"] or 1), g["why"], g["words"]) for g in got}


def test_each_place_that_catches_stands_in_the_list_with_its_reason():
    places, wrong = today()
    its = {k: n for k, (n, *_) in listed().items()}
    assert not wrong, f"never right (faults.md, rule 4): {wrong}"
    new = {k: n for k, n in places.items() if n > its.get(k, 0)}
    assert not new, f"let the error pass (faults.md, rule 1), or write the reason into tests/caught.txt: {new}"
    gone = {k: n for k, n in its.items() if n > places.get(k, 0)}
    assert not gone, f"no longer in the code, so take it out of tests/caught.txt: {gone}"


def test_what_catches_everything_is_a_top_and_what_catches_wide_types_says_round_what():
    for place, (_, why, words) in listed().items():
        caught = _names(ast.parse(place.partition(": ")[2]))
        if caught & {"Exception", "BaseException"}:
            assert why in ("top", "not the run's"), place
        elif caught & WIDE and why != "not the run's":
            assert re.search(r"\bround [a-z]", words), f"{place}: say round which one call, or which data from outside (faults.md, rule 3)"


@pytest.mark.parametrize(("code", "finds"), [
    ("try:\n f()\nexcept OSError:\n pass", "-: OSError"),
    ("class A:\n def b(self):\n  try:\n   f()\n  except (KeyError, x.Y) as e:\n   pass", "A.b: (KeyError, x.Y)"),
    ("def f():\n with contextlib.suppress(KeyError):\n  g()", "f: suppress(KeyError)"),
    ("def f():\n raise SystemExit('no') from e", "f: SystemExit"),
    ("def f():\n raise SystemExit", "f: SystemExit"),
    ("def f():\n sys.exit(2)", "f: sys.exit"),
])
def test_a_new_place_is_found_whatever_its_form(code, finds):
    assert found_in(code) == ({finds: 1}, [])


@pytest.mark.parametrize("code", ["try:\n f()\nexcept:\n pass", "try:\n f()\nexcept OSError as e:\n raise Refused('x') from None"])
def test_a_bare_except_and_a_cause_cut_off_are_right_nowhere(code):
    assert len(found_in(code)[1]) == 1
