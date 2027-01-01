"""The move of W1.550: `bim/joblist/held.py` and `answers.py` become a package each, one file for one job. Run it on a clean checkout of any `main`; run again, it
makes the same files. It cuts at top-level statements and writes each, letter for letter, into the file the table below names; only imports are made anew.
It stops, and writes nothing, where a file it would change is not committed, where a name is in no file of the table, where the files would import each other in a ring, or where a statement is lost.

    uv run python tools/split_list.py [--check]      # --check: the files there now are the ones it would make of the old file at --of COMMIT"""
from __future__ import annotations

import argparse
import ast
import subprocess
import sys
from itertools import pairwise
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIST = ROOT / "bim" / "joblist"
DESIGN = {"held": "architecture/design/quantities.md, \"The picture\" and \"Doubts\"", "answers": "architecture/design/questions.md"}
# by package and file, what it is for and the names that stand in it; a name not here stops the move
FILES: dict[str, dict[str, tuple[str, str]]] = {
    "held": {
        "reading": ("One saved reading of a storey, what an answer takes out of it or says of it, and how a thing is looked up in it",
                    "Taken RoomSaid Reading SLOPES FLAT SAID_SLOPES _texts _shape _find _region _ceiling _as_seen _named"),
        "state": ("What is held so far: the BIM model, the doubts, and whose each thing is", "SCRAP_M2 WHY Held is_listed NEAR_M"),
        "rooms": ("The rooms of a storey into the BIM model, and what the sheet prints of them",
                  "HALL MAY_BE_OUTSIDE NO_FLOOR NOT_SURE _why_no_floor _room_as_held _one_room_a_name _changed _rooms _corner _place _asked _printed _within _sides _loops"),
        "heights": ("How high rooms, walls and doors are", "_heights_again _heights _wall_heights _door_head _thick _called _parts _drops"),
        "doors": ("The doors of a storey, those with no wall, and what is not sure of them",
                  "ASKED_M CHECKS NOT_PRINTED TOO_TALL LOOSE tag_id _doors _noted _added _not_sure _lone_doors"),
        "outside": ("Whether the outside walls of a storey close, and what may lie behind them", "LEFT_OUT COUNTED FACES_OUT _closed _open_ring _roof_behind"),
        "holes": ("Stairs, lifts, voids and other holes in a floor or a ceiling", "WORDS _hole_word _hole _open_above _open_spaces _stairs _stair_hole"),
        "storey": ("Saved readings of a house's storeys to one BIM model, storey by storey, each in the order of its parts", "FILL hold _storey_high _said_to_slope _storey"),
    },
    "answers": {
        "names": ("What a wall or a door is called in both readings, so that an answer finds it again", "WALL_M Name _names own_ids _held _raw _second _called _pair_walls"),
        "state": ("The list as worked out once: its questions, each with its places", "ASK Seen Spot Question Work told_from _put _told"),
        "walls": ("What an answer does to the walls beside a room, and what stays open there",
                  "NEEDLESS _every_part _walls_needless _walls_place _walls_reached _walls_left_open"),
        "places": ("Where a question is asked, and what an answer leaves open there", "_spots _place_all _placed _naming _settle _said_two _widths_left_open"),
        "said": ("What an answer says of rooms, walls and doors, for the readings to be held again",
                 "TOLD NO_SLOPE NO_LINE Gone _chosen _needless _said_of_rooms _room_told _carried _taken_out _doors_out _written_down _do_not_meet"),
        "work": ("The list worked out again with answers, by a run of the same code and never by hand", "work _looked _much"),
        "steps": ("What each answer changed, and the job as if we had stopped asking sooner", "SAME OUTLINED BANDS Answer Step play in_words _outlined _rooms Stop replay stop"),
    },
}
# tests that reach through the old module for what it only imported, or for a name of its own that is no one else's business: by file, what stands there and what will
TESTS = {
    "test_joblist_holes.py": [('(h, "hole_in_storey"', '(h.holes, "hole_in_storey"'), ('(h.eye, "outline"', '(eye, "outline"'), ('(h.pl, "shift_down"', '("bim.joblist.places.shift_down"')],
    "test_joblist_stairs.py": [('(h.eye, "outline"', '(eye, "outline"')],
    "test_joblist_roof_space.py": [('(h.pl, "smaller_both_ways"', '("bim.joblist.places.smaller_both_ways"')],
    "test_joblist_answers.py": [("an._settle(", "an.places._settle(")],
}


def names_of(n: ast.stmt) -> list[str]:
    """What a top-level statement defines."""
    if isinstance(n, ast.FunctionDef | ast.ClassDef):
        return [n.name]
    targets = n.targets if isinstance(n, ast.Assign) else [n.target] if isinstance(n, ast.AnnAssign) else []
    return [x.id for t in targets for x in ast.walk(t) if isinstance(x, ast.Name)]


