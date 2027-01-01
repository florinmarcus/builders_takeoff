"""The move of W1.560: what stands of each kind of doubt in the tables of `doubts.py`, `questions.py`, `causes.py`, `money.py`, `lines.py` and `needs.py` goes into one
record a kind, in `bim/joblist/kinds/`, a file for each subject. Run it on a clean checkout of any `main`; run again, it makes the same files. Words and answers are
taken over as they are; only where a long line is broken is new. It stops, and writes nothing, where a file it would change is not committed, where a kind stands in no
subject or in two, or where an entry, a field of it or a comment of the old tables is left over.

    uv run python tools/join_kinds.py                         # the move
    uv run python tools/join_kinds.py --check --of COMMIT     # every old table is what it was at COMMIT, and every comment of it stands in a new file"""
from __future__ import annotations

import argparse
import ast
import io
import json
import re
import subprocess
import sys
import tempfile
import textwrap
import tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOUBTS, QUESTIONS, CAUSES, MONEY, LINES, NEEDS = (f"bim/joblist/{n}.py" if d == "j" else f"bim/{d}/{n}.py" for d, n in (
    ("j", "doubts"), ("j", "questions"), ("draft", "causes"), ("run", "money"), ("j", "lines"), ("j", "needs")))
OLD = (DOUBTS, QUESTIONS, CAUSES, MONEY, LINES, NEEDS)
PACKAGE, SIZES = "bim/joblist/kinds", "tests/code_size.txt"
WIDE = 150
# The subjects, in the order in which questions of equal money are asked, and in each its kinds, in that order too. A kind not here stops the move
SUBJECTS: dict[str, tuple[str, str]] = {
    "job": ("the whole job: what is new, which finishes and types, how high a storey is", "level status some_there finish type"),
    "rooms": ("the rooms, their names and where one stops", "no_rooms room_lost joined side open_plan no_name words screen scrap one_space"),
    "stairs": ("stairs, lifts, voids and other holes", "stair stair_in stair_off stair_more lift_in void_in walked hole_lost no_stair stair_beside floor_hole open_above ceiling_hole all_hole all_open"),
    "floor_given": ("what a person said of the floor in a space", "said_walls said_ceiling said_part said_open no_floor round_it under_it"),
    "ceilings": ("the ceilings, flat or not", "ceiling drop slopes slope_said"),
    "spaces": ("whether what is held fills the storey", "two_parts space unfilled"),
    "skirting": ("what runs along the sides of a room", "at_hole at_screen units"),
    "walls": ("a wall as it is drawn, inside or outside", "open_end end_lost not_new wall_out"),
    "outside_walls": ("the outside walls: whether they close, and what is behind them", "no_ring ring_bodies beside roof_behind outside_wall_lost"),
    "inside_walls": ("the inside walls: how high, how long, and one not held", "wall_head wall_wait wall_side wall_two wall_door walls_go_on inside_wall_lost faces_out runs_in"),
    "doors": ("the doors and the open ways", "two_doors door two_wide schedule inside_door_lost outside_door_lost door_lost lone_door lone_wide lone_door_out door_in_front door_said door_before_way no_width way "
              "lift_door door_out screen_door doors_in"),
    "windows": ("the windows, and what could not be named in the outside walls", "window_lost opening_lost openings_asked windows_asked no_height window windows_in"),
    "readings": ("what a reading was not sure of, the two readings beside each other, and a look at the marked plans", "reader differ second only_second looked room_right size_walls size_inside no_effect"),
    "estimator": ("what the estimator is asked, by number", "ask skirting,ask apart,ask split,ask parted,ask ceiling"),
}
# comments that stood over a part of the old table: the subjects' own words say it now
HEADINGS = {"what a thing is, not how much of it there is", "the rooms", "the walls", "the doors", "the windows, and what the openings' step could not name in the outside walls", "what the estimator is asked",
            "the two readings, and a look at the marked plans"}
