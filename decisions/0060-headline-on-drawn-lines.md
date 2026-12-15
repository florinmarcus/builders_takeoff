# 0060. Headline score on the firm lines the documents show

Date: 2026-12-13. Status: **accepted** (Florin decided, 13 Dec 12:14: the drawings-only score is the headline). Decisions 1 and 3 superseded in part by
[ADR 0073](0073-score-on-the-drawings-only-golden-set.md) (15 Dec 2026): no full score at all.
Builds on ADR 0030 (scores), ADR 0033 and 0036 (compare), ADR 0052 (count once). Experiment E81.

## Context

- Our draft reads only the drawings and the job's documents; usual items are the estimator's, at review. The firm's
  take-offs also hold usual items and work agreed later, which no drawing shows. Those lines count against every
  route alike and hide real gains.
- The earlier plain-code tag (`evals/drawing_tags.py`) is built from the key sets, so it is not blind to our route.

## Decision

1. **Headline = drawings-only score**: quantity right and money right (pair judge, count once) over the firm lines a
   drawing or the job's own documents show. **The full score** (every firm line) **is the second column**, because
   a tag can be wrong.
2. **The tag** (`python -m evals.drawn`), on every firm line of the work jobs, never the holdout:

```mermaid
flowchart LR
    firm["firm line"] --> pick["pick pages<br/>model, up to 4, remembered"]
    scan[("job scan only<br/>transcripts, page list, specs")] --> pick & tag & find
    pick --> tag["tag, 3 votes, remembered<br/>drawn / not_drawn / unsure"]
    tag -- not_drawn --> find["find check<br/>second prompt, wider pages<br/>3 votes"]
    find -- any find --> unsure["unsure"]
    tag & find & unsure --> out[("drawn-tags.json + drawn-memo.json<br/>beside the ideal set, laptop")]
```

   - Blind to every draft and key set: the model reads only the scan (page readings, page list, specification items).
   - drawn: the page and the words on it; not drawn: the pages searched; unsure: a hint, or a page it was not given.
     No majority of the 3 votes is unsure.
   - **Error check:** each not-drawn line goes to a second prompt (`drawn_find.v1`) that tries to find it, on wider
     pages (its word matches over every page reading, plus its picks). Any find of the 3 votes makes it unsure.
   - **Unsure counts as drawn** in the headline (conservative: a doubtful line stays in).
3. `qty_compare compare --drawn` (McNemar on drawn lines), `ledger add-qty --drawn` (column `drawn` = yes) and
   `money_right` (keep set) give the headline; without the flag, the full score. The two never share a table row.
4. Prompts are versioned files; a changed prompt is a new version, and the memo key holds the prompt's hash, so
   every line is asked again.

## Evidence (13 Dec, hg-golden-v3, sonnet, 3 votes)

| Job | Firm lines | Drawn | Not drawn | Unsure | Moved to unsure by the find check | Measured lines in the headline |
|---|---|---|---|---|---|---|
| F-002 | 75 | 14 | 45 | 16 | 1 | 6 of 22 |
| F-007 | 56 | 30 | 14 | 12 | 0 | 42 of 56 |
| F-008 | 50 | 16 | 23 | 11 | 0 | 27 of 50 |
| F-009 | 101 | 23 | 62 | 16 | 1 | 23 of 50 |
| F-011 | 553 | 430 | 26 | 97 | 7 | 417 of 420 |
| F-012 | 174 | 117 | 26 | 31 | 8 | 105 of 110 |

- Cross-check with the F-007 deep dive (not the input): 12 of its 13 not-drawn lines agree (R22 came out unsure);
  R42 unsure, R56 drawn.
- Baselines in both columns, McNemar by line (count once): see E81 in the experiment log. On drawn lines, sm vs
  rung 4 (v13e) is worse (lost 97, won 76, F-007 10/1 beyond its noise 7); on all lines it was no clear change
  (104/77, p 0.053). Rung 5 (v13f) and hg12 against sm: no clear change in either column.

## Risk

- **The tag can be wrong.** 30 of the 83 measured lines tagged not drawn are right in at least one baseline draft.
  Most are the old route's usual items (F-007 R18 to R27, as the deep dive said), but some are found by drafts of
  every route (F-007 R4 and R29, right in 8 drafts each): likely tag misses. Tags are never mended by hand from
  our drafts (that would end the blindness); parking lot P146.
- Page picks may miss the page; the page list in the prompt lets the model answer unsure and name it.
- On small jobs the headline rests on few lines (F-002: 6), so a job's share moves a lot per line.

## Consequences

- Rules register row "Headline: drawings-only", the evals design doc and the method page carry the rule.
- Every before/after reads the headline first and the full column second; a change is kept on the headline's
  verdict (ADR 0033, 0036) with the full column as a guard.
- A new job is tagged before it is scored on the headline.
