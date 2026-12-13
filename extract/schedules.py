"""Stage 2 of the house route: schedule rows and tags, read by code (ADR 0057, N2 and N8). Plain code, no model.

Contract: architecture/design/dictionary/stages/2-schedules.md. Code builds every schedule row from the scan's
transcripts; Claude only sets each schedule's kind and each row's `used_by` (stage 2 key set). This module never
decides a kind: a table headed "Door No." may hold windows.

- Structured tables first (the transcript's json block, `tables[]`), else markdown tables under `## Schedules`.
- A table whose headers are not words (`1`, `C1`, `col 2`), or with no title, on the next page of the same file
  as a schedule, continues that schedule: it takes the first page's title and column names.
- A band row (only its first cell filled: "First Floor") is no row; it sets the storey of the rows under it.
- Column names map to axes (location, fire, material), count and level, case and spaces ignored.
- Storey of a row: level column, else band, else a storey prefix on the tag, else the schedule title, else the
  location text ("GF Communal Entrance").
- Tags normalise to upper case with spaces and hyphens dropped and a storey prefix stripped (`1W 05` and `W1-05`
  are `W05` on ff); plan tags match rows within one storey only.

    python -m extract.schedules OUT          # writes nothing; prints the rows per schedule
    python -m extract.schedules OUT --json FILE
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from extract.validate import facts, split

SCHEMA = "rows.v1"
FOLDER = "transcripts"

# Column names to axes and roles (normalised: lower case, no spaces or punctuation). A column matches when its
# name is an alias, or ends with one as a word ("Window Frame Material", "Floor Level"). First column wins.
AXIS_ALIASES = {
    "location": ["location", "room", "position", "area"],
    "fire": ["fire rating", "fire rated", "fr", "fire"],
    "material": ["material", "frame", "finish"],
}
ROLE_ALIASES = {
    "count": ["qty", "no off", "number", "count", "quantity"],
    "level": ["level", "floor", "storey"],
    "tag": ["ref", "reference", "door ref", "door no", "window no", "window ref", "window reference", "mark",
            "tag", "id", "no", "symbol", "pt no"],
}
STOREY_WORDS = [("lower ground", "lg"), ("basement", "lg"), ("ground", "gf"), ("first", "ff"), ("second", "sf"),
                ("third", "tf"), ("fourth", "4f"), ("roof", "roof")]
PREFIX_STOREY = {"0": "gf", "1": "ff", "2": "sf", "3": "tf", "4": "4f"}
_NOT_WORD = re.compile(r"^\s*(c(ol(umn)?)?\s*)?\d+\s*$", re.I)
# 1W 05, 1-W05, 2D 01: storey digit first. D1-03, W0-01: letters, storey digit, hyphen, number.
_PREFIX_FIRST = re.compile(r"^([0-9])-?([A-Z]+)(\d+)$")
_PREFIX_MIDDLE = re.compile(r"^([A-Z]+)([0-9])-(\d+)$")
_ELEMENT_TAG = re.compile(r"^[A-Z]{1,4}\d+$")         # D03, W05, ED01, RFL04: a drawn element's tag


def _norm_name(s: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", (s or "").lower()).split())


def _matches(name: str, aliases: list[str]) -> bool:
    n = _norm_name(name)
    forms = {n, re.sub(r"(?<=[a-z])e?s$", "", n)} if n.endswith("s") else {n}   # Materials, Finishes
    return any(f == a or f.endswith(" " + a) for f in forms for a in aliases)


def column_roles(columns: list[str]) -> dict:
    """{axis or role: column index}. Each column has at most one role; the first column wins a role."""
    roles, taken = {}, set()
    for role, aliases in [("tag", ROLE_ALIASES["tag"]), ("count", ROLE_ALIASES["count"]),
                          ("level", ROLE_ALIASES["level"])] + list(AXIS_ALIASES.items()):
        for i, c in enumerate(columns):
            if i not in taken and _matches(c, aliases):
                roles[role] = i
                taken.add(i)
                break
    if "tag" not in roles and columns:
        roles["tag"] = 0 if 0 not in taken else None
    return {k: v for k, v in roles.items() if v is not None}


def not_words(columns: list[str]) -> bool:
    """Headers that are not words (`1`, `C1`, `col 2`, blank): the page did not print its headings."""
    return bool(columns) and all(not str(c).strip() or _NOT_WORD.match(str(c)) for c in columns)


def storey_of(text: str | None) -> str | None:
    t = _norm_name(text or "")
    for word, st in STOREY_WORDS:
        if re.search(rf"\b{word}\b", t):
            return st
    m = re.search(r"\b(gf|ff|sf|tf|lg)\b", t)
    return m.group(1) if m else None


def normalise_tag(tag: str | None) -> tuple[str, str | None]:
    """(tag, storey from its prefix). Upper case, spaces dropped; a storey prefix stripped and returned."""
    t = re.sub(r"\s+", "", (tag or "").upper())
    m = _PREFIX_FIRST.match(t)
    if m:
        return m.group(2) + m.group(3), PREFIX_STOREY.get(m.group(1))
    m = _PREFIX_MIDDLE.match(t)
    if m and m.group(2) in PREFIX_STOREY:
        return m.group(1) + m.group(3), PREFIX_STOREY[m.group(2)]
    return t.replace("-", ""), None


def match_tag(tag: str, storey: str | None, rows: list[dict]) -> list[dict]:
    """Rows a plan tag names: same normalised tag, same storey (a tag's own prefix wins over its sheet)."""
    norm, own = normalise_tag(tag)
    st = own or storey
    return [r for r in rows if r["tag_norm"] == norm and r["storey"] == st]


def _md_tables(body: str) -> list[dict]:
    """Pipe tables under `## Schedules`: the bold line above a table is its title."""
    m = re.search(r"^## Schedules\s*\n(.*?)(?=^## |\Z)", body, re.S | re.M)
    if not m:
        return []
    out, title, cur = [], None, None
    for line in m.group(1).splitlines():
        s = line.strip()
        if s.startswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if cur is None:
                cur = {"title": title, "columns": cells, "rows": []}
                out.append(cur)
            elif all(set(c) <= set("-: ") for c in cells):
                continue
            else:
                cur["rows"].append(cells)
            continue
        cur = None
        b = re.match(r"^\*\*(.+?)\*\*", s)
        if b:
            title = b.group(1)
    return out


def page_tables(path: Path) -> tuple[dict, list[dict], str]:
    """(front matter, tables, form) for one transcript. Structured tables first; markdown only when none."""
    meta, body = split(path.read_text(encoding="utf-8"))
    obj = facts(body) or {}
    tables = [{"title": t.get("title"), "columns": [str(c) for c in t.get("columns") or []],
               "rows": [[("" if c is None else str(c)) for c in r] for r in t.get("rows") or []]}
              for t in obj.get("tables") or [] if isinstance(t, dict)]
    if tables:
        return meta, tables, "json"
    return meta, _md_tables(body), "markdown"


def _band(row: list[str]) -> str | None:
    """A band row: only its first cell filled ("First Floor")."""
    return row[0].strip() if row and row[0].strip() and not any(c.strip() for c in row[1:]) else None


def _title_ok(title: str | None) -> bool:
    return bool(title) and not re.search(r"untitled|continu|no title|^none$", title, re.I)


def schedule_rows(out: Path) -> dict:
    """Every schedule and row the transcripts hold, by code. Continuation pages joined; bands are no rows."""
    out = Path(out)
    files = sorted((out / FOLDER).glob("*.md"))
    schedules, rows, problems = [], [], []
    last: dict[str, tuple[int, dict]] = {}      # file -> (page number, last schedule on it)
    for path in files:
        meta, tables, form = page_tables(path)
        ref = meta.get("ref") or path.stem
        file, pno = meta.get("file"), meta.get("page")
        prev = last.get(file) if file else None
        for t in tables:
            parent = None
            if prev and isinstance(pno, int) and prev[0] == pno - 1:
                p = prev[1]
                same = len(t["columns"]) == len(p["columns"])
                if (not_words(t["columns"]) or (not _title_ok(t["title"]) and same)
                        or (same and _norm_name(t["title"]) == _norm_name(p["title"])
                            and [_norm_name(c) for c in t["columns"]] == [_norm_name(c) for c in p["columns"]])):
                    parent = p
            if parent is not None:
                sch = parent
                if len(t["columns"]) != len(sch["columns"]):
                    problems.append(f"{ref}: continuation of {sch['id']} has {len(t['columns'])} columns, "
                                    f"not {len(sch['columns'])}")
                if ref not in sch["pages"]:
                    sch["pages"].append(ref)
            else:
                cols = t["columns"]
                roles = column_roles(cols)
                sch = {"id": f"sch{len(schedules) + 1}", "title": t["title"], "pages": [ref], "form": form,
                       "columns": cols, "roles": {k: cols[v] for k, v in roles.items()}, "_roles": roles,
                       "headers_printed": not not_words(cols), "_band": None, "_n": 0}
                schedules.append(sch)
            for cells in t["rows"]:
                if not any(c.strip() for c in cells):
                    continue
                band = _band(cells)
                if band is not None and len(cells) > 1:
                    sch["_band"] = band
                    continue
                rows.append(_row(sch, ref, cells, problems))
            if isinstance(pno, int) and file:
                last[file] = (pno, sch)
    for s in schedules:
        s.pop("_roles"), s.pop("_band"), s.pop("_n")
    return {"schema": SCHEMA, "schedules": schedules, "rows": rows, "problems": problems,
            "revision_questions": revision_questions(rows)}


def _row(sch: dict, ref: str, cells: list[str], problems: list[str]) -> dict:
    roles = sch["_roles"]
    sch["_n"] += 1
    rid = f"{sch['id']}.r{sch['_n']}"

    def cell(role):
        i = roles.get(role)
        return cells[i].strip() if i is not None and i < len(cells) else ""

    tag = cell("tag")
    norm, prefix = normalise_tag(tag)
    level = cell("level")
    if storey_of(level):
        st, src = storey_of(level), "level"
    elif storey_of(sch["_band"]):
        st, src = storey_of(sch["_band"]), "band"
    elif prefix:
        st, src = prefix, "tag"
    elif storey_of(sch["title"]):
        st, src = storey_of(sch["title"]), "title"
    elif storey_of(cell("location")):
        st, src = storey_of(cell("location")), "location"
    else:
        st, src = None, None
    raw = cell("count")
    if "count" not in roles or raw == "":
        count = 1
    else:
        try:
            count = int(float(raw))
        except ValueError:
            count = 1
            problems.append(f"{rid}: count '{raw}' is not a number; counted as 1")
    cols = sch["columns"]
    return {"id": rid, "schedule": sch["id"], "page": ref, "tag": tag or None, "tag_norm": norm or None,
            "storey": st, "storey_from": src, "band": sch["_band"],
            "axes": {a: cell(a) for a in AXIS_ALIASES if a in roles},
            "count": count, "cells": {(cols[i] if i < len(cols) else f"col{i + 1}"): c for i, c in enumerate(cells)}}


def revision_questions(rows: list[dict]) -> list[dict]:
    """The same element tag in one storey on rows of different schedules: which revision holds? A question;
    the house still counts. Two rows of one schedule with one tag are kept (the schedule lists them); legends
    repeated on every plan and tags with no storey are not asked."""
    seen: dict[tuple, dict] = {}
    out = []
    for r in rows:
        if not r["tag_norm"] or not _ELEMENT_TAG.match(r["tag_norm"]) or r["storey"] is None:
            continue
        k = (r["tag_norm"], r["storey"])
        if k in seen and seen[k]["schedule"] != r["schedule"]:
            out.append({"tag": r["tag"], "storey": r["storey"], "rows": [seen[k]["id"], r["id"]]})
        seen.setdefault(k, r)
    return out


def counts_by_title(result: dict) -> list[tuple[str, str, int, int]]:
    """(schedule id, title, pages, rows, sum of counts) for a quick look."""
    by = {}
    for r in result["rows"]:
        n, c = by.get(r["schedule"], (0, 0))
        by[r["schedule"]] = (n + 1, c + r["count"])
    return [(s["id"], s["title"], ",".join(s["pages"]), *by.get(s["id"], (0, 0))) for s in result["schedules"]]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out", type=Path, help="house folder with transcripts/")
    ap.add_argument("--json", type=Path, help="write the rows here (a firm file: never in git)")
    a = ap.parse_args(argv)
    res = schedule_rows(a.out)
    for sid, title, pages, n, c in counts_by_title(res):
        print(f"{sid}\t{n}\t{c}\t{pages}\t{title}")
    for p in res["problems"]:
        print("problem:", p)
    for q in res["revision_questions"]:
        print("revision question:", q)
    if a.json:
        a.json.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
