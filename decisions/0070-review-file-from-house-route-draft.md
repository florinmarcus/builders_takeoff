# 0070. The review file from a house-route draft: a translator, no schema change

Date: 2026-12-14. Status: **proposed** (Florin accepts). Work item W1.42, parking lot P164 (Florin put it top of the
ship list, 14 Dec, which answers the domain model's open question 1: build the translator now). Page:
[review file](../architecture/design/review-file.md), "From a house-route draft".

## Context

The house route ends at `draft.json` and `takeoff.csv`. The estimator's file is `review.vN.json` (ADR 0004), which
only the older plugin loop writes. The two contexts use different words: a draft line has a node, entry, cells,
sources with refs (`P004:p1`, `FR3`, `WR-P019`), flags and assumptions; a review line has a section, ref, basis and
one main drawing and page. Rule 4 (never invent a quantity) must hold across the gap.

## Decision

```mermaid
flowchart LR
    d[("draft.json v13<br/>key check ok")] & p[("pages.json<br/>transcripts")] --> t["extract/review_file.py<br/>translate (pure)"]
    t --> v{"takeoff.review.validate<br/>(the review file's own check)"}
    v -- ok --> f[("review.v1.json")]
    v -- fails --> x["refused, nothing written"]
```

1. **A translator in its own module** (`extract/review_file.py`), an anti-corruption layer from Take-off to Review
   file. Its one validator is the review file's existing check; it writes nothing that fails it. It refuses a draft
   whose key check failed.
2. **No schema change.** Every draft field finds a home (the mapping table is on the review file page); what has no
   field of its own (source ids, refs, frame figures, assumptions, type status, draft line id, node) goes into
   `how_measured` as text, so nothing is dropped.
3. **A quantity is a line only with a drawing page.** A line with no quantity (an item, a thing the house could not
   measure) and a quantity whose sources cite no drawing page become questions in their section, with the working in
   the text. A total row is left out: its parts carry its quantity.
4. **Basis by fixed rules:** flagged assumed -> `assumed` (with a question on the line); measured by code off the
   sheet (RS-, OL-, WR-, RP-) -> `scaled` (a question while the scale is not checked; `assumed` with a question on a
   sheet marked not to scale); `nr` -> `counted`; else `dimensioned`.
5. **Sections:** NRM 1 group -> section by a table in the module (agrees with the plugin's `nrm1-map.v1.json`;
   covers every dictionary group; an unknown code raises). An insulation layer of a floor, wall or roof goes to
   Insulation. Questions go to their line, else their entry's line, else their node's section, else **Provisional
   sums, exclusions and assumptions** (a question about the whole job).
6. **One header drawing per sheet** (page), with number, title, revision and scale from the transcript's title
   block card; scale `checked` only where the room sizes step found the bar agrees (ADR 0044).

## Consequences

- The house route can hand the estimator the same file, views (`.md`, `.csv`, `.xlsx`) and step 2 as the plugin route.
- Job-wide house questions land in one section. If the estimator wants them elsewhere (a Questions tab of their own,
  or by trade), that is a product change for Florin, not a translator change.
- Not yet wired: nothing calls the translator after a draft (route.py does not run draft v13; the plugin does not
  run the house route). Specification refs (`spec_ref`) and the ruler's scale check are not carried: parking lot.
