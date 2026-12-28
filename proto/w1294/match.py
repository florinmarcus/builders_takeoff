"""Scratch (W1.294): which calibrated line each line of a list stands beside, said by a fresh AI session before anybody compares, then the bands.

    python proto/w1294/match.py ask CALIBRATED.json OUT_DIR STOREY [STOREY ...]     # once a job; refused: asked once more, unchanged
    python proto/w1294/match.py freeze OUT_DIR                                      # read-only, with SHA256SUMS
    python proto/w1294/match.py compare CALIBRATED.json OUT_DIR LIST_DIR            # after the freeze only

No part of the reader. The session (prompts/match_lines.v1.md) sees the calibrated take-off alone, never a number of the list. Whose number a line is, is
taken by code from the line, not from the session. OUT_DIR and what `compare` prints hold the job's numbers: outside git; only bands go in.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

PROMPT = Path(__file__).parent / "prompts" / "match_lines.v1.md"
KINDS = Path(__file__).resolve().parents[2] / "method" / "dictionary.v2.json"
ITEMS = {"floor": "Floor area", "ceiling": "Ceiling area", "skirting": "Room perimeter less doors (for skirting)", "doors": "Inside door"}
UNITS = {"floor": "m2", "ceiling": "m2", "skirting": "m", "doors": "nr"}
WHOLE, ALL = "whole house", "All rooms listed"
VERDICTS = {"same", "other way", "cannot"}


def files(cal: dict, folder: Path) -> None:
    """What the session may read."""
    folder.mkdir(parents=True, exist_ok=True)
    used = {x["node"] for x in cal["lines"]}
    what = {n["id"]: n.get("what", "") for g in json.loads(KINDS.read_text())["groups"] for e in g["elements"] for n in e["nodes"]}
    (folder / "lines.txt").write_text("\n".join(" | ".join(str(x.get(k)) for k in ("id", "node", "storey", "quantity", "unit", "source", "confidence", "how")) for x in sorted(cal["lines"], key=lambda x: str(x["node"]))))
    (folder / "kinds.txt").write_text("\n".join(f"{n}: {what.get(n, 'not in the dictionary')}" for n in sorted(used, key=str)))
    (folder / "details.jsonl").write_text("\n".join(json.dumps(x) for x in cal["lines"]))
    (folder / "gaps.txt").write_text(json.dumps({k: cal[k] for k in ("gaps", "holes", "not_scored", "firm_vs_drawing") if k in cal}, indent=1))


def whole_id(i: str, by: dict) -> str:
    """A line's id; one cut at its first dot is taken when one line alone begins so (`TR1` for `TR1.B1.gf`)."""
    if i in by:
        return i
    hits = [x for x in by if x.startswith(f"{i}.")]
    if len(hits) != 1:
        raise KeyError(i)
    return hits[0]


def checked(text: str, cal: dict, storeys: list[str]) -> dict:
    """The answer, each row with whose numbers it holds; ValueError or KeyError when it is not in the form asked for."""
    got, by = json.loads(text[text.index("{"):text.rindex("}") + 1]), {x["id"]: x for x in cal["lines"]}
    if {r["item"] for r in got["rows"]} != set(ITEMS):
        raise ValueError("an item has no row, or is not one of the four")
    seen = [(r["item"], r["storey"]) for r in got["rows"]]
    if len(set(seen)) != len(seen) or any(s not in (*storeys, WHOLE) for _, s in seen):
        raise ValueError("a row twice, or a storey the house does not have")
    for r in got["rows"]:
        r["lines"] = [whole_id(i, by) for i in r["lines"]]
        if r["verdict"] not in VERDICTS or bool(r["lines"]) == (r["verdict"] == "cannot") or len(set(r["lines"])) != len(r["lines"]):
            raise ValueError("a verdict that does not go with its lines")
        lines = [by[i] for i in r["lines"]]
        if any(x["quantity"] is None or x["unit"] != UNITS[r["item"]] for x in lines):
            raise ValueError("a line with no number, or in another unit")
        r["whose"] = sorted({x["source"] for x in lines})
    return got


