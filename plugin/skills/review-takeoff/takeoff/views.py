"""Markdown and spreadsheet views of a review file (W1.7, ADR 0004). Made by code from the latest version.

The builder's views hide the NRM 1 code. The spreadsheet has a blank rate column and leaves out removed lines.
"""
from __future__ import annotations

import csv
import io

from .review import DIMENSIONS, effective_line

LEVEL_WORD = {"good": "good", "partial": "partial", "missing": "missing"}
BASIS_WORD = {"dimensioned": "written on drawing", "scaled": "scaled from drawing", "counted": "counted",
              "assumed": "GUESS", "provisional": "provisional sum", "builder": "builder"}
CSV_COLUMNS = ["Section", "Ref", "Description", "Quantity", "Unit", "Rate", "Source", "How measured", "Basis",
               "Builder change"]


def qty(value: float | int) -> str:
    return f"{value:g}" if isinstance(value, float) else str(value)


def _cell(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def source_text(line: dict, drawings: dict) -> str:
    """The main drawing and page, then any other drawings the line's figures come from, '; ' between them."""
    src = line["source"]
    if "drawing" not in src:
        return BASIS_WORD[src["basis"]]
    cited = [src] + src.get("also", [])
    out = []
    for c in cited:
        d = drawings[c["drawing"]]
        rev = f" rev {d['revision']}" if d["revision"] not in ("", "-") else ""
        page = f", p{c['page']}" if "page" in c else ""
        out.append(f"{d['number']}{rev}{page}")
    return "; ".join(out)


def change_text(line: dict) -> str:
    """Short: per version, the quantity and unit as was/now, other fields named, then the reasons once."""
    out = [f"v{line['added_in_version']}: added by builder"] if line["origin"] == "builder" else []
    by_version: dict[int, list[dict]] = {}
    for ch in line["changes"]:
        by_version.setdefault(ch["version"], []).append(ch)
    for ver, chs in by_version.items():
        what = []
        for ch in chs:
            f = ch["field"]
            if f == "removed":
                what.append("removed" if ch["now"] else "put back")
            elif f in ("quantity", "unit"):
                what.append(f"{f} was {_show(ch['was'])}, now {_show(ch['now'])}")
            elif f == "basis":
                what.append(f"basis now {BASIS_WORD[ch['now']]}")
            else:
                what.append(f"{f.replace('_', ' ')} changed")
        whys = list(dict.fromkeys(ch["why"] for ch in chs))
        out.append(f"v{ver}: {'; '.join(what)}. Why: {' '.join(whys)}")
    return " ".join(out)


def _show(v) -> str:
    return qty(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else str(v)


def to_markdown(doc: dict) -> str:
    h = doc["header"]
    drawings = {d["id"]: d for d in h["drawings"]}
    out = [f"# Draft take-off: {h['job']['title']}", "",
           f"Job {h['job']['id']}" + (f", planning reference {h['job']['planning_reference']}"
                                      if "planning_reference" in h["job"] else "")
           + f". Version {doc['version']}, saved {doc['saved_at']}.", "",
           "A draft for the estimator to check. Not a price.", "",
           "## Drawings used", "",
           "| Drawing | Title | Rev | Scale | File (pages, SHA-256 start) | Scale checked |",
           "|---|---|---|---|---|---|"]
    for d in h["drawings"]:
        sc = d["scale_check"]
        out.append(f"| {_cell(d['number'])} | {_cell(d['title'])} | {_cell(d['revision'])} | {_cell(d['scale'])} "
                   f"| {_cell(d['file'])} ({d['pages']} p, {d['sha256'][:12]}) "
                   f"| {sc['status'].replace('_', ' ')}: {_cell(sc['how'])} |")

    for n, sec in enumerate(doc["sections"], start=1):
        out += ["", f"## {n}. {sec['title']}", ""]
        if sec["status"] == "not_applicable":
            out.append(f"Not applicable: {sec['reason']}")
        else:
            conf = sec["confidence"]
            out += ["Confidence:", ""]
            out += [f"- {dim}: **{LEVEL_WORD[conf[dim]['level']]}**. {conf[dim]['reason']}" for dim in DIMENSIONS]
            if sec["lines"]:
                out += ["", "| Ref | Description | Qty | Unit | Source | How measured | Builder change |",
                        "|---|---|---|---|---|---|---|"]
                for raw in sec["lines"]:
                    line = effective_line(raw)
                    strike = "~~" if line["removed"] else ""
                    basis = line["source"]["basis"]
                    how = line["source"]["how_measured"]
                    if basis in ("assumed", "scaled", "builder", "provisional"):
                        how = f"{BASIS_WORD[basis]}: {how}"
                    out.append(f"| {strike}{line['ref']}{strike} | {strike}{_cell(line['description'])}{strike} "
                               f"| {qty(line['quantity'])} | {line['unit']} | {_cell(source_text(line, drawings))} "
                               f"| {_cell(how)} | {_cell(change_text(raw))} |")
        for note in sec["notes"]:
            by = "" if note["added_in_version"] == 1 else f" (builder, v{note['added_in_version']})"
            out += ["", f"Note{by}: {note['text']}"]

    out += ["", "## Questions", ""]
    if not doc["questions"]:
        out.append("None.")
    for q in doc["questions"]:
        about = f"line {q['line_ref']}" if "line_ref" in q else q["section"].replace("_", " ")
        out.append(f"- **{q['id']}** ({about}): {q['text']}")
        if not q["answers"]:
            out.append("  - Open.")
        for a in q["answers"]:
            out.append(f"  - Answer (v{a['version']}): {a['text']}")
    return "\n".join(out) + "\n"


def to_csv(doc: dict) -> str:
    drawings = {d["id"]: d for d in doc["header"]["drawings"]}
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(CSV_COLUMNS)
    for sec in doc["sections"]:
        for raw in sec["lines"]:
            line = effective_line(raw)
            if line["removed"]:
                continue
            w.writerow([sec["title"], line["ref"], line["description"], qty(line["quantity"]), line["unit"], "",
                        source_text(line, drawings), line["source"]["how_measured"],
                        BASIS_WORD[line["source"]["basis"]], change_text(raw)])
    return buf.getvalue()