FIELDS = '''
    # what a question of this kind is asked, and answered with, in `answer.py`; none: it is never asked by itself
    ask: tuple[str, tuple[Choice, ...]] | None = None
    look: str = ""                        # the question in other words, where the picture shows less than it asks
    money: str = ""                       # BIG, MEDIUM or SMALL: what a wrong answer costs. Of two alike the one that stands first is asked first
    of_whole: str = ""                    # HOUSE or STOREY: it is asked once of all of it, and not of a place
    same_as: str = ""                     # the kind that asks the same fact in other words
    each_part: bool = False               # what is said of one part of a space says nothing of the whole: every part must have its answer
    # in the draft
    short: str = ""                       # its few words, as a line says it. {0}, {1}: what the case adds (`causes.EACH`)
    head: str = ""                        # its question in the draft, where that is not `ask`'s and not `text`
    taken: str = ""                       # what stands there where it is not asked, as it moves no number
    left_out: LeftOut | None = None       # its entry under "Not measured"
    two_sizes: bool = False               # two places of one size are two sizes, never one
    # what it does to a line
    any_thing: bool = False               # it may be about anything: we have no words of our own for it, or a wall may be missed there
    only_more: bool = False               # one of the doubts on a ceiling whose answer can only add to it
    too_large: bool = False               # what makes an area of walls too large
    is_stair: bool = False                # the m2 said to it are a stair's (`doubts.SAYS_THE_STAIR`)'''
RECORD_HEAD = '''"""What is known of a kind of doubt, all in one record (design: architecture/design/questions.md). To add a kind: one record in the file of its
subject, and the place in the code that raises it. No other table names a kind (`tests/test_one_kind_one_record.py`)."""
from __future__ import annotations

from dataclasses import dataclass

from bim.joblist.kinds.answer import Choice

BIG, MEDIUM, SMALL = "big", "medium", "small"
HOUSE, STOREY = "house", "storey"
ON_PLAN, ON_SECTIONS = "The floor plan.", "The section and elevation drawings."
EACH_ROOM, NONE_LEFT = "each room", "none left"


@dataclass(frozen=True)
class LeftOut:
    """An entry under "Not measured"."""
    what: str
    where: str = ON_PLAN                  # the sheet that would say it
    why: str = ""                         # "": the question's own words
    of: str = ""                          # EACH_ROOM: once for each room it is about. NONE_LEFT: of a room that has none of it


'''


def stop(why: str) -> None:
    sys.exit(f"Stopped, and nothing is written: {why}")


# ---- what stands there ---------------------------------------------------------------------------------------------------------------------------------

def table(text: str, name: str) -> ast.stmt:
    """The statement that gives a table its name."""
    for n in ast.parse(text).body:
        for t in n.targets if isinstance(n, ast.Assign) else [n.target] if isinstance(n, ast.AnnAssign) else []:
            if isinstance(t, ast.Name) and t.id == name:
                return n
    stop(f"there is no table {name}")


def entries(text: str, name: str) -> dict[str, ast.expr]:
    """What a table that is a dictionary says, by kind; one that is a tuple names kinds alone."""
    v = table(text, name).value
    if isinstance(v, ast.Dict):
        keys = [k.value for k in v.keys if isinstance(k, ast.Constant)]
        if len(keys) != len(v.keys) or len(set(keys)) < len(keys):
            stop(f"a key of {name} is no name of a kind, or stands twice")
        return dict(zip(keys, v.values, strict=True))
    return {c.value: c for c in v.elts if isinstance(c, ast.Constant)}


def comments(text: str, n: ast.stmt) -> list[tuple[int, int, str]]:
    """Each comment in a statement, and after it on its last line: its line, its column, its words."""
    return [(t.start[0], t.start[1], t.string.lstrip("# ").strip()) for t in tokenize.generate_tokens(io.StringIO(text).readline)
            if t.type == tokenize.COMMENT and n.lineno <= t.start[0] <= n.end_lineno]


def plain(text: str) -> str:
    """Words with no mark of where a line of a comment ends."""
    return re.sub(r"\s*\n\s*# |\s+", " ", text)


def lost(old: dict[str, str], new: str) -> list[str]:
    """The comments in and behind each table that is made anew, which stand in no new file."""
    return [words for p, ts in REPLACED.items() for t in ts for _, _, words in comments(old[p], table(old[p], t)) if words not in HEADINGS and plain(words) not in plain(new)]


def said_of(text: str, name: str) -> dict[str, list[str]]:
    """The comments of a table by the kind they stand over, or behind."""
    n, out, seen = table(text, name), {}, set()
    for line, _, words in comments(text, n):
        if line == n.lineno:                                  # of the whole table: its new line, or the field of the record, says it
            continue
        if words in HEADINGS:
            seen.add(words)
            continue
        behind = [k.value for k, v in zip(n.value.keys, n.value.values, strict=True) if k.lineno <= line <= v.end_lineno]
        kind = behind[-1] if behind else next((k.value for k in n.value.keys if k.lineno > line), None)
        if kind is None:
            stop(f"a comment of {name} stands by no kind: {words}")
        out.setdefault(kind, []).append(words)
    if name == "KINDS" and (gone := HEADINGS - seen):
        stop(f"a heading is not there any more: {', '.join(sorted(gone))}")
    return out