def ask(cal: dict, out: Path, storeys: list[str]) -> None:
    if (out / "match.json").exists():
        raise SystemExit("asked before: a match is asked for once")
    files(cal, out / "sees")
    prompt = PROMPT.read_text().replace("%STOREYS%", ", ".join(storeys))
    for go in (1, 2):
        log = out / f"try{go}.log"
        if not log.exists():                                  # an answer already given is read again, never asked for again
            r = subprocess.run(["claude", "-p", "--safe-mode", "--strict-mcp-config", "--tools", "Read,Grep", "--output-format", "json"], input=prompt,
                               cwd=out / "sees", capture_output=True, text=True, check=False)
            log.write_text(r.stdout + "\n--ERR--\n" + r.stderr)
        try:
            got = checked(json.loads(log.read_text().split("\n--ERR--\n")[0])["result"], cal, storeys)
        except (ValueError, KeyError, TypeError, AttributeError) as x:
            print("refused", go, type(x).__name__, x)
            continue
        (out / "match.json").write_text(json.dumps(got, indent=1))
        print(len(got["rows"]), "rows, try", go)
        return


def freeze(out: Path) -> None:
    file = out / "match.json"
    (out / "SHA256SUMS").write_text(f"{hashlib.sha256(file.read_bytes()).hexdigest()}  match.json\n")
    file.chmod(0o444)
    print((out / "SHA256SUMS").read_text()[:16])


def band(ours: float, theirs: float) -> str:
    off = abs(ours / theirs - 1)
    return next((f"within {b}%" for b in (10, 25, 50) if off <= b / 100 + 1e-9), "over 50%")


def ours(lines: list[dict], item: str, storey: str) -> float | None:
    """Our figure, as the list has it: its own total; doors added up. None: the list has no such line."""
    rows = [x for x in lines if x["item"] == ITEMS[item]]
    if item == "doors":
        rows = [x["quantity"] for x in rows if storey == WHOLE or x["storey"].lower() == storey.lower()]
        return sum(rows) if rows else None
    return next((x["quantity"] for x in rows if x["what"] == ALL and x["storey"].lower() == storey.lower()), None)


def compare(cal: dict, out: Path, listed: Path) -> list[dict]:
    if hashlib.sha256((out / "match.json").read_bytes()).hexdigest() != (out / "SHA256SUMS").read_text().split()[0]:
        raise SystemExit("the match is not the one that was frozen")
    by, lines = {x["id"]: x for x in cal["lines"]}, json.loads((listed / "list.json").read_text())["lines"]
    rows = []
    for r in json.loads((out / "match.json").read_text())["rows"]:
        us, them = ours(lines, r["item"], r["storey"]), sum(by[i]["quantity"] for i in r["lines"])
        says = "cannot be compared: " + r["differs"] if not r["lines"] else "cannot be compared: our list has no such line" if us is None else band(us, them)
        rows.append({**r, "ours": us, "theirs": them if r["lines"] else None, "off": us / them - 1 if r["lines"] and us is not None else None, "band": says})
        print(r["item"], "|", r["storey"], "|", us, "|", rows[-1]["theirs"], "|", rows[-1]["off"] is not None and f"{rows[-1]['off']:+.0%}", "|", says, "|", r["verdict"], "|", "+".join(r["whose"]))
    return rows


if __name__ == "__main__":
    todo, first, rest = sys.argv[1], Path(sys.argv[2]), sys.argv[3:]
    if todo == "freeze":
        freeze(first)
    elif todo == "ask":
        ask(json.loads(first.read_text()), Path(rest[0]), rest[1:])
    else:
        compare(json.loads(first.read_text()), Path(rest[0]), Path(rest[1]))
