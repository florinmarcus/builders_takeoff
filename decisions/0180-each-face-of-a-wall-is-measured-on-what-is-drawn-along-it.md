# 0180. Each face of a wall is measured on what is drawn along it

Date: 2026-12-29. Status: **proposed** (the manager set the rule; Florin has not been asked).
Brief: [W1.383](../requirements/briefs/W1.383.md). Design: [walls curved on one face](../architecture/design/bim-reader-job.md#walls-curved-on-one-face).

## Context

A traced wall was measured on two straight lines, or on two arcs round one centre ([ADR 0151](0151-a-line-on-nothing-cuts-no-room-and-a-curved-wall-is-short-straight-ones.md)). A round stair boxed in square has one of each. On F-005's second floor
such a wall was refused, and a bedroom, a landing and an ensuite were read as one space of 59.6 m2.

## Decision

Each face is measured on what is drawn along it, line or arc; the two need not be the same kind. The wall is held as short straight pieces, each with its own two parallel faces at the average depth of its stretch, all
assumed, with one question for the wall. An arc counts as a face only when it goes over smoothly into a held wall's face at both its ends.

Not taken:
- a wall in the BIM model whose faces are not parallel: the check is Florin's (ADR 0094, D17), and this needs no change of it;
- the grey fill between the faces as the sign: many sheets have none;
- a pier with the exact shape: it has no faces to plaster, so the wall's metres would be lost.

## Consequences

- The three rooms stand apart in both readings.
- Counted on 151 refused traces of 58 saved readings: one house has such walls.
- One side of a box is 11 to 27 pieces (P821, P513).