# ---- how a record is written ---------------------------------------------------------------------------------------------------------------------------

def one(n: ast.expr) -> str:
    """An expression on one line, as this code writes it."""
    if isinstance(n, ast.Constant) and isinstance(n.value, str):
        return json.dumps(n.value, ensure_ascii=False) if '"' not in n.value else repr(n.value) if "'" not in n.value else json.dumps(n.value, ensure_ascii=False)
    if isinstance(n, ast.Tuple):
        return f"({', '.join(map(one, n.elts))}{',' if len(n.elts) == 1 else ''})"
    if isinstance(n, ast.Starred):
        return f"*{one(n.value)}"
    if isinstance(n, ast.Call):
        return f"{one(n.func)}({', '.join((*map(one, n.args), *(f'{k.arg}={one(k.value)}' for k in n.keywords)))})"
    if isinstance(n, ast.Name | ast.Constant):
        return ast.unparse(n)
    return stop(f"an entry holds what this script cannot write: {ast.unparse(n)}")


def put(n: ast.expr, at: int, after: int = 1) -> str:
    """An expression that starts at a column and has so much behind it: on one line, or broken."""
    if at + len(s := one(n)) + after <= WIDE:
        return s
    pad = " " * at
    if isinstance(n, ast.Constant) and isinstance(n.value, str):
        room, parts, left = WIDE - at - after - 2, [], n.value
        while len(left) > room:
            cut = left.rfind(" ", 0, room) + 1 or room
            parts, left = [*parts, left[:cut]], left[cut:]
        return f"\n{pad}".join(one(ast.Constant(x)) for x in (*parts, left))
    if isinstance(n, ast.Tuple | ast.Call):
        name = one(n.func) if isinstance(n, ast.Call) else ""
        inner = at + len(name) + 1
        items = [(x, "") for x in (n.args if isinstance(n, ast.Call) else n.elts)] + [(k.value, f"{k.arg}=") for k in (n.keywords if isinstance(n, ast.Call) else ())]
        return f"{name}(" + f",\n{' ' * inner}".join(k + put(x, inner + len(k)) for x, k in items) + ")"
    return stop(f"an entry is too long to write: {s[:60]}")


def record(kind: str, fields: dict[str, ast.expr], words: list[str]) -> str:
    """One record: its comments, its question, and each field that is not as usual."""
    out = [f"    # {x}" for w in words for x in textwrap.wrap(w, WIDE - 6, break_long_words=False, break_on_hyphens=False)]
    rows, row = [], ""
    for f, v in fields.items():
        s = put(v, 8) if f == "text" else f"{f}={put(v, 8 + len(f) + 1)}"
        if f in ("text", "ask", "short", "head", "taken", "look", "warns", "left_out") or "\n" in s:          # a line of its own
            rows, row = [*rows, *([row] if row else []), s], ""
        elif row and 8 + len(row) + 2 + len(s) < WIDE:
            row += f", {s}"
        else:
            rows, row = [*rows, *([row] if row else [])], s
    rows += [row] if row else []
    return "\n".join([*out, f'    "{kind}": K(\n        ' + ",\n        ".join(rows) + "),"])


def name(x: str) -> ast.expr:
    return ast.Name(x)


