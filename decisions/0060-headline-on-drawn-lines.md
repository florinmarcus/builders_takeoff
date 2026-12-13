# 0060. Headline score on the firm lines the documents show

Date: 2026-12-13. Status: **proposed** (draft; work in progress, F-007 tagged only). The decision itself is
Florin's, 13 Dec; this record moves to accepted when the six work jobs are tagged and the baselines scored.
Builds on ADR 0030 (scores), ADR 0033 and 0036 (compare), ADR 0052 (count once). Memory: drawings only.

## Context

- Our draft reads only the drawings and the job's documents. The firm's take-offs also hold usual items and work
  agreed later, which no drawing shows. Those lines count against every route alike and hide real gains.
- An older plain-code tag (`evals/drawing_tags.py`, house-v8 branch) is built from the key sets, so it is not blind
  to our own route.

## Decision

1. **Headline = drawings-only score**: quantity right and money right over the firm lines a drawing or the job's
   documents show. The full score stays as the second column.
2. **The tag** (`python -m evals.drawn`), on every firm line of the work jobs, never the holdout:

```mermaid
flowchart LR
    firm["firm line"] --> pick["pick pages<br/>model, up to 4"]
    scan[("job scan only<br/>transcripts, page list, specs")] --> pick & tag & find
    pick --> tag["tag, 3 votes, remembered<br/>drawn / not_drawn / unsure"]
    tag -- not_drawn --> find["find check<br/>second prompt, wider pages<br/>3 votes"]
    find -- any find --> unsure["unsure"]
    tag & find & unsure --> out[("drawn-tags.json<br/>beside the ideal set")]
```

   - Blind to every draft and key set: the model reads only the scan (page readings, page list, specification items).
   - drawn: page and the words on it; not drawn: pages searched; unsure: a hint, or a page not read.
   - **Error check:** each not-drawn line goes again to a second prompt that tries to find it on wider pages
     (the line's word matches over every page reading). Any find makes it unsure.
   - **Unsure counts as drawn** in the headline (conservative).
3. `qty_compare compare --drawn`, `ledger add-qty --drawn` (column `drawn` = yes) give the headline; without the
   flag, the full score. The two are never mixed in one table row.

## Evidence so far (13 Dec)

| Job | Lines | Drawn | Not drawn | Unsure | Moved by the find check |
|---|---|---|---|---|---|
| F-007 | 56 | 30 | 14 | 12 | 0 |

- Cross-check with the F-007 deep dive (not the input): 12 of its 13 not-drawn lines agree (R22 came out unsure);
  R42 unsure, R56 drawn.
- Not yet: F-002, F-008, F-009, F-011, F-012 (runs stopped for the merge; answers saved), the baselines in both
  columns, McNemar on drawn lines.

## Risk

- The tag can be wrong. The find check and "unsure counts as drawn" lean towards keeping lines in the headline.
- Page picks may miss the page; the page list in the prompt lets the model answer unsure and name it.

## Consequences

- Rules register and the evals design doc get the headline rule when this is accepted.
- Every baseline is scored in both columns before any before/after is read on the headline.
