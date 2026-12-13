"""The sheet-kind map (W1.34, E54): what each kind of sheet must give the key set, and where on the sheet. Plain code.

```
pages.json + transcripts ──► sheet_kind(page) ──► MAP[kind]: groups it yields, where on the sheet
                                   │
                                   └─► a document that yields nothing: SKIP reason (ground report, survey, forms)
```

Our own words; NRM 1 cited by group number only (architecture/design/dictionary/stages/2-keyset.md, "Sheet kinds").
The test that uses it is extract/fillcheck.py.
"""
from __future__ import annotations

import re

# kind: (transcript kinds it comes from, title words, NRM 1 groups it must yield, where on the sheet)
MAP: dict[str, dict] = {
    "services_plan": {"from": ("plan", "other", "schedule"),
                      "title": r"electric|lighting|power|small power|\bm ?& ?e\b|mechanical|heating|plumbing|"
                               r"services|ventilation|fire alarm|data|security",
                      "groups": ("5.",), "where": ("legend rows", "symbols per room")},
    "drainage_plan": {"from": ("plan", "site", "other"), "title": r"drainage|drain|sewer|svp",
                      "groups": ("5.3", "8.6"), "where": ("manholes", "runs", "legend rows")},
    "foundation_plan": {"from": ("plan", "section", "detail"), "title": r"foundation|substructure|ground floor slab",
                        "groups": ("1.",), "where": ("dimensions", "notes", "build-up notes")},
    "roof_plan": {"from": ("plan",), "title": r"\broof", "groups": ("2.3", "2.5"),
                  "where": ("material notes", "build-up notes")},
    "site_plan": {"from": ("site", "plan"), "title": r"\bsite\b|landscap|external works|block plan|planting",
                  "groups": ("8.",), "where": ("hatch legend", "labels", "areas")},
    "location_plan": {"from": ("site", "plan", "other"), "title": r"location plan|location map",
                      "groups": (), "where": ()},
    "floor_plan": {"from": ("plan",), "title": r"",
                   "groups": ("2.4", "2.6", "2.7", "2.8", "3.1", "3.2", "3.3", "5.1"),
                   "where": ("room labels", "door and window tags", "wall hatches")},
    "section": {"from": ("section",), "title": r"", "groups": ("1.", "2.2", "2.3", "2.5"),
                "where": ("build-up notes",)},
    "elevation": {"from": ("elevation",), "title": r"", "groups": ("2.5", "2.6", "2.3"),
                  "where": ("material notes per face",)},
    "detail": {"from": ("detail",), "title": r"", "groups": (), "where": ("build-up notes",)},
    "schedule": {"from": ("schedule",), "title": r"", "groups": (), "where": ("schedule rows",)},
    "notes": {"from": ("notes", "other"), "title": r"", "groups": (), "where": ("notes",)},
    "spec": {"from": (), "title": r"", "groups": (), "where": ("spec items",)},
}
ORDER = ("location_plan", "services_plan", "drainage_plan", "foundation_plan", "roof_plan", "site_plan", "floor_plan",
         "section", "elevation", "detail", "schedule", "notes")

# schedule kind -> NRM 1 groups its rows give
SCHEDULE_GROUPS = {"door": ("2.6", "2.8"), "window": ("2.6",), "finish": ("3.",), "build-up": ("2.", "3."),
                   "sanitary": ("5.1",), "me_legend": ("5.",)}

# documents that yield no measured work, by file name: (words, reason)
SKIP = [
    (r"location plan|location map", "location plan: where the site is"),
    (r"geotechnical|ground investigation|site investigation|borehole", "ground report: ground facts, no measured work"),
    (r"asbestos", "asbestos survey: removal is a specialist's, a question at review"),
    (r"cctv drainage", "drainage survey of what exists"),
    (r"survey", "survey of what exists"),
    (r"\bcdm\b|pre-?construction information", "CDM information"),
    (r"planning statement|design and access|\bdas\b|decision notice|application form|\bcil\b",
     "planning papers"),
    (r"\bpra\b|emergence|\bbat\b|ecolog", "ecology report"),
    (r"issue sheet|drawing list|document issue|flysheet|\bdis\b", "issue sheet or drawing list"),
    (r"building control", "building control notes"),
    (r"concept", "concept issue, superseded by the drawings"),
    (r"copyright", "copyright notice: no work"),                                     # E64
    (r"invoice|\binv\d{3,}", "invoice: fees, no work"),
    (r"planting palette|plant palette", "planting palette: species to choose; the planting plan holds the work"),
]
SPEC_DOC = r"spec|work sections|scope of works|employer'?s requirem|preliminar"


TITLE_SKIP = [  # a transcribed sheet whose title says it holds no work to measure (E67)
    (r"cctv|wincan|drainage survey|section profile|section summary|project summary|defect summary",
     "drainage survey report: what exists below ground, no measured work"),
    (r"^\W*existing\b|\bexisting (ground |first |second )?(floor )?(plans?|elevations?|sections?)\b",
     "existing: what is there now; the work is drawn on the proposed sheets"),
    (r"\bthe proposal\b|street scene", "planning image: the proposal for approval, not to scale"),
]


def title_skip(page: dict) -> str | None:
    """Why a transcribed sheet yields nothing, by its title, or None."""
    t = str(page.get("title") or "").lower()
    return next((why for rx, why in TITLE_SKIP if re.search(rx, t)), None)


def sheet_kind(page: dict) -> str:
    """A transcribed page's sheet kind: its transcript kind, refined by its title (a plan of the electrics is a
    services plan). A sheet whose title says it holds no work is `not_ours` (E67)."""
    if title_skip(page):
        return "not_ours"
    k = page.get("kind") or "other"
    title = f"{page.get('title') or ''} {page.get('file') or ''}".lower()
    for kind in ORDER:
        m = MAP[kind]
        if k in m["from"] and (not m["title"] or re.search(m["title"], title)):
            return kind
    return "notes" if k in ("notes", "other") else k


def skip_reason(file: str | None) -> str | None:
    """Why a document yields nothing, or None (it must be read)."""
    f = (file or "").lower()
    if re.search(SPEC_DOC, f):
        return None
    for rx, why in SKIP:
        if re.search(rx, f):
            return why
    return None


def yields(kind: str) -> tuple[str, ...]:
    return MAP.get(kind, {}).get("groups", ())