def fields_of(old: dict[str, str]) -> dict[str, dict[str, ast.expr]]:
    """Each kind with all that the old tables say of it, by field of the record, in the record's order. What no field takes stops the move."""
    true, kinds = ast.Constant(True), entries(old[DOUBTS], "KINDS")
    got: dict[str, dict[str, ast.expr]] = {}
    for k, call in kinds.items():
        got[k] = dict(zip(("text", "changes", "adds"), call.args, strict=False)) | {x.arg: x.value for x in call.keywords}
        if len(call.args) > 3:
            stop(f"{k} gives more than three things by place")
    sizes = table(old[MONEY], "SIZES").value
    money = {c.value: key for key, of in zip(sizes.keys, sizes.values, strict=True) for c in of.elts}
    once, whole = entries(old[QUESTIONS], "ONCE"), entries(old[QUESTIONS], "WHOLE")
    left = {**{k: ("NONE_LEFT", v.elts[0], v.elts[2], v.elts[1]) for k, v in entries(old[NEEDS], "GONE").items()},
            **{k: ("EACH_ROOM", *v.elts) for k, v in entries(old[NEEDS], "SAID").items()}, **{k: ("", *v.elts) for k, v in entries(old[NEEDS], "OURS").items()}}
    for n in ast.parse(old[NEEDS]).body:                      # a row that was added below its table
        if isinstance(n, ast.AugAssign) and ast.unparse(n.target) == "OURS":
            left |= {k.value: ("", *v.elts) for k, v in zip(n.value.keys, n.value.values, strict=True)}

    def not_measured(of: str, what: ast.expr, where: ast.expr, why: ast.expr | None = None) -> ast.expr:
        here = {"PLAN": None, "SECTIONS": name("ON_SECTIONS")}.get(where.id, where) if isinstance(where, ast.Name) else where
        more = {"where": here, "why": why, "of": name(of) if of else None}
        return ast.Call(name("LeftOut"), [what], [ast.keyword(k, v) for k, v in more.items() if v is not None])
    more = {
        "ask": entries(old[QUESTIONS], "ASKED"), "look": entries(old[MONEY], "TEXT"), "money": money,
        "of_whole": dict.fromkeys(whole, name("STOREY")) | dict.fromkeys(once, name("HOUSE")), "same_as": entries(old[QUESTIONS], "SAME_FACT"), "each_part": dict.fromkeys(entries(old[QUESTIONS], "OF_EACH_PART"), true),
        "short": entries(old[CAUSES], "SHORT"), "head": entries(old[CAUSES], "HEAD"), "taken": entries(old[MONEY], "TAKEN"), "left_out": {k: not_measured(*v) for k, v in left.items()},
        "two_sizes": dict.fromkeys(entries(old[CAUSES], "SIZES"), true), "any_thing": dict.fromkeys(entries(old[LINES], "ANYTHING"), true), "only_more": dict.fromkeys(entries(old[LINES], "ONLY_MORE"), true),
        "too_large": dict.fromkeys(STILL_IN, true), "is_stair": dict.fromkeys(entries(old[DOUBTS], "SAYS_THE_STAIR"), true)}
    for f, of in more.items():
        if other := set(of) - set(kinds):
            stop(f"{f} is said of what is no kind: {', '.join(sorted(other))}")
        for k, v in of.items():
            got[k][f] = v
    return got


REPLACED = {DOUBTS: ("KINDS", "SAYS_THE_STAIR"), QUESTIONS: ("ASKED", "ONCE", "WHOLE", "SAME_FACT", "OF_EACH_PART"), CAUSES: ("SHORT", "STILL_IN", "HEAD", "SIZES"), MONEY: ("SIZES", "TEXT", "TAKEN"),
            LINES: ("ANYTHING", "ONLY_MORE"), NEEDS: ("GONE", "SAID", "OURS")}
COMMENTED = ((DOUBTS, "KINDS"), (QUESTIONS, "ASKED"), (CAUSES, "SHORT"), (CAUSES, "HEAD"), (MONEY, "SIZES"))             # the tables of more than a line: each comment in them goes with its kind
STILL_IN = ("doors_in", "windows_in")                         # `causes.py` takes their short words out of `SHORT`


# ---- the new files -------------------------------------------------------------------------------------------------------------------------------------

def between(text: str, first: str, last: str) -> str:
    """The lines of a file from the one that starts so up to the one that starts so, which is not in it."""
    lines = text.splitlines(keepends=True)
    a = next((n for n, x in enumerate(lines) if x.startswith(first)), None)
    b = next((n for n, x in enumerate(lines) if x.startswith(last) and a is not None and n > a), None)
    if a is None or b is None:
        stop(f"no lines from {first!r} to {last!r}")
    return "".join(lines[a:b])


def defined(text: str) -> list[str]:
    """The names that top-level statements give, in order."""
    out = []
    for n in ast.parse(text).body:
        out += [n.name] if isinstance(n, ast.ClassDef | ast.FunctionDef) else [x.id for t in (n.targets if isinstance(n, ast.Assign) else [n.target] if isinstance(n, ast.AnnAssign) else []) for x in ast.walk(t) if isinstance(x, ast.Name)]
    return out


