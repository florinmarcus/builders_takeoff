"""The history of our measurements (W1.385): one row per scored version, house, floor, thing measured and reading, in git. Numbers only.

`evals/history.csv` is append only. `add` takes a scorer's file, whole versions at a time, and refuses it with every
reason it finds; `page` writes `architecture/results/trend.md` and a page a job beside it from the table. Which row may say what, and why:
architecture/design/evals.md, "The history of our measurements".

    python -m evals.history add FILE [FILE ...] [--private FILE]   # --private: where public houses' own rows go, outside git
    python -m evals.history page [--private FILE --to FOLDER]      # with both: every house, in a folder outside git
    python -m evals.history ids COMMIT HOUSE              # the id of each row, to name one that is wrong
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

from evals.run import HOLDOUT, JOB_RE

ROOT = Path(__file__).resolve().parents[1]
TABLE = Path(__file__).with_name("history.csv")
PAGES = ROOT / "architecture" / "results"                # trend.md, and trend/<job>.md

FIELDS = ["date", "made", "commit", "merged", "what", "blanks", "truth", "scorer", "base", "group", "house", "floor", "reading", "unit", "true",
          "over", "under", "missed", "silent_count", "silent", "net", "gross", "note", "houses", "replaces"]
OPTIONAL = ("houses", "replaces")                      # a scorer need not give them: the code writes `houses`
WHAT = {                                               # each thing measured, and its one unit: units are never added up
    "rooms, floor area": "m2", "the list, floor area": "m2", "inside walls, length": "m", "inside walls, area before openings": "m2", "inside walls, area less openings": "m2",
    "wall lining, area before openings": "m2", "wall lining, area less openings": "m2", "ceilings, area": "m2",
    "outside walls, length": "m", "outside walls, area before openings": "m2", "outside walls, area less openings": "m2",
    "inside doors": "no.", "outside doors": "no.", "windows": "no.", "windows, area": "m2", "stair openings, area": "m2"}
ALL = "all"                                            # the floors of a house that were measured, together
FLOORS = {"b": "Basement", "g": "Ground", "1": "First", "2": "Second", "3": "Third", "loft": "Loft", ALL: "All measured"}
KNOWN = ("F-002", "F-005", "F-007", "F-008", "F-009", "F-011", "F-012", "F-013", "B-002", "B-004")
PUBLIC = ("P-003", "P-009", "P-010", "P-011", "P-012", "P-014", "P-015", "P-017")    # a new one is added with its first score
GROUPS = ("known", "new", "tuned")                     # no sum over two of them: beside its parts it gives the true amounts away
WITH_TRUE = ("known",)                                 # a public house's true amount goes in no row: % only
STEP = 5                                               # public doors and windows in steps of 5%: in whole % one number alone fits
BLANKS = {"wrong": "", "left out": "blanks left out"}  # what the list left empty: counted as missed, or not counted at all
TOTAL, READINGS, SUMS = "total", ("r1", "r2"), ("worse", "other")
PART = "a floor stopped"
LOST = ("stopped", "crashed", "none given")           # none given: the list has no number of it at all
EMPTY = "none there"                                   # none of it on this floor in truth, so no share: what we hold there is all too much
NOTES = ("", *LOST, PART, EMPTY)
SEALED = "not scored"                                  # a row with this note and no number: our own measuring is sealed, no version is scored on it yet
LAST = 6                                               # versions shown; the table holds them all
AMOUNTS = ("over", "under", "missed")
SHAPE = {"made": r"\d{4}-\d\d-\d\dT\d\d:\d\d", "commit": r"[0-9a-f]{8,40}", "base": r"[0-9a-f]{8,40}(\+[0-9a-f]{8,40})?|none", "scorer": r"[0-9a-f]{12}", "truth": r"[0-9a-f]{64}",
         "merged": r"yes|no", "over": r"\d+(\.\d)?", "under": r"\d+(\.\d)?", "missed": r"\d+(\.\d)?",
         "silent": r"(\d+(\.\d)?)?", "silent_count": r"\d*", "net": r"-?\d+(\.\d)?", "gross": r"\d+(\.\d)?", "houses": r"([0-9a-f]{64})?", "replaces": r"([0-9a-f]{12})?"}
HALF = 0.05                                            # every number is rounded to 0.1
EPS = 1e-6


class Refused(ValueError):
    """The rows are not taken; the message says every reason."""


def version(r: dict) -> tuple:
    return tuple(r[k] for k in ("what", "blanks", "truth", "commit", "base", "scorer"))


def trend(r: dict) -> tuple:
    """Only what was measured the same way, against the same true amounts, stands on one line."""
    return r["what"], r["blanks"], r["truth"]


def row_id(r: dict) -> str:
    """What names a row, so that a later one can say it replaces it."""
    return hashlib.sha256("|".join(r[k] for k in FIELDS).encode()).hexdigest()[:12]


def live(rows: list[dict]) -> list[dict]:
    """The rows that count: a wrong one stays in the table, and the one that names it stands for it."""
    gone = {r["replaces"] for r in rows} - {""}
    return [r for r in rows if row_id(r) not in gone]


def _place(r: dict) -> tuple:
    return r["group"] if r["house"] == TOTAL else "", r["house"], r["floor"], r["reading"]


def _said(r: dict) -> str:
    return " ".join(str(r.get(k) or "?") for k in ("commit", "what", "group", "house", "floor", "reading"))


def _amounts(r: dict) -> list[float]:
    return [float(r[k]) for k in AMOUNTS]


def is_sealed(r: dict) -> bool:
    return r["note"] == SEALED


def is_public(r: dict) -> bool:
    """A public house's own row, which goes in the private file and never in git."""
    return r["house"] in PUBLIC


