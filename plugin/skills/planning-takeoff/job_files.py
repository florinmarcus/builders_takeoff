"""Helpers for a take-off started from a planning job (W1.27, ADR 0031). Python standard library only.

  python job_files.py folder COUNCIL REFERENCE
      The Drive folder for the job: prints JSON {"parent": "Take-offs", "folder": "<council> <reference>", ...}.
  python job_files.py source COUNCIL REFERENCE DOCUMENT
      The drawing's "file" and "sha256" for the review file header. The planning connector gives page text and
      pictures, not the file, so "sha256" is a source key: the SHA-256 of "planning-connector|council|reference|
      document", not of the file's bytes (parking lot P110).
  python job_files.py needed JOB_FOLDER
      The take-off lines that a rough cost would need a rate for (JSON list), from the latest checked version.
  python job_files.py costs JOB_FOLDER RATES_JSON
      Rough costs, a draft guess, only when the builder asks: writes rough-costs.csv in JOB_FOLDER from rates the
      builder gave. Never makes up a rate: a line with no rate stays blank and is listed. Nothing is written if a
      rate is wrong (unknown ref, other unit, not a number, no source).

RATES_JSON: {"source": "where the rates come from, e.g. builder in chat 4 Dec 2026, or Drive sheet 'Rates 2026'",
             "rates": [{"ref": "5.1", "rate": 85, "unit": "m2", "from": "row 'Cavity wall' in the rates sheet"}]}

Prints problems one per line and exits 1, or exits 0.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))                       # the bundled copy of takeoff/, next to this file

PARENT = "Take-offs"
COSTS_FILE = "rough-costs.csv"
WARNING = "DRAFT GUESS. Not a price or a quote. For the estimator to check. Never send."
BAD_CHARS = re.compile(r'[/\\:*?"<>|]+')


def folder_name(council: str, reference: str) -> str:
    """'<council> <reference>', with characters that break folder names (/ \\ : * ? " < > |) as '-'."""
    council, reference = " ".join(council.split()), " ".join(reference.split())
    if not council or not reference:
        raise ValueError("council and reference are both needed")
    return BAD_CHARS.sub("-", f"{council} {reference}").strip(" -")


def source(council: str, reference: str, document: str) -> dict:
    """The header's file and sha256 for a drawing read through the planning connector (a source key, P110)."""
    parts = [" ".join(p.split()) for p in (council, reference, document)]
    if not all(parts):
        raise ValueError("council, reference and document are all needed")
    key = "planning-connector|" + "|".join(parts)
    return {"file": f"planning:{parts[0]}/{parts[1]}/{parts[2]}",
            "sha256": hashlib.sha256(key.encode("utf-8")).hexdigest(),
            "sha256_is": "source key, not the file's bytes (P110)"}


def _lines(folder: Path) -> tuple[dict, list[tuple[str, dict]]]:
    from takeoff.files import latest
    from takeoff.review import effective_line
    doc = latest(folder)                             # raises ReviewError if any version fails its checks
    out = []
    for sec in doc["sections"]:
        for raw in sec["lines"]:
            line = effective_line(raw)
            if not line["removed"]:
                out.append((sec["title"], line))
    return doc, out


def needed(folder: Path) -> list[dict]:
    _, lines = _lines(folder)
    return [{"ref": ln["ref"], "description": ln["description"], "unit": ln["unit"]}
            for _, ln in lines if ln["source"]["basis"] != "provisional"]


def rate_problems(rates: dict, lines: list[tuple[str, dict]]) -> list[str]:
    by_ref = {ln["ref"]: ln for _, ln in lines}
    problems = []
    if not isinstance(rates, dict) or not str(rates.get("source", "")).strip():
        return ["rates: 'source' is needed: say where the rates come from (the builder, or their Drive sheet)"]
    if not isinstance(rates.get("rates"), list):
        return ["rates: 'rates' must be a list"]
    seen = set()
    for i, r in enumerate(rates["rates"]):
        where = f"rates[{i}]"
        ref = r.get("ref") if isinstance(r, dict) else None
        if ref not in by_ref:
            problems.append(f"{where}: ref {ref!r} is not a line in the take-off")
            continue
        if ref in seen:
            problems.append(f"{where}: ref {ref} has two rates")
        seen.add(ref)
        rate = r.get("rate")
        if isinstance(rate, bool) or not isinstance(rate, (int, float)) or rate <= 0:
            problems.append(f"{where}: rate for {ref} must be a number above 0")
        if r.get("unit") != by_ref[ref]["unit"]:
            problems.append(f"{where}: rate for {ref} is per {r.get('unit')!r}, the line is in {by_ref[ref]['unit']!r}")
        if not str(r.get("from", "")).strip():
            problems.append(f"{where}: 'from' is needed for {ref}: which row or message the rate came from")
    return problems


def costs(folder: Path, rates: dict) -> tuple[str, dict]:
    """The rough-costs CSV text and a summary. Raises ValueError with the problems; nothing is made then."""
    doc, lines = _lines(folder)
    problems = rate_problems(rates, lines)
    if problems:
        raise ValueError("\n".join(problems))
    by_ref = {r["ref"]: r for r in rates["rates"]}
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow([WARNING])
    w.writerow([f"Quantities from review.v{doc['version']}.json. Rates from: {rates['source']}."])
    w.writerow(["Section", "Ref", "Description", "Quantity", "Unit", "Rate (GBP)", "Rate from", "Amount (GBP)",
                "Note"])
    total, priced, missing = 0.0, 0, []
    for title, ln in lines:
        r = by_ref.get(ln["ref"])
        note = "quantity is a guess" if ln["source"]["basis"] == "assumed" else ""
        if r is None:
            if ln["source"]["basis"] != "provisional":
                missing.append({"ref": ln["ref"], "description": ln["description"], "unit": ln["unit"]})
            w.writerow([title, ln["ref"], ln["description"], ln["quantity"], ln["unit"], "", "", "",
                        "; ".join(x for x in (note, "no rate given") if x)])
            continue
        amount = round(ln["quantity"] * r["rate"], 2)
        total += amount
        priced += 1
        w.writerow([title, ln["ref"], ln["description"], ln["quantity"], ln["unit"], r["rate"], r["from"],
                    f"{amount:.2f}", note])
    total = round(total, 2)
    w.writerow([])
    w.writerow(["", "", f"Total of {priced} lines with a rate" + (f"; {len(missing)} lines have no rate, so the "
                "total is incomplete" if missing else ""), "", "", "", "", f"{total:.2f}", WARNING])
    return buf.getvalue(), {"version": doc["version"], "priced": priced, "total": total, "missing": missing}


def main(argv: list[str]) -> int:
    try:
        if len(argv) == 3 and argv[0] == "folder":
            print(json.dumps({"parent": PARENT, "folder": folder_name(argv[1], argv[2]),
                              "path": f"{PARENT}/{folder_name(argv[1], argv[2])}/"}))
            return 0
        if len(argv) == 4 and argv[0] == "source":
            print(json.dumps(source(*argv[1:])))
            return 0
        if len(argv) == 2 and argv[0] == "needed":
            print(json.dumps(needed(Path(argv[1])), indent=1))
            return 0
        if len(argv) == 3 and argv[0] == "costs":
            folder = Path(argv[1])
            text, summary = costs(folder, json.loads(Path(argv[2]).read_text(encoding="utf-8")))
            (folder / COSTS_FILE).write_text(text, encoding="utf-8")
            print(json.dumps({"wrote": COSTS_FILE, **summary}, indent=1))
            return 0
    except Exception as e:                           # a plain message for Claude to read and fix
        for line in str(e).splitlines() or [type(e).__name__]:
            print(line)
        return 1
    print(__doc__, file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