def imports(module: str, names: list[str]) -> str:
    return f"from {module} import (\n" + "".join(f"    {x},\n" for x in sorted(names)) + ")\n"


def make(old: dict[str, str]) -> dict[str, str]:
    """Every file that the move changes or makes, by its path."""
    got = fields_of(old)
    of = {s: kinds.split(",") if "," in kinds else kinds.split() for s, (_, kinds) in SUBJECTS.items()}
    every = [k for kinds in of.values() for k in kinds]
    if twice := {k for k in every if every.count(k) > 1}:
        stop(f"a kind is of two subjects: {', '.join(sorted(twice))}")
    if missing := set(got) ^ set(every):
        stop(f"a kind is of no subject, or a subject names what is no kind: {', '.join(sorted(missing))}")
    words: dict[str, list[str]] = {}
    for path, t in COMMENTED:
        for k, x in said_of(old[path], t).items():
            words[k] = [*words.get(k, []), *x]
    items, kind_class = between(old[DOUBTS], "FLOOR, CEILING", "@dataclass(frozen=True)"), between(old[DOUBTS], "@dataclass(frozen=True)", "K = Kind")
    answer = between(old[QUESTIONS], "UNKNOWN = ", "ASKED:")
    new = {
        f"{PACKAGE}/items.py": '"""The lines of the list, as a doubt names them, and who can answer a question (design: architecture/design/quantities.md, "Doubts")."""\nfrom __future__ import annotations\n\n' + items.rstrip() + "\n",
        f"{PACKAGE}/answer.py": '"""What a question can be answered with, and what the code does with each answer (design: architecture/design/questions.md)."""\nfrom __future__ import annotations\n\nfrom dataclasses import dataclass\n\n' + answer.rstrip() + "\n",
        f"{PACKAGE}/record.py": RECORD_HEAD + kind_class.rstrip() + FIELDS + "\n"}
    homes = {**dict.fromkeys(defined(items), "items"), **dict.fromkeys(defined(answer), "answer"), **dict.fromkeys(("BIG", "MEDIUM", "SMALL", "HOUSE", "STOREY", "LeftOut", "EACH_ROOM", "NONE_LEFT", "ON_SECTIONS"), "record")}
    for s, (about, _) in SUBJECTS.items():
        body = "KINDS = {\n" + "\n".join(record(k, {f: got[k][f] for f in ORDER if f in got[k]}, words.get(k, [])) for k in of[s]) + "\n}\n"
        used = {n.id for n in ast.walk(ast.parse(body)) if isinstance(n, ast.Name)} - {"KINDS", "K"}
        head = ""
        for module in ("answer", "items", "record"):
            if here := [x for x in used if homes.get(x) == module]:
                used -= set(here)
                line = f"from bim.joblist.kinds.{module} import {', '.join(sorted(here))}\n"
                head += line if len(line) <= WIDE else imports(f"bim.joblist.kinds.{module}", here)
        head += "from bim.joblist.kinds.record import Kind as K\n"
        if used:
            stop(f"{s} uses a name that no file gives: {', '.join(sorted(used))}")
        new[f"{PACKAGE}/{s}.py"] = f'"""Kinds of doubt: {about}."""\nfrom __future__ import annotations\n\n{head}\n{body}'
    new[f"{PACKAGE}/__init__.py"] = INIT.format(imports("bim.joblist.kinds", list(SUBJECTS)), "".join(f"    {s},\n" for s in SUBJECTS))
    new["tests/test_one_kind_one_record.py"] = TEST
    new |= change(old, defined(items), defined(answer))
    if gone := lost(old, "\n".join(new.values())):
        stop(f"a comment would be lost: {gone[0]}")
    return new


ORDER = ("text", "changes", "adds", "named_on", "guess", "who", "one_fact", "warns", "ask", "look", "money", "of_whole", "same_as", "each_part", "short", "head", "taken", "left_out", "two_sizes", "any_thing",
         "only_more", "too_large", "is_stair")
INIT = '''"""Every kind of doubt, each in one record (design: architecture/design/questions.md). Of two that are worth the same money, the one that stands first
here is asked first: the subjects in this order, and in each its records in theirs."""
from __future__ import annotations

{}from bim.joblist.kinds.record import Kind

SUBJECTS = (
{})


def _joined() -> dict[str, Kind]:
    out: dict[str, Kind] = {{}}
    for of in SUBJECTS:
        if twice := out.keys() & of.KINDS.keys():
            raise ValueError(f"a kind of doubt has two records: {{', '.join(sorted(twice))}}")
        out |= of.KINDS
    return out


KINDS = _joined()

__all__ = ["KINDS", "SUBJECTS"]
'''


