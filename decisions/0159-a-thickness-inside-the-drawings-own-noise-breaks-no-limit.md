# 0159. A thickness inside the drawing's own noise breaks no limit

Date: 2026-12-29. Status: **accepted** (the manager's ruling, 29 Dec 2026; Florin is told on 30 Dec).
Brief: [W1.354](../requirements/briefs/W1.354.md). Design: [inside the drawing's own noise](../architecture/design/bim-model.md#inside-the-drawings-own-noise).

## Context

Check 2 refuses a wall outside its range at a hair: P-009's first floor lost half a study for a wall measured 49.74 mm where the least is 50. The same sheet draws other walls at 50.27 mm.
Counted on 46 saved readings of ten houses, 2,270 walls offered: those within 1 mm of a limit that applies to them are nearly all on that house, and three walls at 49.74 mm are all that check 2 refuses.

Every PDF rounds its lines to a grid. The step, measured on each sheet, in mm on the building: P-009 0.53; F-012 1.06; P-003 1.76; F-005, F-011, P-012 2.12; F-007, F-009, P-014 4.23; P-011 none that can be told.
So no one number of mm fits all sheets.

## Decision

1. A measured thickness breaks a limit only when it is outside by more than one step of its own sheet's grid. Code measures the step.
2. The limits stay as they are. No step measured: no tolerance, as before.
3. The validator caps it at 5 mm, just over the largest step seen: a guess.
4. Such a wall is held as `assumed`, with the one question a storey that uneven walls have ([ADR 0155](0155-a-slightly-uneven-wall-is-held-assumed.md)).
5. The thickness limits only. No other check, and no printed or judged thickness.

It is about how we measure, so the manager ruled it; it says when a measurement cannot show that a limit is broken.

## Consequences

- Adds to [ADR 0094](0094-route-builds-a-bim-model.md), D17, check 2, whose limits stand.
- A line pair that is no wall and measures just under a limit is held too, with a question.
- Check 6 does not know the step yet (P592).
