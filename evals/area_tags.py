"""Area tags for the firm's lines (ADR 0052): faces, storey and layer, in plain code, no model.

The firm writes one area once per layer (board, skim, paint) and splits it by storey and room. Our lines carry the
same key from the draft (measures and layer, qty-map v5). These rules give the firm's lines that key, so the one
counting rule (evals/count_once.py) counts both sides alike. Laptop only: the tags go beside the ideal set
(IDEAL/F-xxx/area-tags.json), keyed like nrm-tags.json (judge_nrm._key); no firm text ever enters git.

How each tag is decided, in order:
  faces   from the line's cached NRM 1 code (nrm-tags.json) and its unit: 2.5 m2 ext_wall, 2.7 m2 int_wall,
          3.1 m2 wall_lining, 3.1 m wall_trim, 3.2 m2 floor, 3.2 m skirting, 3.3 m2 ceiling, 3.3 m ceiling_trim.
          Any other code or unit: not tagged (listed as untagged when the code is one of these groups).
  storey  the LAST storey named anywhere in the line's text (the firm's text is a heading path, the deepest heading
          wins), always with floor, level or storey after the ordinal (so "first fix" is no storey): basement /
          lower ground lg, ground gf, first ff, second sf, third tf; attic, loft and roof space sf (the storey
          under the roof). The short forms (GF, FF, SF, TF) followed by a number are finish codes, not storeys
          (E37). A span "A to B" (Ground floor to First floor) is storey A: the walls built from A up to B are
          A's walls (E37); the old rule took B. None named: storey unknown, a part that adds
          (count_once.UNKNOWN, E34).
  layer   from the last segment of the heading path (then the whole text): extra over (in the last two segments)
          extra_over; insulation; paint words; skim; screed; tile; board words; plaster or render; on walls, a
          facing (brick, stone, cladding) finish and a leaf, block or stud whole; on ceilings a frame or suspended
          grid whole; board and skim in one line whole; else finish (3.x) or whole (2.x).

    python -m evals.area_tags --golden IDEAL [--jobs F-002 F-007 ...]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

from evals import count_once as CO
from evals import judge as J
from evals import judge_nrm as N

FACES = {("2.5", "m2"): "ext_wall", ("2.7", "m2"): "int_wall", ("3.1", "m2"): "wall_lining", ("3.1", "m"): "wall_trim",
         ("3.2", "m2"): "floor", ("3.2", "m"): "skirting", ("3.3", "m2"): "ceiling", ("3.3", "m"): "ceiling_trim"}
GROUPS = ("2.5", "2.7", "3.1", "3.2", "3.3")
FLOOR = r"[-\s]*(floor|level|storey)"
CODE = r"(?!\s*-?\s*\d)"                     # "FF-07" is a finish code, not the first floor (E37)
STOREYS = (("lg", r"basement|lower ground"), ("gf", r"ground" + FLOOR + r"|\bgf\b" + CODE + r"|\bg/f\b"),
           ("ff", r"(first|1st)" + FLOOR + r"|\bff\b" + CODE + r"|\bf/f\b"),
           ("sf", r"(second|2nd)" + FLOOR + r"|\bsf\b" + CODE + r"|\bs/f\b|attic|loft|roof space"),
           ("tf", r"(third|3rd)" + FLOOR + r"|\btf\b" + CODE))
EXTRA_OVER = re.compile(r"\be\.?\s?/?o\.?(?=\s|$)|extra[- ]over", re.I)
LAYERS = (("insulation", r"insulat"), ("paint", r"paint|emulsion|mist coat|primer|stain|varnish|sealer"),
          ("skim", r"skim"), ("screed", r"screed"), ("tile", r"til(e|ing)"),
          ("board", r"plasterboard|board|dry ?lin|gyproc|fireline"), ("plaster", r"plaster|render"))
WALL_LAYERS = (("finish", r"facing|brick|stone|cladding|render|pointing"),
               ("whole", r"block|stud|leaf|frame|partition"))
CEILING_LAYERS = (("whole", r"suspended|gypframe|\bmf\d|grid|frame|joist"),)
TAGS_RULES = __doc__.split("How each tag is decided")[1]
FILE = CO.TAGS


def _segments(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"\s*>\s*", " ".join(str(text or "").split())) if s.strip()]


SPAN = re.compile(r"\s*to\s*")                 # "Ground floor to First floor": the storey is the first named


def _storeys(text: str) -> tuple[list[tuple[int, int, str]], str]:
    """(start, end, storey) of every storey named, in order (a later, longer match at one start wins)."""
    t, got = " ".join(str(text or "").lower().split()), {}
    for st, rx in STOREYS:
        for m in re.finditer(rx, t):
            if m.start() not in got or m.end() > got[m.start()][0]:
                got[m.start()] = (m.end(), st)
    return [(s, e, st) for s, (e, st) in sorted(got.items())], t


def storey(text: str, span: bool = True) -> str | None:
    """The last storey named in the text, or None. span (E37): when that storey ends a span "A to B", storey A."""
    found, t = _storeys(text)
    if not found:
        return None
    if span and len(found) > 1:
        (s0, e0, a), (s1, _, _) = found[-2], found[-1]
        if SPAN.fullmatch(t[e0:s1]):
            return a
    return found[-1][2]


def layer(text: str, faces: str) -> str:
    segs = _segments(text)
    if any(EXTRA_OVER.search(s) for s in segs[-2:]):
        return "extra_over"
    extra = WALL_LAYERS if faces in ("ext_wall", "int_wall") else CEILING_LAYERS if faces == "ceiling" else ()
    for part in (segs[-1] if segs else "", " ".join(segs)):
        p = part.lower()
        if re.search(r"board", p) and re.search(r"skim", p):
            return "whole"                                   # board and skim in one line
        for word, rx in LAYERS + extra:
            if re.search(rx, p):
                return word
    return "whole" if faces in ("ext_wall", "int_wall") else "finish"


def tag(ln: dict, code: str | None) -> dict | None:
    """{faces, storey, layer} for one firm line, or None when its code and unit name no faces."""
    m = re.match(r"(\d+\.\d+)", code or "")
    faces = FACES.get((m.group(1), ln.get("unit"))) if m else None
    if not faces:
        return None
    return {"faces": faces, "storey": storey(ln.get("description")), "layer": layer(ln.get("description"), faces)}


def tag_job(golden: Path, job: str) -> dict:
    firm = J.firm_lines(golden, job)
    codes = json.loads((golden / job / "nrm-tags.json").read_text(encoding="utf-8"))
    tags, untagged, log = {}, [], []
    for ln in firm:
        code = codes.get(N._key(ln))
        t = tag(ln, code)
        if t:
            tags[N._key(ln)] = t
        elif code and re.match(r"(\d+\.\d+)", code) and re.match(r"(\d+\.\d+)", code).group(1) in GROUPS:
            untagged.append(ln["ref"])
        log.append((ln["ref"], code, ln.get("unit"), ln.get("quantity"), t))
    out = {"schema": "area-tags.v1", "rules_sha256": hashlib.sha256(TAGS_RULES.encode()).hexdigest()[:12],
           "tags": tags, "untagged": untagged}
    (golden / job / FILE).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    with open(golden / job / "area-tags.changes.txt", "w", encoding="utf-8") as f:   # E37: for Florin's eye
        f.write("ref\told storey (last named)\tnew storey (A of 'A to B')\tquantity\tunit\n")
        for ln in firm:
            t = tags.get(N._key(ln))
            old = storey(ln.get("description"), span=False)
            if t and t["storey"] != old:
                f.write(f"{ln['ref']}\t{old}\t{t['storey']}\t{ln.get('quantity')}\t{ln.get('unit')}\n")
    with open(golden / job / "area-tags.log.txt", "w", encoding="utf-8") as f:     # laptop only, for Florin's eye
        for ref, code, unit, q, t in log:
            if t or ref in untagged:
                desc = next(x["description"] for x in firm if x["ref"] == ref)
                f.write(f"{ref}\t{code}\t{unit}\t{q}\t{t}\t{' '.join(str(desc).split())[:160]}\n")
    by = {}
    for t in tags.values():
        k = t["faces"]
        by.setdefault(k, {"lines": 0, "no_storey": 0, "layers": {}})
        by[k]["lines"] += 1
        by[k]["no_storey"] += t["storey"] is None
        by[k]["layers"][t["layer"]] = by[k]["layers"].get(t["layer"], 0) + 1
    return {"job": job, "tagged": len(tags), "untagged": len(untagged), "by_faces": by}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evals.area_tags", description=__doc__.split("\n")[0])
    ap.add_argument("--golden", required=True, type=Path)
    ap.add_argument("--jobs", nargs="+", default=["F-002", "F-005", "F-007", "F-008", "F-009", "F-011", "F-012",
                                                   "F-013"], help="work jobs only; never the holdout")
    a = ap.parse_args(argv)
    for job in a.jobs:
        if job in ("F-003", "F-006", "F-010"):
            raise SystemExit(f"{job} is holdout: not tagged")
        if not (a.golden / job / "nrm-tags.json").exists():
            print(f"{job}: no nrm-tags.json, skipped")
            continue
        print(json.dumps(tag_job(a.golden, job)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