def change(old: dict[str, str], items: list[str], answer: list[str]) -> dict[str, str]:
    """The old files: each table made from the records in one line, under its old name."""
    new = dict(old)

    def swap(path: str, was: str, now: str) -> None:
        if new[path].count(was) != 1:
            stop(f"{path} does not hold once: {was[:60]!r}")
        new[path] = new[path].replace(was, now)

    def line(path: str, t: str, now: str) -> None:
        n, lines = table(new[path], t), new[path].splitlines(keepends=True)
        swap(path, "".join(lines[n.lineno - 1:n.end_lineno]), now + "\n")
    swap(DOUBTS, between(old[DOUBTS], "FLOOR, CEILING", "@dataclass(frozen=True)"), "")
    swap(DOUBTS, between(new[DOUBTS], "@dataclass(frozen=True)", "K = Kind"), "")
    swap(DOUBTS, "K = Kind\n", "")
    line(DOUBTS, "KINDS", "")
    line(DOUBTS, "SAYS_THE_STAIR", "SAYS_THE_STAIR = tuple(k for k, x in KINDS.items() if x.is_stair)")
    swap(DOUBTS, "from bim.bimmodel import Wall\n", "from bim.bimmodel import Wall\nfrom bim.joblist.kinds import KINDS\n" + imports("bim.joblist.kinds.items", items) + "from bim.joblist.kinds.record import Kind\n")
    swap(QUESTIONS, between(old[QUESTIONS], "UNKNOWN = ", "ASKED:"), "")
    line(QUESTIONS, "ASKED", "ASKED: dict[str, tuple[str, tuple[Choice, ...]]] = {k: x.ask for k, x in KINDS.items() if x.ask}")
    line(QUESTIONS, "ONCE", 'ONCE = tuple(k for k, x in KINDS.items() if x.of_whole == HOUSE)        # asked of the whole house')
    line(QUESTIONS, "WHOLE", "WHOLE = tuple(k for k, x in KINDS.items() if x.of_whole)                # or of a storey")
    line(QUESTIONS, "SAME_FACT", "SAME_FACT = {k: x.same_as for k, x in KINDS.items() if x.same_as}      # one question in other words, as a wall of the storey waits for a height or none does")
    line(QUESTIONS, "OF_EACH_PART", "OF_EACH_PART = tuple(k for k, x in KINDS.items() if x.each_part)")
    swap(QUESTIONS, "from bim.joblist.doubts import KINDS, US, Doubt\n", "from bim.joblist.doubts import KINDS, US, Doubt\n" + imports("bim.joblist.kinds.answer", answer) + "from bim.joblist.kinds.record import HOUSE\n")
    line(CAUSES, "SHORT", "SHORT = {k: x.short for k, x in KINDS.items()}                # each kind in few words, as a line says it. {0}, {1}: what the case adds, see `EACH`")
    line(CAUSES, "STILL_IN", "STILL_IN = tuple(x.short for x in KINDS.values() if x.too_large)")
    line(CAUSES, "HEAD", "HEAD = {k: x.head for k, x in KINDS.items() if x.head}")
    line(CAUSES, "SIZES", "SIZES = tuple(k for k, x in KINDS.items() if x.two_sizes)     # two places of one size are two sizes, never one")
    swap(MONEY, 'BIG, MEDIUM, SMALL = "big", "medium", "small"\n', "")
    line(MONEY, "SIZES", "SIZES = {size: tuple(k for k, x in KINDS.items() if x.money == size) for size in (BIG, MEDIUM, SMALL)}")
    line(MONEY, "TEXT", "TEXT = {k: x.look for k, x in KINDS.items() if x.look}")
    line(MONEY, "TAKEN", "TAKEN = {k: x.taken for k, x in KINDS.items() if x.taken}     # what stands in the draft where a question that moves no number is not asked, in plain words")
    swap(MONEY, "from bim.joblist.doubts import KINDS, Doubt, sizes\n", "from bim.joblist.doubts import KINDS, Doubt, sizes\nfrom bim.joblist.kinds.record import BIG, MEDIUM, SMALL\n")
    line(LINES, "ANYTHING", "ANYTHING = tuple(k for k, x in KINDS.items() if x.any_thing)")
    line(LINES, "ONLY_MORE", "ONLY_MORE = tuple(k for k, x in KINDS.items() if x.only_more)")
    needs(new, old, swap, line)
    return new