def is_stepped(r: dict) -> bool:
    return r["group"] in ("new", "tuned") and r["house"] == TOTAL and WHAT.get(r["what"]) == "no."


# ---------- one row ----------

def row_problems(r: dict, private: bool = False) -> list[str]:
    """`private`: a scorer's file, or the private one, where public houses have rows and shares are not yet in steps."""
    house, group, total = r["house"], r["group"], r["house"] == TOTAL
    if house in HOLDOUT:
        return [f"{house} is holdout: it is never in this table"]
    if not total and house not in KNOWN + PUBLIC:
        return [f"{house!r} is no house we score" + ("" if JOB_RE.match(house) or house.startswith("P-") else ", and no text goes in")]
    if is_public(r) and not private:
        return [f"{house} is a public house: in git by group only, its own rows go in the private file"]
    if is_sealed(r):
        return _sealed_problems(r)
    bare = r["note"] == EMPTY and group in WITH_TRUE and not total and r["floor"] != ALL
    out = [f"{k} {r[k]!r} is not in its form" for k, form in SHAPE.items() if not re.fullmatch(form, r[k]) and not (bare and k in ("net", "gross"))]
    try:
        date.fromisoformat(r["date"])
    except ValueError:
        out.append(f"date {r['date']!r} is no date")
    if r["what"] not in WHAT:
        return [*out, f"what {r['what']!r}: only {'; '.join(WHAT)}"]
    if r["blanks"] not in BLANKS:
        out.append(f"blanks {r['blanks']!r}: {' or '.join(BLANKS)}")
    if r["floor"] not in ((ALL,) if total else FLOORS):
        out.append(f"floor {r['floor']!r}: only {', '.join((ALL,) if total else FLOORS)} here")
    if r["note"] not in NOTES:
        out.append(f"note {r['note']!r}: only the fixed words {', '.join(n for n in NOTES if n)}, or nothing")
    if r["reading"] not in (SUMS if total else READINGS):
        out.append(f"reading {r['reading']!r}: {' or '.join(SUMS if total else READINGS)} here")
    if group not in (GROUPS if total else ("known",) if house in KNOWN else ("new", "tuned")):
        out.append(f"group {group!r} does not fit {house}")
    unit = WHAT[r["what"]] if group in WITH_TRUE else "%"
    if r["unit"] != unit or (r["true"] != "") != (unit != "%"):
        out.append(f"a known house, and known together, are in {unit} with their true amount" if unit != "%" else
                   "a public house's true amount goes nowhere in git: % only, and true left empty")
    elif bare:
        if any(r[k] and float(r[k]) for k in ("true", "under", "missed")) or r["net"] or r["gross"]:
            out.append(f"{EMPTY}: true, under and missed are 0, net and gross are left empty")
    elif unit != "%" and not (re.fullmatch(r"\d+(\.\d)?", r["true"]) and float(r["true"]) > 0):
        out.append(f"true {r['true']!r} is not in its form")
    counted = unit == "%" and WHAT[r["what"]] == "no."
    if counted and r["silent_count"]:
        out.append("a count of silent mistakes beside their share gives the number of doors or windows of a public house: leave it empty")
    if not counted and unit != "m" and (r["silent_count"] == "") != (r["silent"] == ""):      # a length of wall has no fair count
        out.append("silent and silent_count stand together, or are both empty: not counted")
    if r["houses"] and (group in WITH_TRUE or not total):
        out.append("houses is the hash behind a group of public houses, and of nothing else")
    if not private and group not in WITH_TRUE and not r["houses"]:
        out.append("a group of public houses names the hash of their own rows")
    if not private and is_stepped(r) and any(re.fullmatch(SHAPE["net"], r[k]) and float(r[k]) % STEP for k in (*AMOUNTS, "silent", "net", "gross")):
        out.append(f"doors and windows of public houses stand in steps of {STEP}%: finer ones give their number away")
    return out or [] if bare else out or _sum_problems(r, STEP / 2 if is_stepped(r) and not private else HALF)


