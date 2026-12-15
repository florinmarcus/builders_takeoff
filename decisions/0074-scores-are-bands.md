# 0074. Scores are bands, by number only

Date: 2026-12-15. Status: **accepted** (Florin decided, 15 Dec: one "quantity right" number within 25% is not
enough, and quantities are never exact). Builds on ADR 0053 (the ledger carries the counting mode), ADR 0073 (the
drawings-only set, which stays). Item W1.52.

## Context

- The headline was one number: the share of firm lines whose item group total is within 25% of the firm's. A line
  10% off and a line 24% off counted the same; a line 26% off counted the same as one ten times off.
- The words "right", "close", "rough", "wrong" hid the tolerance. A reader could not tell what "right" meant.

## Decision

```mermaid
flowchart LR
    m[("saved matches<br/>judge-flow.json")] --> g["item groups<br/>count once"]
    g --> b["judge_flow.bands<br/>|ours / firm - 1| per firm line"]
    b --> x["exclusive: <=10%, 10-25%, 25-50%,<br/>>50%, unit mismatch, not found"]
    b --> c["cumulative: within 10%, 25%, 50%<br/>of lines and of his money"]
    x & c --> l[("evals/scores.csv")]
    b --> mc["qty_compare: McNemar per band"]
```

1. **Every score is a set of bands.** Per firm line of the drawings-only set: |ours / firm - 1| on its item group's
   totals in his unit (the same groups and count-once rule as before; no new matching). Exclusive bands: <=10%,
   10-25%, 25-50%, >50%, unit mismatch (ours in the group, none in his unit), not found (nothing of ours, a line in
   no group, or a node judge's generic node). An edge (exactly 10, 25 or 50%) falls in the lower band. Cumulative:
   within 10%, within 25%, within 50%.
2. **By number only.** Never a word label ("right", "close", "rough", "wrong"). Always the band and the numbers,
   for example "within 25%: 29/46 = 63%".
3. **The ledger** stores per job per draft the count in each exclusive band and the cumulative shares, of lines
   and of his counted money (money within 10, 25, 50%). Old rows keep their one value, shown as "within 25%".
4. **Compare**: McNemar per cumulative band (within 10, 25, 50%), all bands reported. The verdict stays on within
   25% until Florin names the target band.
5. **Target**: 60% (Florin, 12 Dec) until Florin names the band for his new 85% aim. The ledger writes the target
   as "60%, band pending Florin", never a guess.

## Consequences

- Within 25% equals the old quantity right exactly, so the series does not break.
- A judge-flow.json saved before the bands gives within 25% only in compare; `qty_compare rescore` adds the bands.
- The older coverage compare (`evals.compare`, judge v2) is unchanged: it is a guard, not a quantity score.