TEST = '"""A kind of doubt stands in one record, in `bim/joblist/kinds/`, and no other table names it (W1.560; design: architecture/design/questions.md)."""\n' + '''from __future__ import annotations

import ast
from collections import Counter
from pathlib import Path

import pytest

from bim.joblist.kinds import KINDS, SUBJECTS

ROOT = Path(__file__).resolve().parents[1]
# tables that may name kinds, each with its reason
MAY = {
    "bim/joblist/doubts.py: READER": "turns the words of a saved reading into kinds, the first that fits",
    "bim/joblist/held/holes.py: WORDS": "turns a printed word into a kind, the first that fits",
    "bim/joblist/answers/steps.py: OUTLINED": "hands over the function that measures the hole",
}


def tables(text: str) -> dict[str, set[str]]:
    """Each table at the top of a file that names two kinds or more. One alone may be a word that means something else, as "door" is a kind of opening too."""
    out = {}
    for n in ast.parse(text).body:
        if isinstance(n, ast.Assign | ast.AnnAssign | ast.AugAssign) and n.value:
            named = {c.value for c in ast.walk(n.value) if isinstance(c, ast.Constant) and isinstance(c.value, str) and c.value in KINDS}
            what = ast.unparse(n.targets[0] if isinstance(n, ast.Assign) else n.target)
            if len(named) > 1 and what != "__all__":
                out[what] = named
    return out


def test_no_other_table_names_a_kind():
    found = {f"{p.relative_to(ROOT).as_posix()}: {t}" for of in ("joblist", "draft", "run") for p in (ROOT / "bim" / of).rglob("*.py")
             if "kinds" not in p.parts for t in tables(p.read_text(encoding="utf-8"))}
    assert not found - MAY.keys(), "what is said of a kind goes into its record, in bim/joblist/kinds/"
    assert not MAY.keys() - found, "this one is gone: take it off the list"


def test_a_table_beside_the_records_is_seen():
    assert tables('NEW = {"door": 1, "way": 2}\\nOLD = ("door",)\\ndef f():\\n    return ("door", "way")\\n') == {"NEW": {"door", "way"}}


@pytest.mark.parametrize("of", SUBJECTS, ids=lambda x: x.__name__.rpartition(".")[2])
def test_no_kind_stands_twice_in_a_file(of):
    """Python takes the last of two and says nothing. Two in two files stop the import."""
    table, = (n.value for n in ast.parse(Path(of.__file__).read_text(encoding="utf-8")).body if isinstance(n, ast.Assign))
    assert not [k for k, n in Counter(k.value for k in table.keys).items() if n > 1]
'''


def resize() -> None:
    """The list of sizes takes the lines that its own test tells: what went out of the old files, and came into the new."""
    for _ in range(3):
        said = subprocess.run([sys.executable, "-m", "pytest", "-q", "tests/test_code_size.py"], cwd=ROOT, capture_output=True, text=True).stdout
        lines = dict.fromkeys(re.findall(r"^E +(?!assert)\S.*Write its line: (.+)$", said, re.MULTILINE))
        if not lines:
            break
        new = {x.partition(": ")[0]: x for x in (ROOT / SIZES).read_text(encoding="utf-8").splitlines()} | {x.partition(": ")[0]: x for x in lines}
        (ROOT / SIZES).write_text("\n".join(sorted(new.values())) + "\n", encoding="utf-8")


def needs(new: dict[str, str], old: dict[str, str], swap, line) -> None:
    swap(NEEDS, 'PLAN = "The floor plan."\n', "")
    swap(NEEDS, 'SECTIONS = "The section and elevation drawings."\n', "")
    swap(NEEDS, "from bim.joblist.held import Held, is_listed\n", "from bim.joblist.held import Held, is_listed\nfrom bim.joblist.kinds import KINDS\nfrom bim.joblist.kinds.record import EACH_ROOM, NONE_LEFT\n"
         "from bim.joblist.kinds.record import ON_PLAN as PLAN\nfrom bim.joblist.kinds.record import ON_SECTIONS as SECTIONS\n")
    line(NEEDS, "GONE", 'GONE = {k: (x.what, x.why, x.where) for k, kind in KINDS.items() if (x := kind.left_out) and x.of == NONE_LEFT}')
    line(NEEDS, "SAID", 'SAID = {k: (x.what, x.where) for k, kind in KINDS.items() if (x := kind.left_out) and x.of == EACH_ROOM}')
    added = next(n for n in ast.parse(new[NEEDS]).body if isinstance(n, ast.AugAssign) and ast.unparse(n.target) == "OURS")
    swap(NEEDS, "".join(new[NEEDS].splitlines(keepends=True)[added.lineno - 1:added.end_lineno]), "")
    line(NEEDS, "OURS", 'OURS = {k: (x.what, x.where) for k, kind in KINDS.items() if (x := kind.left_out) and not x.of}')