def _sealed_problems(r: dict) -> list[str]:
    """It says only that a measuring is there: what, whose floor, the hash of the set, the day."""
    says = ("date", "what", "truth", "house", "floor", "note", "replaces")
    out = [f"{r['note']}, yet {k} is given" for k in FIELDS if k not in says and r[k]]
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", r["date"]) or not re.fullmatch(SHAPE["truth"], r["truth"]):
        out.append("date or truth is not in its form")
    if r["what"] not in WHAT or r["floor"] not in FLOORS or r["floor"] == ALL or r["house"] == TOTAL:
        out.append("one row for each thing measured, house and floor")
    return out


def _sum_problems(r: dict, half: float = HALF) -> list[str]:
    over, under, missed = _amounts(r)
    whole = 100.0 if r["unit"] == "%" else float(r["true"])
    out, spare = [], half + 3 * half * 100 / whole + EPS
    for k, ours in (("net", over - under - missed), ("gross", over + under + missed)):
        if abs(ours * 100 / whole - float(r[k])) > spare:
            out.append(f"over, under and missed give a {k} of {ours * 100 / whole:.1f}%, not {r[k]}%")
    lost = abs(missed - whole) <= HALF + EPS
    if lost and half == HALF and r["note"] not in LOST:             # in steps, nearly all looks like all
        out.append(f"all is missed: the note says {' or '.join(LOST)}")
    if not lost and r["note"] in LOST:
        out.append(f"{r['note']}, yet not all is missed: what stopped is 100% missed")
    return out


# ---------- a whole version ----------

def worse_other(rows: list[dict]) -> tuple[dict, dict]:
    """A house's two readings, the one with the larger gross first."""
    a, b = sorted(rows, key=lambda r: r["reading"])
    return (b, a) if sum(_amounts(b)) > sum(_amounts(a)) + EPS else (a, b)


def _parts(whole: dict, parts: list[dict], said: str, amounts: bool) -> list[str]:
    """Whether a sum row is the sum of its parts; the amounts only where they are true amounts, not shares."""
    out = []
    if whole["silent_count"] and all(r["silent_count"] for r in parts) and sum(int(r["silent_count"]) for r in parts) != int(whole["silent_count"]):
        out.append(f"{said}: silent_count is not the sum of its parts")
    for k in ("true", *AMOUNTS, "silent") if amounts else ():
        if whole[k] and all(r[k] for r in parts) and abs((ours := sum(float(r[k]) for r in parts)) - float(whole[k])) > HALF * (len(parts) + 1) + EPS:
            out.append(f"{said}: {k} {whole[k]} is not the sum of its parts, {ours:.1f}")
    return out


def _between(whole: dict, parts: list[dict], said: str) -> list[str]:
    """A share of the whole lies between the shares of its parts."""
    spare = HALF + (STEP / 2 if is_stepped(whole) else HALF) + EPS
    return [f"{said}: {k} does not lie between its parts" for k in AMOUNTS if not min(x := [float(r[k]) for r in parts]) - spare <= float(whole[k]) <= max(x) + spare]


def _house_problems(floors: dict[str, dict], said: str) -> list[str]:
    """One reading of one house: `all` beside its floors."""
    whole, parts = floors[ALL], [r for f, r in floors.items() if f != ALL]
    if not parts:
        return [f"{said} has no floor of its own"]
    out = _parts(whole, parts, said, whole["unit"] != "%")
    if whole["unit"] == "%":
        out += _between(whole, parts, said)
    lost = [r["note"] in LOST for r in parts]
    if (whole["note"] == PART) != (any(lost) and not all(lost)):
        out.append(f"{said}: its note does not fit the notes of its floors")
    return out


def _version_problems(rows: list[dict], private: bool = False) -> list[str]:
    by = {_place(r): r for r in rows}
    places = sorted({(r["house"], r["floor"]) for r in rows if r["house"] != TOTAL})
    houses = sorted({h for h, _ in places})
    out = ["a row stands twice"] if len(by) != len(rows) else []
    out += [f"{h} has no row for all its floors together" for h in houses if (h, ALL) not in places]
    out += [f"{h}, floor {f}, has no {x}: a house is read twice, and one that stopped is 100% missed, never left out"
            for h, f in places for x in READINGS if ("", h, f, x) not in by]
    if out:
        return out
    if any(len({by["", h, f, x]["group"] for g, f in places if g == h for x in READINGS}) > 1 for h in houses):
        return ["a house stands in two groups"]
    has, given = {by["", h, ALL, "r1"]["group"] for h in houses}, {g for g in GROUPS if any((g, TOTAL, ALL, x) in by for x in SUMS)}
    want = [g for g in GROUPS if g in has or (not private and g in given and g not in WITH_TRUE)]      # in git a public group stands without its houses
    out += [f"no {x} row for {g}" for g in want for x in SUMS if (g, TOTAL, ALL, x) not in by]
    out += [f"{g} has a total and no house" for g in GROUPS if g in given and g not in want]
    if out:
        return out
    out += [f"{g}: its two rows name two hashes of one set of houses" for g in want if len({by[g, TOTAL, ALL, x]["houses"] for x in SUMS}) > 1 and not private]
    for h in houses:
        for x in READINGS:
            out += _house_problems({f: by["", h, f, x] for g, f in places if g == h}, f"{h} {x}")
    pairs = {h: worse_other([by["", h, ALL, x] for x in READINGS]) for h in houses}
    for i, x in enumerate(SUMS):
        for g in (g for g in want if g in has):
            parts, whole = [p[i] for p in pairs.values() if p[i]["group"] == g], by[g, TOTAL, ALL, x]
            out += _parts(whole, parts, f"{g}, {x}", g in WITH_TRUE) + ([] if g in WITH_TRUE else _between(whole, parts, f"{g}, {x}"))
    return out


