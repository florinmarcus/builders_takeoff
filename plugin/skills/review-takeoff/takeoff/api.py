"""The public API of the take-off core (W1.24, ADR 0013 sections 2 and 3). The only names other code may import.

Dict in, dict or text out. Nothing here reads files, calls a network, or knows about plugins or connectors.
Standard library only. Pinned by tests/test_public_api.py; see architecture/design/review-file.md.
"""
from __future__ import annotations

import re
from typing import Any

from . import review as _review
from .step2 import open_questions as _open_questions
from .step2 import weakest as _weakest

__all__ = ["validate", "floor_area", "summary", "SCHEMA_VERSION", "READS", "RULES"]

SCHEMA_VERSION = "review.v0"          # the review schema this release writes
READS = ("review.v0",)                # the review schema versions this release reads (ADR 0013 section 4)

# floor_area: a line's basis, in the API's own words.
_BASIS = {"dimensioned": "written", "builder": "written", "scaled": "scaled"}   # anything else: "derived"
# A floor line counts as internal (GIA) only if its how-measured text says so. "internal walls" does not count.
_INTERNAL = re.compile(r"\bnet of (?:the )?walls\b|\bGIA\b|\binternal\b(?!\s+(?:wall|partition))", re.IGNORECASE)


def validate(review: Any) -> list[str]:
    """Problems with one review, in plain English. Empty means valid."""
    if isinstance(review, dict) and "schema" in review and review["schema"] not in READS:
        return [f"schema {review['schema']!r} is not one this release reads ({', '.join(READS)})"]
    return _review.validate(review)


def floor_area(review: dict) -> dict | None:
    """The floor area from the latest version, after builder changes. None if no ground floor line or not valid.

    {"m2": total, "measure": "GEA" | "GIA",
     "floors": [{"level", "m2", "basis", "source": {"drawing", "page"} | None, "confidence"}]}
    """
    if validate(review):
        return None
    sections = {s["id"]: s for s in review["sections"]}
    drawings = {d["id"]: d for d in review["header"]["drawings"]}

    def area_lines(section_id: str) -> list[dict]:
        lines = (_review.effective_line(raw) for raw in sections[section_id]["lines"])
        return [ln for ln in lines if ln["unit"] == "m2" and not ln["removed"]]

    ground = area_lines("ground_floor")[:1]
    if not ground:
        return None
    upper = area_lines("frame_upper_floors")
    floors, internal = [], []
    for n, (section_id, line) in enumerate([("ground_floor", ln) for ln in ground]
                                           + [("frame_upper_floors", ln) for ln in upper]):
        src = line["source"]
        floors.append({
            "level": "ground" if n == 0 else "upper" if n == 1 else f"upper {n}",
            "m2": line["quantity"],
            "basis": _BASIS.get(src["basis"], "derived"),
            "source": ({"drawing": drawings[src["drawing"]]["number"], "page": src["page"]}
                       if "drawing" in src and "page" in src else None),
            "confidence": _weakest(sections[section_id]),
        })
        internal.append(bool(_INTERNAL.search(src["how_measured"])))
    return {"m2": round(sum(f["m2"] for f in floors), 3),
            "measure": "GIA" if all(internal) else "GEA",
            "floors": floors}


def summary(review: dict) -> dict | None:
    """Per section, in build order: status, lines standing, open questions, confidence. None if not valid.

    {section_id: {"title", "status", "lines", "open_questions", "confidence": {dimension: level} | None}}
    """
    if validate(review):
        return None
    opened = _open_questions(review)
    out = {}
    for sec in review["sections"]:
        standing = [ln for ln in map(_review.effective_line, sec["lines"]) if not ln["removed"]]
        out[sec["id"]] = {
            "title": sec["title"],
            "status": sec["status"],
            "lines": len(standing),
            "open_questions": sum(1 for q in opened if q["section"] == sec["id"]),
            "confidence": ({d: sec["confidence"][d]["level"] for d in _review.DIMENSIONS}
                           if sec["status"] == "applies" else None),
        }
    return out


# ---------------------------------------------------------------- RULES v0 (ADR 0006, ADR 0013 section 2)
# Today's rules from the draft-takeoff skill, as data. Our own words. NRM 1 group element numbers only, as the
# example's nrm1_code fields use them; not yet checked against the list in our private store (parking lot P8).

_EVERY_LINE = ("Every quantity names its drawing, page and how it was measured, with the sum. "
               "A missing scale or dimension is a question, never a guess passed off as a measure.")

RULES: tuple[dict, ...] = tuple({"section": sid, "title": title, "nrm1": nrm1, "measure": measure,
                                 "every_line": _EVERY_LINE}
                                for (sid, title), (nrm1, measure) in zip(_review.SECTIONS, [
    (("9",), "Job-wide items such as set-up, access and waste, as item or by time. A provisional sum needs no "
             "drawing."),
    (("0", "7"), "Each removal or new opening in existing work, counted or by area, with what is taken out."),
    (("1.1", "8.6"), "Digging, foundations and drainage from written sizes: length on the centre line, area or "
                     "volume as the figures give. Say what depth was used and where it came from."),
    (("1.1",), "One m2 line for the ground floor area. Say whether it is to the outer face or internal, and what "
               "was not deducted."),
    (("2.5",), "Wall area or length from the plan girth and the elevation height. Say the face measured to and "
               "which openings were deducted or not."),
    (("2.1", "2.2"), "One m2 line per upper floor for its area, said the same way as the ground floor. Frame "
                     "members by length or count."),
    (("2.3",), "Roof area on the slope or on plan, saying which, with the pitch and where it came from."),
    (("2.6",), "Count each window, door and rooflight. Compare every opening across plans and elevations first; "
               "any difference is a question naming both drawings."),
    (("2.4", "2.7", "2.8"), "Internal walls by length or area, stairs and internal doors counted."),
    (("1.1", "2.3", "2.5"), "Insulation area where the figures give it, even with no build-up shown; then ask for "
                            "the specification."),
    (("5",), "Services counted or as items. A missing layout is a question or a provisional sum."),
    (("3.1", "3.2", "3.3"), "Wall, floor and ceiling finishes by area from written sizes, even with no finish "
                            "named; then ask for the specification."),
    (("4",), "Fittings counted from the plans."),
    (("8",), "External works by area or length from written sizes."),
    ((), "Provisional sums, exclusions and assumptions, each said plainly. Every guess elsewhere has a question."),
]))
