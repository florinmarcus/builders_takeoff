# 0153. An amount is scored net and gross; names are scored apart

Date: 2026-12-29. Status: **accepted** in its direction by Florin on 29 Dec 2026: "do you need the name of the room right? ... Why is that relevant?", "if we do total area expected, it might match by luck",
and "it's the way we eval right everywhere ... clearly set in our technical design". Points 3 to 6 are the manager's way to do it; Florin can change them.
Design: [what we measure](../architecture/design/evals-standard.md#what-we-measure).

```mermaid
flowchart LR
    o["one share of 'right' items"] --> why["mixed name and size;<br/>said nothing of how much,<br/>or which way"]
    t["one total"] --> luck["can match by luck:<br/>too much hides too little"]
    why & luck --> n["net and gross,<br/>names apart"]
```

## Context

The [first blind test](../architecture/results/blind-test.md) called a room right when its name was right and its area was within 5%. A name changes no square metre. A share of right rooms does not say how much floor is
wrong. A total does, but can match by luck: one new house came out 2% short with half its rooms more than 5% off.

## Decision

1. The amount is the main score. A name, a kind or a tag is scored apart.
2. An amount is reported as over, under and missed, and from them net and gross. A net is never given without its gross.
3. This holds for everything we measure or count, not for rooms only. Units are never added together.
4. Items within 10% is the headline share, within 5% beside it.
5. The house is the unit; every house is shown; known and new houses apart; a house not read counts as all missed.
6. Wrong with no question is always counted, whatever else is.

## Consequences

- The verdict of the first blind test does not move: its rule was fixed before it, and on area alone it says the same.
- No pass mark for net or gross is set here. A brief sets its own, before the work.
- `evals.reader_compare` and the judges do not print net and gross yet: P531. Until then a scorer adds them up by its own script and says so.