def problems(new: list[dict], old: list[dict] = (), private: bool = False) -> list[str]:
    """Every reason not to take these rows after those. `private`: public houses' own rows are among them."""
    out = [] if private else [f"{_said(r)}: {p}" for r in new for p in row_problems(r)]
    if out:
        return out
    now = {row_id(r): r for r in live(list(old))}
    at = {(version(r), _place(r)): i for i, r in now.items()}
    touched = {version(r) for r in new}
    for r in new:
        if r["replaces"]:
            was = now.pop(r["replaces"], None)
            if was is None:
                out.append(f"{_said(r)}: replaces {r['replaces']}, and no row that counts has that id")
                continue
            del at[version(was), _place(was)]
            touched.add(version(was))
        if (here := (version(r), _place(r))) in at:
            same = {k: r[k] for k in FIELDS} == {k: now[at[here]][k] for k in FIELDS}
            out.append(f"{_said(r)}: " + ("already in the table, or twice in the file" if same else f"would change an old row, and the table is append only. Is the old one wrong? Then say so: replaces {at[here]}"))
            continue
        now[row_id(r)], at[here] = r, row_id(r)
    if out:
        return out
    left = [r for r in now.values() if not is_sealed(r)]
    if len({(r["commit"], r["made"]) for r in left}) != len({r["commit"] for r in left}):
        out.append("one commit has two times it was made")
    versions: dict[tuple, list[dict]] = {}
    for r in left:
        versions.setdefault(version(r), []).append(r)
    first: dict[tuple, set] = {}
    for v, rows in versions.items():
        houses = {(r["group"] if r["house"] == TOTAL else r["house"], r["floor"]) for r in rows}
        want = first.setdefault(trend(rows[0]), houses)
        if v in touched:
            out += [f"{v[3]}, {v[0]}: {p}" for p in _version_problems(rows, private)]
        if houses != want and any(trend(rows[0]) == x[:3] for x in touched):
            out.append(f"{v[3]}, {v[0]}: other houses or floors than the versions before it on the same true amounts: {', '.join(f'{h} {f}' for h, f in sorted(houses ^ want))}")
    return out


# ---------- the table ----------

def parse(text: str, name: str) -> list[dict]:
    got = csv.DictReader(io.StringIO(text), strict=True)
    head = list(got.fieldnames or [])
    may = () if name == TABLE.name else OPTIONAL
    if len(set(head)) != len(head) or [k for k in FIELDS if k in head or k not in may] != head:
        gone, more = [k for k in FIELDS if k not in head and k not in may], [k for k in head if k not in FIELDS]
        raise Refused(f"{name}: " + ("; ".join(w for w in (gone and f"no column {', '.join(gone)}", more and f"{len(more)} columns that we do not know") if w)
                                     or "the columns are not in their order, or one stands twice"))
    rows = list(got)
    if bad := [i for i, r in enumerate(rows, 2) if None in r or None in r.values()]:
        raise Refused(f"{name}: line {bad[0]} has not {len(head)} values")
    return [{k: r.get(k, "") for k in FIELDS} for r in rows]


def read(path: Path = TABLE) -> list[dict]:
    return parse(path.read_text(encoding="utf-8"), path.name) if path.exists() else []