def parts(source: str) -> tuple[dict[str, str], list[tuple[list[str], str]], list[str]]:
    """The imports by the name they give, each as a line of its own; every other statement with what it defines and the comments on it; and `__all__`."""
    tree, rows = ast.parse(source), source.splitlines()
    gives, out, public, last = {}, [], [], 0
    for n in tree.body:
        first = min([n.lineno, *(d.lineno for d in getattr(n, "decorator_list", ()))])
        text = "\n".join(rows[last:n.end_lineno]).strip("\n")
        last = n.end_lineno
        if n is tree.body[0]:
            continue                                          # its docstring: each new file has its own
        if isinstance(n, ast.Import | ast.ImportFrom):
            head = "" if isinstance(n, ast.Import) else f"from {n.module} "
            gives |= {(a.asname or a.name): f"{head}import {a.name}{f' as {a.asname}' if a.asname else ''}" for a in n.names}
        elif names_of(n) == ["__all__"]:
            public = ast.literal_eval(n.value)
        elif names_of(n):
            out.append((names_of(n), text))
        else:
            sys.exit(f"Stopped: line {first} is neither an import nor a definition")
    if rest := [x for x in rows[last:] if x.strip()]:
        sys.exit(f"Stopped: {len(rest)} lines stand after the last statement")
    gives.pop("annotations", None)
    return gives, out, public


def used(text: str) -> set[str]:
    """The names a piece of code reads, those of a type in quotes too."""
    tree = ast.parse(text)
    quoted = [x.value for n in ast.walk(tree) for a in (getattr(n, "annotation", None), getattr(n, "returns", None)) if a for x in ast.walk(a)
              if isinstance(x, ast.Constant) and isinstance(x.value, str)]
    return {x.id for t in (tree, *map(ast.parse, quoted)) for x in ast.walk(t) if isinstance(x, ast.Name)}


def made(package: str, source: str) -> dict[str, str]:
    """By file name, the text of each file of the package."""
    gives, body, public = parts(source)
    table = {k: of for of, (_, names) in FILES[package].items() for k in names.split()}
    where: dict[str, str] = {}
    for names, _ in body:
        if len(at := {table[k] for k in names if k in table}) != 1:
            sys.exit(f"Stopped: {', '.join(names)} of {package}.py stands in {len(at)} files of the table. Write it into one")
        where |= dict.fromkeys(names, at.pop())
    if gone := table.keys() - where.keys():
        sys.exit(f"Stopped: {package}.py defines no {', '.join(sorted(gone))} any more. Take it out of the table")
    texts = {of: [t for names, t in body if where[names[0]] == of] for of in FILES[package]}
    needs = {of: {k for t in ts for k in used(t)} for of, ts in texts.items()}
    _no_ring(package, {of: {where[k] for k in ks if k in where} - {of} for of, ks in needs.items()})
    out = {}
    for of, ts in texts.items():
        lines = {gives[k] for k in needs[of] if k in gives and k not in where} | {f"from bim.joblist.{package}.{where[k]} import {k}" for k in needs[of] if where.get(k, of) != of}
        head = f'"""{FILES[package][of][0]}\n(design: {DESIGN[package]}). Cut out of one file as it was (W1.550)."""\nfrom __future__ import annotations\n\n'
        out[f"{of}.py"] = head + "\n".join(sorted(lines)) + "\n\n" + _spaced(ts) + "\n"
    asked = sorted({*public, *_asked_for(package)} & where.keys())
    out["__init__.py"] = (f'"""{FILES[package]["storey" if package == "held" else "work"][0]}\n(design: {DESIGN[package]}). What other code may ask of it; each file here has one job."""\n'
                          + "\n".join(f"from bim.joblist.{package}.{where[k]} import {k}" for k in asked) + "\n\n__all__ = [\n" + "\n".join(f"    \"{k}\"," for k in asked) + "\n]\n")
    return out


def _spaced(texts: list[str]) -> str:
    out = texts[0]
    for a, b in pairwise(texts):
        is_plain = all(names_of(ast.parse(t).body[-1])[0].isupper() for t in (a, b))
        out += ("\n" if is_plain else "\n\n\n") + b
    return out


def _no_ring(package: str, needs: dict[str, set[str]]) -> None:
    left = dict(needs)
    while left:
        free = [k for k, v in left.items() if not v & left.keys()]
        if not free:
            sys.exit(f"Stopped: these files of {package} import each other: " + "; ".join(f"{k} <- {', '.join(sorted(v & left.keys()))}" for k, v in left.items()))
        for k in free:
            del left[k]


