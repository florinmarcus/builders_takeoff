# 0048. Score each kind of firm line by its own test

Date: 2026-12-11. Status: **accepted** 2026-12-11 by Florin: "I'm with you. Yeah, let's do that." Builds on ADR 0030
(NRM 1 is the procedure; coverage is the headline) and ADR 0034 (eval numbers in git). Changes what the headline
counts; the judge's verdicts (same, covers, none) stay as they are.

## Context

The judge treats every firm line alike: is there a line of ours for it, and is the number close? Reading the firm's
whole workbooks (11 Dec, experiment E11) showed four kinds of line:

1. **Measured**: a quantity in m, m2, m3, t or nr ("facing brickwork 237 m2").
2. **Package**: work priced as one ("form opening 6 m with steel beam: item", "kitchen: item"). One package is often
   many of our lines. No quantity to compare.
3. **Allowance**: a provisional sum or "allow for": money held for work not yet designed.
4. **Running the job**: scaffolding, site set-up, management, fees, insurance, design. Not on any drawing.

Kinds 3 and 4 counted as misses when our draft, made from drawings, did not have them. Kind 2 was paired one to one,
which fails by design. On F-002 (54 of 74 lines "item") and F-009 (55 of 99) this put the two jobs last on coverage
(69%, 74%) while their measured lines were fine. Some packages have measuring behind them in the firm's own
calculation sheets; those were read into the ideal set (golden v2, F-002 and F-009) and are now kind 1.

## Decision

```mermaid
flowchart LR
    ideal[("ideal line")] --> k["kind, once, cached<br/>(rules first, model for 'item' lines)"]
    k --> m["1 measured:<br/>covered + quantity by group"]
    k --> p["2 package:<br/>covered (covers counts)"]
    k --> a["3 allowance:<br/>reported, not scored"]
    k --> r["4 running the job:<br/>left out"]
    m & p --> h["headline: coverage<br/>on kinds 1 and 2"]
```

- Every ideal line gets a kind. Rules decide where they can: a measured unit with a quantity is kind 1 unless its
  words say provisional or allow; "weeks" is kind 4; "ps", "prov sum" and "allow" are kind 3. A model decides the
  "item", "sum" and blank-unit lines (`evals/prompts/line_kind.v1.md`), cached beside the ideal set
  (`kind-tags.json`, laptop), like the NRM 1 tags.
- **Headline:** coverage on kinds 1 and 2 together. Reported beside it: coverage of kind 1, of kind 2, the count of
  kind 3, and the count of kind 4 left out. Quantities stay on kind 1 only (same pairs, and totals by group).
- The ledger keeps the old coverage column, so the series is not broken; the new numbers go in new columns.
- Where a firm number rests on information the drawings do not hold (site-measured heights), it is a question for
  the estimator, not our error. Tagging that source is not automatic yet (parking lot).

## Consequences

- Coverage stops falling for money and site lines a drawing cannot show; packaged summaries (F-002, F-009) are
  scored on the same footing as full bills.
- The kind tags are a model's judgment: shown to Florin before they count, and a tag change is a break in the series.
- Tuning still never uses the holdout; the holdout gets the same tags at the next milestone.