def on_main(root: Path = ROOT) -> str | None:
    """The table where this branch left main: "" when main had none, None when git cannot say."""
    def git(*a: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", *a], cwd=root, capture_output=True, text=True, encoding="utf-8")
    base = git("merge-base", "refs/remotes/origin/main", "HEAD")
    if base.returncode:
        return None
    got = git("show", f"{base.stdout.strip()}:evals/history.csv")
    return got.stdout if not got.returncode else ""


def only_added(now: str, before: str) -> bool:
    return now.startswith(before)


def _as_kept(r: dict) -> dict:
    """One decimal, and a commit by its first 8, so that one version is never two columns."""
    return r | {k: "+".join(x[:8] for x in r[k].split("+")) for k in ("commit", "base")} | {k: f"{float(r[k]) + 0.0:.1f}" for k in ("true", *AMOUNTS, "silent", "net", "gross") if r[k] != ""}


def _stepped(r: dict) -> dict:
    """What git may say of public doors and windows; their exact shares stand in the private file."""
    return r | {k: f"{STEP * round(float(r[k]) / STEP) + 0.0:.1f}" for k in (*AMOUNTS, "silent", "net", "gross") if r[k]} if is_stepped(r) else r


def houses_hash(rows: list[dict]) -> str:
    """Of the rows of one group's houses in one version, whatever their order."""
    return hashlib.sha256("\n".join(sorted(row_id(r) for r in rows)).encode()).hexdigest()


def _hashes(hidden: list[dict]) -> dict[tuple, str]:
    """By version and group."""
    got: dict[tuple, list[dict]] = {}
    for r in live(hidden):
        if not is_sealed(r):
            got.setdefault((version(r), r["group"]), []).append(r)
    return {k: houses_hash(x) for k, x in got.items()}


def read_private(table: list[dict], path: Path | None) -> list[dict]:
    """The public houses' own rows, only if they are the ones the table was made from."""
    if path is None:
        return []
    if path.resolve().is_relative_to(ROOT):
        raise Refused("the private file stands outside the repo")
    rows = parse(path.read_text(encoding="utf-8"), "the private file") if path.exists() else []
    mine = _hashes(rows)
    if bad := [r for r in live(table) if r["houses"] and mine.get((version(r), r["group"])) != r["houses"]]:
        raise Refused(f"{_said(bad[0])}: the private file has not the rows this was made from")
    return rows


def _append(path: Path, rows: list[dict]) -> None:
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=FIELDS, lineterminator="\n")
    if not path.exists():
        w.writeheader()
    w.writerows(rows)
    with open(path, "a", encoding="utf-8", newline="") as f:
        f.write(out.getvalue())


def add(files: list[Path], path: Path = TABLE, main: str | None = None, private: Path | None = None) -> int:
    """The scorer's file goes in whole or not at all. Public houses' own rows go to `private`, and the table gets their hash."""
    old = read(path)
    if path.exists() and main and not only_added(path.read_text(encoding="utf-8"), main):
        raise Refused(f"{path.name}: an old row was changed; put it back as it is on main")
    new = [r for f in files for r in parse(f.read_text(encoding="utf-8"), f.name)]
    bad = [f"{_said(r)}: {p}" for r in new for p in row_problems(r, private=True)] + [f"{_said(r)}: houses is written by the code" for r in new if r["houses"]]
    if bad or not new:
        raise Refused("\n".join(bad) or "no rows")
    new = [_as_kept(r) for r in new]
    public = private is not None or any(r["group"] in ("new", "tuned") or is_public(r) for r in new)
    if public and private is None:
        raise Refused("public houses are in it: name the private file their own rows go in, --private FILE, outside the repo")
    hidden = read_private(old, private)
    if public and (bad := problems(new, old + hidden, private=True)):
        raise Refused("\n".join(bad))
    mine = [r for r in new if is_public(r)]
    behind = _hashes(hidden + mine)
    new = [_stepped(r) | {"houses": behind.get((version(r), r["group"]), "") if r["house"] == TOTAL else ""} for r in new if not is_public(r)]
    if bad := problems(new, old):
        raise Refused("\n".join(bad))
    if mine:
        _append(private, mine)
    if new:
        _append(path, new)
    return len(new)


# ---------- the pages ----------

TOP = """# Trend: is what we measure getting closer?

> Where am I: [architecture](../ARCHITECTURE.md) → [evals](../design/evals.md#history) → **this page**, and one page a job below it. Written by `python -m evals.history page` from `evals/history.csv`, never by hand.
> What net and gross are: [what we measure](../design/evals-standard.md#what-we-measure).
"""
NOTES_BELOW = """- **Net / gross**, each as % of the true amount; the worse of two readings of the house, for all its floors. What stopped is 100% missed.
- **not measured**: we hold no measuring of our own to compare with. **not scored**: we do, and nobody scored that version. Never a blank, never a 0.
- **Versions** stand in the order their code was made; the last six are shown, the table holds all.
- **known**: houses we build on. **new**: public houses, first opened for the blind test. **tuned**: P-010 and P-017, two of them we have since tuned the reading of a scale on, from 637cc5d8 on.
  They stand apart at every version, so that each line holds the same houses throughout.
- **Public houses stand here by group only**, their doors and windows in steps of 5%; no row adds two groups up. [Why](../design/evals.md#public-houses).
- **Doors**: at 9fc0208e only the houses that change touches were read again, the rest are ad4fa53c's. The gain of "new" there is on the case the change was built for, so it proves nothing for another house.
- **Blanks**: what the list left empty counts as missed. A table that says "blanks left out" does not count it at all: the two are never one trend.
- **new is not unseen any more**: what went wrong on those houses was looked at, and some of it mended. A better number there is no proof for a house never opened; only the next blind test is. The rules for inside doors of 1dc25bdb were made on these same known, new and tuned houses.
- **Silent**: wrong by more than 5%, or missed, with no question asked; how many, and their share of the true amount.
- The first blind test ([its page](blind-test.md)) was counted another way, so it is not here."""