def _asked_for(package: str) -> set[str]:
    """What other code takes from it, by name or through the module."""
    out = set()
    for p in (x for of in ("bim", "proto", "evals", "tests", "tools") for x in (ROOT / of).rglob("*.py")):
        if p.parent == LIST / package or p == Path(__file__).resolve() or "joblist" not in (text := p.read_text(encoding="utf-8")):
            continue
        tree, called = ast.parse(text), set()
        for n in (x for x in ast.walk(tree) if isinstance(x, ast.ImportFrom)):
            out |= {a.name for a in n.names} if n.module == f"bim.joblist.{package}" else set()
            called |= {a.asname or a.name for a in n.names if n.module == "bim.joblist" and a.name == package}
        out |= {x.attr for x in ast.walk(tree) if isinstance(x, ast.Attribute) and isinstance(x.value, ast.Name) and x.value.id in called}
    return {x for x in out if not x.startswith("_")}


def proved(package: str, source: str, files: dict[str, str]) -> None:
    """Each statement of the old file stands in exactly one new one, letter for letter, and no new one holds anything else."""
    old = [t for _, t in parts(source)[1]]
    new = [t for name, text in files.items() if name != "__init__.py" for _, t in parts(text)[1]]
    if sorted(old) != sorted(new):
        sys.exit(f"Stopped: {package}: {len(set(old) - set(new))} statements are lost or changed, {len(set(new) - set(old))} are new")
    print(f"{package}: {len(old)} statements, each in exactly one of {len(files) - 1} files, letter for letter")


def _tests() -> None:
    for name, pairs in TESTS.items():
        at = ROOT / "tests" / name
        text = at.read_text(encoding="utf-8")
        for a, b in pairs:
            if a not in text and b not in text:
                sys.exit(f"Stopped: {name} holds no {a!r}")
            text = text.replace(b, a).replace(a, b)
        at.write_text(text, encoding="utf-8")


def _sizes() -> None:
    """The list of what is over a size limit: the same parts, by their new files."""
    sys.path.insert(0, str(ROOT))
    from tests import test_code_size as size
    now, then = size.today(), size.listed(size.LIST.read_text(encoding="utf-8"))
    here = {k: v for k, v in now.items() if k.startswith(tuple(f"bim/joblist/{p}/" for p in FILES))}
    kept = [x for x in size.LIST.read_text(encoding="utf-8").splitlines() if x.split(": ")[0] not in {*(f"bim/joblist/{p}.py" for p in FILES), *here}]
    size.LIST.write_text("\n".join(sorted([*kept, *(size.line(k, v) for k, v in here.items())])) + "\n", encoding="utf-8")
    if then and (bad := [x for x in size.wrong(size.today(), size.listed(size.LIST.read_text(encoding="utf-8"))) if x.startswith("bim/joblist/")]):
        sys.exit("Stopped: " + "; ".join(bad))


def finished(package: str, files: dict[str, str]) -> dict[str, str]:
    """The same with their imports in order, and none that is not used, by our own settings."""
    return {name: subprocess.run(["uv", "run", "ruff", "check", "--quiet", "--select", "I,F401", "--fix", "--config", "lint.isort.known-first-party=[\"bim\"]",
                                  "--stdin-filename", str(LIST / package / name), "-"],
                                 cwd=ROOT, input=text, capture_output=True, text=True, check=True).stdout for name, text in files.items()}


def other(package: str, files: dict[str, str]) -> list[str]:
    """Where the files there now are not the very ones that the script makes."""
    there = {p.name: p.read_text(encoding="utf-8") for p in (LIST / package).glob("*.py")}
    return [f"{package}/{k}" for k in sorted(there.keys() | files.keys()) if there.get(k) != files.get(k)]


def not_committed() -> list[str]:
    paths = [f"bim/joblist/{x}" for p in FILES for x in (p, f"{p}.py")] + [f"tests/{x}" for x in (*TESTS, "code_size.txt")]
    return subprocess.run(["git", "status", "--porcelain", "--", *paths], cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--of", default="HEAD", help="the commit that has the old files, or a folder that holds them")
    a = ap.parse_args()
    if not a.check and (rows := not_committed()):
        sys.exit(f"Stopped: {len(rows)} files that the move would change are not committed, and nothing could bring them back: {'; '.join(rows)}")
    got = {}
    for package in FILES:
        source = (Path(a.of) / f"{package}.py").read_text(encoding="utf-8") if Path(a.of).is_dir() else subprocess.run(
            ["git", "show", f"{a.of}:bim/joblist/{package}.py"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
        got[package] = finished(package, made(package, source))
        proved(package, source, got[package])
    if a.check:
        if bad := [x for package, files in got.items() for x in other(package, files)]:
            sys.exit(f"Stopped: not as the script makes them: {', '.join(bad)}")
        print("the files there are the very ones that the script makes")
        return
    for package, files in got.items():
        (LIST / f"{package}.py").unlink(missing_ok=True)
        (LIST / package).mkdir(exist_ok=True)
        for name, text in files.items():
            (LIST / package / name).write_text(text, encoding="utf-8")
    _tests()
    _sizes()


if __name__ == "__main__":
    main()
