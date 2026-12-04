# The job specification, at every step (ADR 0024)

The specification comes first. Drawings give the quantities; the specification says what each item is.

## What counts as a specification

Any PDF in the job folder that specifies rather than draws: an NBS-style specification, construction notes, a
schedule of finishes, a door or window schedule, or a sheet with notes only. A drawing with notes on it stays a
drawing (`D` id): read its notes as part of the specification and cite them as `D2 note 4` in the description.

## Step 1: register them

Give each one an id `S1`, `S2` ... apart from the drawings. Record the file name, the number and title as printed,
the revision (`-` if none), the number of pages and the SHA-256 (the same command as for drawings). In the header:

```json
"specifications": [
  {"id": "S1", "file": "SP-01 Specification.pdf", "title": "SP-01 Specification", "revision": "C",
   "pages": 12, "sha256": "<64 hex characters>"}
]
```

No specification in the folder: leave the list out, and add one question in preliminaries asking for it.

## Before measuring: read them

Read every specification in full (`pdftotext` is fine). Keep a short list in your notes, one block per section
of our 15: the item, what is specified (material, size, grade, finish, product type) and where (`S1 p3 clause
F10/120`, `S2 note 7`). Note anything that changes what an item includes. Use this list for every line.

## Writing each line

- **The quantity comes from the drawings only.** Never take a quantity from a specification. A schedule's count
  or size is checked against the drawings; if they differ, that is a question.
- **The description takes its specification from the spec**, short and plain: for example "Inner leaf, 140 mm
  dense concrete block". Then cite where it came from in `spec_ref`:
  `"spec_ref": {"spec": "S1", "page": 3, "clause": "F10/120"}` (`clause` is the clause or note number, as text).
- **Spec and drawings disagree:** describe it as the spec says and ask a question on that line naming both
  (`S1 p3 clause F10/120` and `D2 p1`). Rate that section's specification confidence `partial`.
- **Spec silent on an item that needs one** (and no drawing note says it either): the description ends "build-up
  not shown", with a question on that line naming the spec you searched.
- **Specification confidence:** `good` when the lines' specifications come from a spec or a drawing note,
  `partial` when some are silent or disagree, `missing` when there is no specification at all.

The check (`run_check.py`) refuses a `spec_ref` that names a spec not in the header, or a page the spec does not
have. The workbook shows the specifications on the Summary tab and a Specification column on each section tab.