def _pair(r: dict | None) -> str:
    if r and r["note"] == EMPTY:
        return f"{EMPTY}, {r['over']} {r['unit']} too much"
    return "not scored" if r is None else f"{float(r['net']):+.1f} / {float(r['gross']):.1f}" + (f", {r['note']}" if r["note"] else "")


def _silent(r: dict) -> str:
    if r["silent"] == "":
        return "not counted"
    share = float(r["silent"]) * (1 if r["unit"] == "%" else 100 / float(r["true"]))
    return (f"{r['silent_count']} ({share:.1f}%)" if r["silent_count"] else f"{share:.1f}%")


def _versions(rows: list[dict]) -> list[dict]:
    """The scored versions of one trend, by the time their code was made, each with what differs from the one before."""
    out: dict[tuple, dict] = {}
    for r in rows:
        v = out.setdefault(version(r), {"by": {}} | {k: r[k] for k in ("commit", "made", "base", "scorer", "date", "merged")})
        v["by"][_place(r)] = r
    vs = sorted(out.values(), key=lambda v: v["made"])        # a sort that keeps the order of two scorings of one commit
    for v in vs:
        v["sets"] = {h: r["group"] for (_, h, *_), r in v["by"].items() if h != TOTAL}
        v["fixed"] = sum(bool(r["replaces"]) for r in v["by"].values())
    for was, v in zip([None, *vs], vs):
        v["marks"] = [] if was is None else [w for w, k in (("other AI readings than the version before it", "base"), ("another scorer", "scorer"),
                                                            ("other houses in new and in tuned", "sets")) if v[k] != was[k]]
    return vs


def _worse(v: dict, house: str, floor: str) -> dict | None:
    """The floor in the reading that is the worse one for the whole house, so that floors and house tell one story."""
    if ("", house, ALL, "r1") not in v["by"]:
        return None
    return v["by"].get(("", house, floor, worse_other([v["by"]["", house, ALL, x] for x in READINGS])[0]["reading"]))


def _trends(rows: list[dict]) -> list[tuple[str, str, list[dict]]]:
    """What was measured, and whether blanks were left out; against which true amounts; its versions: in the order of `WHAT`, the newest true amounts first."""
    got: dict[tuple, list[dict]] = {}
    for r in rows:
        got.setdefault(trend(r), []).append(r)
    return [(_titled(w, says), truth, _versions(part)) for w in WHAT for blanks, says in BLANKS.items()
            for (x, b, truth), part in reversed(got.items()) if (x, b) == (w, blanks)]


def _titled(what: str, says: str) -> str:
    return f"{what}, {says}" if says else what


def _shown(vs: list[dict]) -> list[str]:
    made = {v["commit"]: v["made"] for v in vs}
    return sorted(made, key=lambda c: made[c])[-LAST:]


def _cells(vs: list[dict], commits: list[str], house: str, floor: str) -> list[str]:
    """One cell a commit. A commit scored more than once shows each scoring, none hidden."""
    return [" and ".join(_pair(_worse(v, house, floor)) for v in vs if v["commit"] == c) or _pair(None) for c in commits]


def _table(head: list[str], rows: list[list[str]]) -> list[str]:
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head), *("| " + " | ".join(x) + " |" for x in rows)]