# ---- the command ---------------------------------------------------------------------------------------------------------------------------------------

DUMP = """
import json, sys
sys.path.insert(0, sys.argv[1])
from bim.draft import causes as c
from bim.joblist import doubts as d, lines as l, needs as n, questions as q
from bim.run import money as m
old = ("text", "changes", "adds", "named_on", "guess", "who", "one_fact", "warns")
plain = lambda x: {k: plain(v) for k, v in x.items()} if isinstance(x, dict) else [plain(v) for v in x] if isinstance(x, (list, tuple)) else sorted(map(str, x)) if isinstance(x, (set, frozenset)) else x if isinstance(x, (str, int, float, bool, type(None))) else repr(x)
print(json.dumps({"KINDS": {k: [plain(getattr(x, f)) for f in old] for k, x in d.KINDS.items()}, **{f"{m_.__name__}.{t}": plain(getattr(m_, t)) for m_, ts in (
    (d, "SAYS_THE_STAIR"), (q, "ASKED ONCE WHOLE SAME_FACT OF_EACH_PART THEN TOUCHES"), (c, "SHORT STILL_IN HEAD SIZES EACH LISTED"), (m, "SIZES SIZE TEXT TAKEN"), (l, "ANYTHING ONLY_MORE"), (n, "GONE SAID OURS")) for t in ts.split()},
    "asked in this order": list(m.RANK), "one fact, in this order": [k for k, x in d.KINDS.items() if x.one_fact]}))
"""
IN_ORDER = ("asked in this order", "one fact, in this order", "bim.draft.causes.STILL_IN")


def tables_at(root: Path) -> dict:
    return json.loads(subprocess.run([sys.executable, "-c", DUMP, str(root)], cwd=root, capture_output=True, text=True, check=True).stdout)


def check(commit: str) -> None:
    """Every table as it was, entry by entry, and in its order where that is used; and every comment of the old tables in a new file."""
    with tempfile.TemporaryDirectory() as at:
        tar = subprocess.run(["git", "archive", commit, "bim"], cwd=ROOT, capture_output=True, check=True).stdout
        subprocess.run(["tar", "-x", "-C", at], input=tar, check=True)
        was, now = tables_at(Path(at)), tables_at(ROOT)
        old = {p: (Path(at) / p).read_text(encoding="utf-8") for p in OLD}
    same = lambda a, b, t: a == b if t in IN_ORDER or not isinstance(a, list) else sorted(map(str, a)) == sorted(map(str, b))
    if bad := [t for t in was if not same(was[t], now.get(t), t)]:
        sys.exit(f"Not the same: {', '.join(bad)}")
    if gone := lost(old, "\n".join(p.read_text(encoding="utf-8") for p in (*(ROOT / PACKAGE).glob("*.py"), *(ROOT / p for p in OLD)))):
        sys.exit(f"A comment is lost: {gone[0]}")
    print(f"{len(was['KINDS'])} kinds; {len(was)} tables and orders as at {commit}; every comment there.")


def not_committed(paths: list[str]) -> str:
    return subprocess.run(["git", "status", "--porcelain", "--", *paths], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--of", default="HEAD")
    a = ap.parse_args()
    if a.check:
        return check(a.of)
    new = make({p: (ROOT / p).read_text(encoding="utf-8") for p in OLD})
    if said := not_committed([*new, PACKAGE, SIZES]):
        stop(f"these are not committed:\n{said}")
    for p, text in new.items():
        ast.parse(text)
    for p, text in new.items():
        (ROOT / p).parent.mkdir(parents=True, exist_ok=True)
        (ROOT / p).write_text(text, encoding="utf-8")
    resize()
    print(f"{len(new)} files written. Now: --check --of HEAD")


if __name__ == "__main__":
    main()
