"""Review file v0: load, check, compare versions (W1.7, ADR 0004). Plain code, no model.

See architecture/design/review-file.md. Every check returns a list of problems in plain English; empty means ok.
"""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any

from .schema import schema_problems

SCHEMA_PATH = Path(__file__).with_name("review.schema.v0.json")
SCHEMA = json.loads(SCHEMA_PATH.read_text())

# The 15 fixed sections, in build order (ADR 0004, decision 4).
SECTIONS: list[tuple[str, str]] = [
    ("preliminaries", "Preliminaries"),
    ("demolition_openings", "Demolition and openings"),
    ("groundworks_drainage", "Groundworks and drainage"),
    ("ground_floor", "Ground floor"),
    ("external_walls", "External walls"),
    ("frame_upper_floors", "Frame and upper floors"),
    ("roof", "Roof"),
    ("windows_doors", "Windows and doors"),
    ("internal_walls_stairs", "Internal walls and stairs"),
    ("insulation", "Insulation"),
    ("services", "Services"),
    ("finishes", "Finishes"),
    ("fittings", "Fittings"),
    ("external_works", "External works"),
    ("provisional_exclusions", "Provisional sums, exclusions and assumptions"),
]
SECTION_IDS = [s for s, _ in SECTIONS]
DIMENSIONS = ["drawings", "dimensions", "specification", "consistency"]
UNITS = SCHEMA["$defs"]["unit"]["enum"]
BASES = SCHEMA["$defs"]["line"]["properties"]["source"]["properties"]["basis"]["enum"]
CHANGE_FIELDS = SCHEMA["$defs"]["change"]["properties"]["field"]["enum"]
NO_DRAWING_BASES = {"provisional", "builder"}            # no drawing needed: a provisional sum, the builder's word
NO_SCALE = {"no_scale", "do_not_scale"}                 # never measure by scale from these (ADR 0005, section 5)
TOP_MAY_DIFFER = {"version", "saved_at", "made_by"}      # the only top-level values a new version may change
FILE_RE = re.compile(r"^review\.v(\d+)\.json$")


class ReviewError(Exception):
    """A review file or folder failed its checks."""

    def __init__(self, problems: list[str]):
        super().__init__("\n".join(problems))
        self.problems = problems


# ---------------------------------------------------------------- effective values (after builder changes)

def line_value(line: dict, field: str) -> Any:
    """Step 1's value of a line field, before any change."""
    if field in ("how_measured", "basis"):
        return line["source"][field]
    if field == "removed":
        return False
    return line[field]


def effective_line(line: dict) -> dict:
    """The line as it stands after all builder changes, with 'removed' set."""
    out = copy.deepcopy(line)
    out["removed"] = False
    for ch in line["changes"]:
        if ch["field"] in ("how_measured", "basis"):
            out["source"][ch["field"]] = ch["now"]
        else:
            out[ch["field"]] = ch["now"]
    return out


def _value_problem(field: str, value: Any) -> str | None:
    if field == "quantity" and (isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0):
        return "quantity must be a number, 0 or more"
    if field == "unit" and value not in UNITS:
        return f"unit must be one of {', '.join(UNITS)}"
    if field in ("description", "how_measured") and not (isinstance(value, str) and value.strip()):
        return f"{field} must be some text"
    if field == "basis" and value not in BASES:
        return f"basis must be one of {', '.join(BASES)}"
    if field == "removed" and not isinstance(value, bool):
        return "removed must be true or false"
    return None


# ---------------------------------------------------------------- one file