def _line(title: str, commits: list[str], lines: list[list[float]], colours: str) -> list[str]:
    top = int(max(max(x) for x in lines) // 5 + 1) * 5
    return ["```mermaid", f'%%{{init: {{"themeVariables": {{"xyChart": {{"plotColorPalette": "{colours}"}}}}}}}}%%', "xychart-beta", f'    title "{title}"',
            "    x-axis [" + ", ".join(f'"{c}"' for c in commits) + "]", f'    y-axis "gross, %" 0 --> {top}', *(f"    line {x}" for x in lines), "```"]


def _marks(trends: list[tuple[str, str, list[dict]]], commits: list[str]) -> list[str]:
    said = [f"- {v['commit']}, {w}: {'; '.join(v['marks'])}. Part of the move may be that." for w, _, vs in trends for v in vs if v["marks"] and v["commit"] in commits]
    said += [f"- {v['commit']}, {w}: {v['fixed']} row(s) were wrong and are put right. The table keeps the old ones too." for w, _, vs in trends for v in vs if v["fixed"] and v["commit"] in commits]
    return [*said, ""] if said else []


def _name(what: str) -> str:
    return f"{what[0].upper()}{what[1:]}"


def _head(commit: str, merged: str) -> str:
    return commit if merged == "yes" else f"{commit} (not in main then)"


def job_page(house: str, rows: list[dict]) -> str:
    """One job: a row for each thing measured and floor, a column for each version."""
    sealed = {(r["what"], r["floor"]) for r in rows if is_sealed(r) and r["house"] == house}
    rows = [r for r in rows if not is_sealed(r)]
    trends = [t for t in _trends(rows) if any(house in v["sets"] for v in t[2])]
    commits, known = _shown([v for *_, vs in trends for v in vs]), house in KNOWN
    floors = [f for f in FLOORS if f in {x for _, x in sealed} or f != ALL and any(("", house, f, "r1") in v["by"] for *_, vs in trends for v in vs)]
    out = [f"# {house}: what we measured, version by version", "", f"> Where am I: [the trend](../trend.md) → **{house}**. Written by `python -m evals.history page`, never by hand.",
           "> Each cell: net / gross, % of the true amount, the worse of two readings. [How to read it](../trend.md#how-to-read-it)."
           + ("" if known else " A public house: shares only, its true amounts stay out of git."), ""]
    if trends and trends[0][0] == next(iter(WHAT)):
        what, _, vs = trends[0]
        dots = [(v["commit"], float(_worse(v, house, ALL)["gross"])) for v in vs if v["commit"] in commits]
        if len(dots) > 1:
            out += [*_line(f"{_name(what)}: gross, % of the true amount", [c for c, _ in dots], [[x for _, x in dots]], "#1f6fb4"), ""]
    body = []
    there = {w for w, *_ in trends}
    for what, unit in ((x, u) for w, u in WHAT.items() for says in BLANKS.values() if (x := _titled(w, says)) == w or x in there):
        mine = [(truth, vs) for w, truth, vs in trends if w == what]
        def missing(name: str, here: list[str]) -> list[list[str]]:
            """The floors with no number, those that miss it for one reason on one row."""
            by = {says: [f for f in floors if f not in here and ((what, f) in sealed) == yes] for says, yes in ((SEALED, True), ("not measured", False))}
            return [[name, "every floor" if on == floors else ", ".join(FLOORS[f] for f in on), *(["-"] if known else []), *[says] * len(commits)] for says, on in by.items() if on]

        if not mine:
            body += missing(_name(what), [])
        for truth, vs in mine:
            here = [f for f in FLOORS if any(("", house, f, "r1") in v["by"] for v in vs)]
            name = _name(what) + (f", against {truth[:8]}" if len(mine) > 1 else "")
            for f in [*(f for f in here if f != ALL), *([ALL] if len(here) > 2 else [])]:
                true = next(f"{v['by']['', house, f, 'r1']['true']} {unit}" for v in reversed(vs) if ("", house, f, "r1") in v["by"])
                body.append([name, FLOORS[f], *([true] if known else []), *(f"**{c}**" if f == ALL else c for c in _cells(vs, commits, house, f))])
            body += missing(name, here)
    in_main = {v["commit"]: v["merged"] for *_, vs in trends for v in vs}
    head = ["What", "Floor", *(["True"] if known else []), *(_head(c, in_main[c]) for c in commits)]
    return "\n".join([*out, *_table(head, body), "", *_marks(trends, commits)]).rstrip("\n") + "\n"


def _across(rows: list[dict], houses: list[str]) -> list[str]:
    """Each thing measured, job beside job."""
    sealed = {(r["what"], r["house"]) for r in rows if is_sealed(r)}
    out, trends = [], _trends([r for r in rows if not is_sealed(r)])
    was = {r["commit"]: r["merged"] for r in rows if not is_sealed(r)}
    for what, truth, vs in trends:
        commits, twice = _shown(vs), sum(w == what for w, *_ in trends) > 1
        out += [f"### {_name(what)}" + (f", against the true amounts {truth[:8]}" if twice else ""), ""]
        if twice:
            out += ["Measured against more than one set of true amounts: each stands apart, never on one line with the other.", ""]
        out += [*_table(["Job", "Floors measured", *(_head(c, was[c]) for c in commits)],
                        [[f"[{h}](trend/{h}.md)", ", ".join(FLOORS[f].lower() for f in FLOORS if f != ALL and any(("", h, f, "r1") in v["by"] for v in vs)), *_cells(vs, commits, h, ALL)]
                         if any(h in v["sets"] for v in vs) else [f"[{h}](trend/{h}.md)", *(["none yet scored", *["not scored"] * len(commits)] if (what, h) in sealed else ["none", *["not measured"] * len(commits)])] for h in houses]), "", *_marks([(what, truth, vs)], commits)]
    left = [w for w in WHAT if all(x not in (w, _titled(w, BLANKS["left out"])) for x, *_ in trends)]
    kept, none = [f"{_name(w)} ({', '.join(on)})" for w in left if (on := [h for h in houses if (w, h) in sealed])], [_name(w) for w in left if all(w != x for x, _ in sealed)]
    out += [f"**Measured by us, not scored yet**: {'; '.join(kept)}.", ""] if kept else []
    return out + ([f"**Not measured on any job yet**: {'; '.join(none)}.", ""] if none else [])


def _groups(what: str, truth: str, vs: list[dict]) -> list[str]:
    start = max((i for i, v in enumerate(vs) if "other houses in new and in tuned" in v["marks"]), default=0)
    out, last = [f"### {_name(what)}, against the true amounts {truth[:8]}", ""], vs[max(start, len(vs) - LAST):]
    has = [g for g in GROUPS if any((g, TOTAL, ALL, "worse") in v["by"] for v in vs)]
    if len(last) > 1 and {"known", "new"} <= set(has):
        out += [*_line("Gross, % of the true amount: blue known, orange new", [v["commit"] for v in last],
                       [[float(v["by"][g, TOTAL, ALL, "worse"]["gross"]) for v in last] for g in ("known", "new")], "#1f6fb4, #d9680f"), ""]
    if start:
        out += [f"The lines start at {vs[start]['commit']}: before it, new held other houses.", ""]
    body = []
    for v in vs[-LAST:]:
        t = {g: v["by"].get((g, TOTAL, ALL, "worse")) for g in has}
        body.append([v["commit"], v["date"], v["merged"], "its own" if v["base"] == v["commit"] else "not said" if v["base"] == "none" else f"of {v['base']}", *(_pair(t[g]) for g in has), *(_silent(t[g]) if t[g] else _pair(None) for g in has)])
    out += [*_table(["Version", "Scored", "In main then", "AI readings", *(_name(g) for g in has), *(f"Silent, {g}" for g in has)], body), ""]
    fresh = [abs(float(v["by"][g, TOTAL, ALL, "worse"]["gross"]) - float(v["by"][g, TOTAL, ALL, "other"]["gross"])) for v in vs if v["base"] == v["commit"] for g in has[:1] if (g, TOTAL, ALL, "worse") in v["by"]]
    if fresh:
        out += [f"The same code read twice differs by up to {max(fresh):.1f}% of the true amount of the {has[0]} houses. A smaller move between two versions with their own readings is no trend.", ""]
    return out


def pages(rows: list[dict]) -> dict[str, str]:
    """Every page the rows give, by its path under `architecture/results/`: with the private rows among them, every house."""
    rows = live(rows)
    houses = sorted({r["house"] for r in rows} - {TOTAL})
    out = [TOP, "## Job by job", "", "Each job's page has every floor and everything measured there.", "", " · ".join(f"[{h}](trend/{h}.md)" for h in houses), "",
           "## Thing by thing, across the jobs", "", "Each cell: net / gross, %, all the floors measured in that job together.", "", *_across(rows, houses),
           "## Groups of jobs, last", ""]
    for t in _trends([r for r in rows if not is_sealed(r)]):
        out += _groups(*t)
    return {"trend.md": "\n".join([*out, "## How to read it", "", NOTES_BELOW]) + "\n"} | {f"trend/{h}.md": job_page(h, rows) for h in houses}


def write(rows: list[dict], to: Path = PAGES) -> list[str]:
    got = pages(rows)
    (to / "trend").mkdir(parents=True, exist_ok=True)
    for name, text in got.items():
        (to / name).write_text(text, encoding="utf-8")
    return sorted(got)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="The history of our measurements: evals/history.csv and its trend page.")
    sub = ap.add_subparsers(dest="do", required=True)
    put = sub.add_parser("add", help="append whole scored versions from a scorer's csv")
    put.add_argument("files", nargs="+", type=Path)
    put.add_argument("--private", type=Path, help="the file outside git that keeps public houses' own rows")
    show = sub.add_parser("page", help="write architecture/results/trend.md and its page a job from the table")
    show.add_argument("--private", type=Path, help="public houses' own rows: with --to, a page for every house")
    show.add_argument("--to", type=Path, default=PAGES, help="another folder; outside the repo when --private is given")
    ids = sub.add_parser("ids", help="the id of each row of one version and house, to name a wrong one in `replaces`")
    ids.add_argument("commit")
    ids.add_argument("house")
    a = ap.parse_args(argv)
    try:
        if a.do == "add":
            print(f"{add(a.files, main=on_main(), private=a.private)} rows added to evals/history.csv. Now: python -m evals.history page")
        elif a.do == "ids":
            for r in live(read()):
                if r["commit"] == a.commit[:8] and r["house"] == a.house:
                    print(row_id(r), ",".join(r[k] for k in ("what", "group", "floor", "reading", "unit", "over", "under", "missed", "net", "gross")))
        else:
            if a.private and a.to.resolve().is_relative_to(ROOT):
                raise Refused("pages of public houses go outside the repo: --to FOLDER")
            print(f"{len(write(read() + read_private(read(), a.private), a.to))} pages written: trend.md and trend/ in {a.to}")
    except Refused as e:
        print(f"REFUSED, nothing done:\n{e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
