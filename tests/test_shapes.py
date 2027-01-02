"""W1.574: a check of the AI's answer may refuse an answer of the shape that it counts on, and never trips over one: that would lose a floor as a fault of ours
(design: architecture/design/faults.md, "Whose fault is it"). Each question of the code is found here by itself, with its own check and its own shape."""
import ast
import importlib.util
import random
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("pymupdf")

from bim.reader.floor.ask import fits  # noqa: E402
from bim.reader.job.heights import labels  # noqa: E402
from bim.run import job  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TIMES = 12000
ODD = ["", " ", "0", "-3", "1e9", "None", "a b", "é", "L1", "M1", "L1 ", "x" * 300]
JUNK = [None, True, -1, 1e9, float("nan"), "", "x", [], {}, [[1]], {"what": None}, {"id": []}]
IDS = ["A1", "B2", "C1"]
# what stands in a check beside the answer and the names of its file, for each question: a few ids of each
ROWS = [{"id": i} for i in IDS]
KNOWN = {
    ("bim/reader/floor/look_gaps.py", "gap_words"): {"new": ROWS},
    ("bim/reader/floor/look_names.py", "name_words"): {"texts": [(i, None) for i in IDS]},
    ("bim/reader/floor/look_rooms.py", "room_words"): {"new": ROWS},
    ("bim/reader/floor/look_walls.py", "trace"): {"strips": IDS},
    ("bim/run/ask_job.py", "job"): {"offered": SimpleNamespace(lines=[SimpleNamespace(id=i, is_drawn=i == "C1") for i in IDS]), "FACTS": job.FACTS, "OLD": job.OLD},
    ("proto/w1228/label.py", "labels"): {"measured": {"candidates": ROWS}},
    ("proto/w1232/doors.py", "columns"): {"fresh": IDS, "ids": {i: i for i in IDS}, "found": {i: {"kind": k} for i, k in zip(IDS, ("size", "leaf", "hole"), strict=True)}},
    ("proto/w1232/doors.py", "words"): {"fresh": IDS},
    ("proto/w1232/glass.py", "glass_words"): {"out": ROWS},
    ("proto/w1232/look_again.py", "look"): {"places": ROWS, "trace": {"H": {"C1": "", "L7": ""}, "walls": [{"id": "B2"}]}},
    ("proto/w1232/near_look.py", "near"): {"fresh": IDS},
    ("proto/w1232/openings.py", "openings_said"): {"at": dict.fromkeys(IDS), "tags": dict.fromkeys(IDS)},
    ("proto/w1232/stairs.py", "said"): {"ids": IDS},
    ("proto/w1268/count.py", "count"): {},
    ("proto/w1332/heights.py", "heights"): {"ids": set(IDS), "listed": {"rooms": {"G": ROWS}}, "storey": "G", "WAYS": labels.WAYS, "CEILINGS": labels.CEILINGS},
}


def questions():
    """Each call of `ask` in the code: its file, its name and the call."""
    for p in sorted(p for of in ("bim", "proto") for p in (ROOT / of).rglob("*.py")):
        tree = ast.parse(p.read_text(encoding="utf-8"))
        came = [(n.module, a) for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names if a.name == "ask"]
        assert not [a for of, a in came if of == "bim.reader.floor" or of == "bim.reader.floor.ask" and a.asname], f"{p}: take `ask` in by its own name, so that it is found here"
        if any(of == "bim.reader.floor.ask" for of, _ in came):
            for n in ast.walk(tree):
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "ask":
                    yield p.relative_to(ROOT).as_posix(), ast.literal_eval(n.args[3]), n, tree