def validate(doc: Any) -> list[str]:
    """Schema (takeoff/schema.py), then the rules the schema cannot say (architecture/design/review-file.md)."""
    errors = schema_problems(doc, SCHEMA)
    if errors:
        return errors

    problems: list[str] = []
    v = doc["version"]
    if (doc["made_by"] == "step1") != (v == 1):
        problems.append("version 1 is made by step1, later versions by step2")

    drawings = {d["id"]: d for d in doc["header"]["drawings"]}
    if len(drawings) != len(doc["header"]["drawings"]):
        problems.append("header: drawing ids must be unique")

    ids = [s["id"] for s in doc["sections"]]
    if ids != SECTION_IDS:
        problems.append("sections must be the 15 fixed sections, in build order: " + ", ".join(SECTION_IDS))

    questions = doc["questions"]
    q_ids = [q["id"] for q in questions]
    if len(set(q_ids)) != len(q_ids):
        problems.append("questions: ids must be unique")
    q_lines = {q.get("line_ref") for q in questions}
    q_sections = {q["section"] for q in questions}

    refs: dict[str, str] = {}
    for n, sec in enumerate(doc["sections"], start=1):
        where = f"section {n} ({sec['id']})"
        if sec["status"] == "applies" and not sec["lines"] and sec["id"] not in q_sections:
            problems.append(f"{where}: applies but has no lines; add a question saying what is missing")
        for note in sec["notes"]:
            if note["added_in_version"] > v:
                problems.append(f"{where}: a note is from version {note['added_in_version']}, after this file")
        for line in sec["lines"]:
            problems += _line_problems(line, n, sec["id"], v, drawings, q_lines, refs)

    for q in questions:
        if q["section"] not in SECTION_IDS:
            problems.append(f"{q['id']}: unknown section {q['section']!r}")
        if "line_ref" in q and q["line_ref"] not in refs:
            problems.append(f"{q['id']}: line {q['line_ref']} does not exist")
        elif "line_ref" in q and refs[q["line_ref"]] != q["section"]:
            problems.append(f"{q['id']}: line {q['line_ref']} is not in section {q['section']}")
        if q["asked_in_version"] > v:
            problems.append(f"{q['id']}: asked in version {q['asked_in_version']}, after this file")
        for a in q["answers"]:
            if a["version"] > v or a["version"] < q["asked_in_version"]:
                problems.append(f"{q['id']}: answer version {a['version']} is out of range")
    return problems


def _line_problems(line: dict, n: int, sec_id: str, v: int, drawings: dict, q_lines: set,
                   refs: dict[str, str]) -> list[str]:
    ref = line["ref"]
    where = f"line {ref}"
    out: list[str] = []
    if ref in refs:
        out.append(f"{where}: ref used twice")
    refs[ref] = sec_id
    if ref.split(".")[0] != str(n):
        out.append(f"{where}: ref must start with its section number {n}")

    src = line["source"]
    basis = src["basis"]
    if basis not in NO_DRAWING_BASES:
        if src.get("drawing") not in drawings or "page" not in src:
            out.append(f"{where}: needs a drawing from the header and a page (basis {basis})")
    elif "drawing" in src and src["drawing"] not in drawings:
        out.append(f"{where}: drawing {src['drawing']} is not in the header")
    drawing = drawings.get(src.get("drawing"))
    if drawing and "page" in src and src["page"] > drawing["pages"]:
        out.append(f"{where}: page {src['page']} is not in {src['drawing']}, which has {drawing['pages']} page(s)")
    for k, extra in enumerate(src.get("also", []), start=1):
        other = drawings.get(extra["drawing"])
        if other is None:
            out.append(f"{where}: also source {k}: drawing {extra['drawing']} is not in the header")
        elif extra["page"] > other["pages"]:
            out.append(f"{where}: also source {k}: page {extra['page']} is not in {extra['drawing']}, "
                       f"which has {other['pages']} page(s)")
    if "also" in src and "drawing" not in src:
        out.append(f"{where}: also sources need a main drawing and page first")
    if basis == "scaled" and drawing and drawing["scale_check"]["status"] in NO_SCALE:
        out.append(f"{where}: scaled from {src['drawing']}, which is marked "
                   f"{drawing['scale_check']['status'].replace('_', ' ')}; use basis assumed with a question")
    if basis == "assumed" and ref not in q_lines:
        out.append(f"{where}: a guess (basis assumed) needs a question on this line")
    if (basis == "scaled" and drawing and drawing["scale_check"]["status"] == "not_checked"
            and ref not in q_lines):
        out.append(f"{where}: scaled from {src['drawing']}, whose scale is not checked; needs a question")

    if line["origin"] == "step1" and line["added_in_version"] != 1:
        out.append(f"{where}: step 1 lines are added in version 1")
    if line["origin"] == "builder" and not 2 <= line["added_in_version"] <= v:
        out.append(f"{where}: builder lines are added in version 2 or later, up to this file's version")
    if basis == "builder" and line["origin"] != "builder":
        out.append(f"{where}: basis builder is only for lines the builder added")

    current = {f: line_value(line, f) for f in CHANGE_FIELDS}
    last = line["added_in_version"]
    for ch in line["changes"]:
        f = ch["field"]
        if ch["version"] < last or ch["version"] > v:
            out.append(f"{where}: change to {f} has version {ch['version']}, out of order or after this file")
        last = max(last, ch["version"])
        if ch["was"] != current[f]:
            out.append(f"{where}: change to {f} says was {ch['was']!r}, but it was {current[f]!r}")
        if (p := _value_problem(f, ch["now"])):
            out.append(f"{where}: change to {f}: {p}")
        current[f] = ch["now"]
    return out


