# 0083. Target: 100% of lines and money within 10%

Date: 2026-12-15. Status: **accepted** (Florin decided, 15 Dec: "It has to be 100%. We're targeting 100% within
10%."). Supersedes [ADR 0075](0075-target-85-within-10.md) (target 85%, aim 100%). The bands (ADR 0074), the
drawings-only set (ADR 0073) and the compare verdict band (within 10%, ADR 0075 point 3) stay. Item W1.68.

## Context

- ADR 0075 set the target at 85% of drawings-only firm lines and of money within 10%, with an aim of 100%.
- Florin, 15 Dec: the target is the aim. 100% within 10%, no lower bar.

## Decision

```mermaid
flowchart LR
    b["bands per firm line<br/>(ADR 0074)"] --> t{"within 10%<br/>lines and money"}
    t -- "100% across work jobs" --> ok["target met"]
    b --> v["qty_compare verdict:<br/>McNemar within 10%"]
    b --> s["within 25%, 50%:<br/>printed beside it"]
```

1. **Target: 100% of the drawings-only firm lines within 10%, and 100% of his money within 10%**, means across the
   work jobs. The ledger writes it as "100% within 10%" (`evals/ledger.py` `TARGET`).
2. No separate aim: the target and the aim are the same.
3. **The compare verdict stays on within 10%** (`evals/qty_compare.py` `VERDICT_BAND`), lines and money. A rung is
   still kept on McNemar (AGENTS.md rule 7), not on reaching the target.
4. ADR 0075's body is not edited; its status line names this ADR.

## Consequences

- Every firm line short of within 10% is a gap to the target; none is accepted as "good enough".
- Nothing in the code changes but the ledger's target text; scores, bands and verdicts are computed as before.