def check_of(file, call, tree, known):
    """The check and the shape as the code hands them in, in a copy of its module that knows `known`; and each set of words in it."""
    spec = importlib.util.spec_from_file_location(f"shapes_{Path(file).stem}", ROOT / file)
    spec.loader.exec_module(module := importlib.util.module_from_spec(spec))
    here = vars(module)
    here |= known
    words = [sorted(v) for k, v in here.items() if k != "__builtins__" and isinstance(v, (set, frozenset, dict, tuple)) and v and all(isinstance(x, str) for x in v)]
    if isinstance(call.args[4], ast.Name):                    # a function inside the one that asks
        inner, = (n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == call.args[4].id)
        exec(compile(ast.Module([inner], []), file, "exec"), here)                          # noqa: S102  our own code
    elif inner := [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "refused" and n not in tree.body]:
        exec(compile(ast.Module(inner, []), file, "exec"), here)                            # noqa: S102
    shape, = (k.value for k in call.keywords if k.arg == "shape")
    return *(eval(compile(ast.Expression(x), file, "eval"), here) for x in (call.args[4], shape)), words  # noqa: S307


def made(r, shape, words, of=""):
    """An answer of this shape, as odd as it can be. `words`, by the place in the answer (`of`): then it is nearly right, so that it gets past the first
    thing that is looked at; None: nothing of it is."""
    if isinstance(shape, tuple):
        return made(r, r.choice(shape), words, of)
    if isinstance(shape, list):
        return [made(r, shape[0], words, of) for _ in range(r.choice((0, 0, 1, 3)))]
    if isinstance(shape, dict):
        out = {r.choice(ODD): r.choice(JUNK)} if "*" not in shape and r.random() < 0.3 else {}
        for name, its in shape.items():
            if name == "*":
                out |= {i: made(r, its, words, f"{of}*") for i in (r.choice((IDS, IDS[:2], IDS[2:], [])) if words else r.choice(([*IDS, r.choice(ODD)], IDS, [])))}
            elif not name.endswith("?") or r.random() < 0.8:
                out[name.rstrip("?")] = made(r, its, words, f"{of}.{name}")
        return out
    if shape is str:
        return r.choice(words[of]) if words else r.choice(r.choice((IDS, ODD)))
    return {dict: lambda: {r.choice([*ODD, "what", "is", "id", "outlines", "inside"]): r.choice(JUNK) for _ in range(r.randrange(3))}, list: lambda: r.sample(JUNK, r.randrange(3)),
            type(None): lambda: None}[shape]()


class Near(dict):
    """For each place in one answer one of the sets of words, by lot."""
    def __init__(self, r, sets):
        super().__init__()
        self.r, self.sets = r, sets

    def __missing__(self, of):
        self[of] = self.r.choice(self.sets)
        return self[of]

    def __bool__(self):
        return True


def test_each_question_of_the_code_hands_in_its_shape_and_is_tried_here():
    its = [(file, name, {k.arg for k in call.keywords}) for file, name, call, _ in questions()]
    assert {(f, n) for f, n, _ in its} == set(KNOWN), "a new question: give it its shape, and a line in KNOWN"
    assert not [(f, n) for f, n, more in its if "shape" not in more]


@pytest.mark.parametrize(("file", "name"), KNOWN)
def test_no_check_trips_over_an_answer_of_the_shape_it_counts_on(file, name, monkeypatch):
    for of in ("proto/w1228", "proto/w1232"):
        monkeypatch.syspath_prepend(str(ROOT / of))
    (call, tree), = ((c, t) for f, n, c, t in questions() if (f, n) == (file, name))
    refused, shape, words = check_of(file, call, tree, KNOWN[file, name])
    r, said = random.Random(f"{file} {name}"), []             # noqa: S311  the same answers each time
    for n in range(TIMES):
        got = made(r, shape, Near(r, [*words, IDS, ["L1", "L2"], ["M1"]]) if n % 2 else None)
        assert fits(got, shape), f"the test itself: {got}"
        try:
            said.append(refused(got))
        except (KeyError, TypeError, AttributeError, ValueError) as e:
            pytest.fail(f"the shape is too wide for its check, which trips ({type(e).__name__}: {e}) over {got}")
    assert all(x is None or isinstance(x, str) for x in said) and any(said)