# ---------------------------------------------------------------- two versions

def compare_versions(old: dict, new: dict) -> list[str]:
    """Version N+1 keeps every value of version N and only adds to the end of lists (ADR 0004, decision 7)."""
    problems = [f"old v{old.get('version')}: {p}" for p in validate(old)]
    problems += [f"new v{new.get('version')}: {p}" for p in validate(new)]
    if problems:
        return problems
    n = new["version"]
    if n != old["version"] + 1:
        problems.append(f"new version must be {old['version'] + 1}, not {n}")
    if new["header"]["job"]["id"] != old["header"]["job"]["id"]:
        problems.append("the job is not the same")
    for key in old:
        if key not in TOP_MAY_DIFFER:
            problems += _kept(old[key], new[key], key, n)
    return problems


# Lists that may grow, and the field each new item must carry with the new version number.
_GROWS = {"lines": "added_in_version", "changes": "version", "notes": "added_in_version",
          "questions": "asked_in_version", "answers": "version"}


def _kept(old: Any, new: Any, path: str, n: int) -> list[str]:
    if isinstance(old, dict):
        if not isinstance(new, dict) or set(old) != set(new):
            return [f"{path}: fields changed (was {sorted(old)}, now {sorted(new) if isinstance(new, dict) else new!r})"]
        out: list[str] = []
        for k in old:
            out += _kept(old[k], new[k], f"{path}/{k}", n)
        return out
    if isinstance(old, list):
        if not isinstance(new, list) or len(new) < len(old):
            return [f"{path}: items were removed"]
        out = []
        for i, item in enumerate(old):
            out += _kept(item, new[i], f"{path}/{i}", n)
        added = new[len(old):]
        name = path.rsplit("/", 1)[-1]
        if added and name not in _GROWS:
            out.append(f"{path}: items may not be added here")
        for i, item in enumerate(added, start=len(old)):
            if name in _GROWS and item.get(_GROWS[name]) != n:
                out.append(f"{path}/{i}: a new item must have {_GROWS[name]} = {n}")
            if name == "lines" and item.get("origin") != "builder":
                out.append(f"{path}/{i}: a new line in step 2 must have origin builder")
        return out
    if old != new or type(old) is not type(new):
        return [f"{path}: was {old!r}, now {new!r}; earlier values never change, add a builder change instead"]
    return []


# ---------------------------------------------------------------- a job folder

def load(path: Path | str) -> dict:
    return json.loads(Path(path).read_text())


def versions(folder: Path | str) -> dict[int, Path]:
    found = {}
    for p in Path(folder).iterdir():
        if (m := FILE_RE.match(p.name)):
            found[int(m.group(1))] = p
    return dict(sorted(found.items()))


def check_folder(folder: Path | str) -> list[str]:
    """All versions 1..N there, each valid, each one append-only on the one before."""
    found = versions(folder)
    if not found:
        return [f"{folder}: no review.vN.json files"]
    if list(found) != list(range(1, len(found) + 1)):
        return [f"{folder}: versions must run 1..N with no gaps, found {list(found)}"]
    docs = {}
    problems: list[str] = []
    for num, p in found.items():
        try:
            docs[num] = load(p)
        except json.JSONDecodeError as e:
            problems.append(f"{p.name}: not valid JSON ({e})")
    if problems:
        return problems
    for num, doc in docs.items():
        if doc.get("version") != num:
            problems.append(f"review.v{num}.json: says version {doc.get('version')}")
        problems += [f"review.v{num}.json: {p}" for p in validate(doc)]
    if problems:
        return problems
    for num in list(docs)[1:]:
        problems += [f"v{num - 1} -> v{num}: {p}" for p in compare_versions(docs[num - 1], docs[num])]
    return problems


def latest(folder: Path | str) -> dict:
    """The latest version, after the whole folder passes its checks."""
    if (problems := check_folder(folder)):
        raise ReviewError(problems)
    found = versions(folder)
    return load(found[max(found)])
