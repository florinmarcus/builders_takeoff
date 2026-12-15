# 0075. Target: 85% of lines and money within 10%

Date: 2026-12-15. Status: **superseded** by [ADR 0083](0083-target-100-within-10.md) (target 100% within 10%, Florin 15 Dec); was accepted (Florin decided, 15 Dec: "within 10%, we should be 100%. To be fair.").
Supersedes the target sentence of ADR 0074 (decision point 5, and the verdict band in point 4). The bands themselves
(ADR 0074) and the drawings-only set (ADR 0073) stay. Item W1.53.

## Context

- ADR 0074 made every score a set of bands, but left the target open: "60% (Florin, 12 Dec), band pending
  Florin", and the compare verdict on within 25%.
- Florin named the band on 15 Dec: within 10%. His aim is 100% within 10%; the target is 85%.

## Decision

```mermaid
flowchart LR
    b["bands per firm line<br/>(ADR 0074)"] --> t{"within 10%<br/>lines and money"}
    t -- ">= 85% across work jobs" --> ok["target met"]
    t -- "aim" --> aim["100%"]
    b --> v["qty_compare verdict:<br/>McNemar within 10%"]
    b --> s["within 25%, 50%:<br/>printed beside it"]
```

1. **Target: 85% of the drawings-only firm lines within 10%, and 85% of his money within 10%**, means across the
   work jobs. The ledger writes it as "85% within 10%" (`evals/ledger.py` `TARGET`).
2. **Aim: 100% within 10%** (Florin). The target is the bar a change is judged against; the aim is where we head.
3. **The compare verdict is on within 10%** (`evals/qty_compare.py` `VERDICT_BAND`), lines and money. McNemar on
   within 25% and 50% is still printed beside it, so a move between the outer bands is seen.
4. Replaces the 60% target (12 Dec). ADR 0074's text is not edited.

## Consequences

- A change that only moves lines from 10-25% to within 25% no longer wins the verdict; one that brings lines
  within 10% does.
- A judge-flow.json saved before the bands has no within 10%: compare says "no saved bands on every job: rescore"
  and gives no verdict until `qty_compare rescore` adds the bands.
- Old ledger rows keep their one value, within 25%; they are not measured against the new target.
