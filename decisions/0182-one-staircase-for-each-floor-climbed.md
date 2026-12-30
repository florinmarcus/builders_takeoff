# 0182. One staircase for each floor climbed

Date: 2026-12-30. Status: **proposed** (one object for each floor climbed is Florin's rule, 29 Dec; the rest the manager settled on 30 Dec, and Florin has not been asked).
Brief: [W1.352](../requirements/briefs/W1.352.md). Design: [one staircase across the floors](../architecture/design/bim-reader-job.md#staircase).

## Context

Each run of a stair on each plan was found by itself ([0154](0154-every-row-of-treads-is-its-own-stair.md)), so a staircase drawn on two plans was there twice and none could be counted.
NRM counts staircases. How an upper plan stands on the lower one is not known (W1.353, parked), so place cannot pair them.

## Decision

1. A staircase is all the flights in one well that you climb without walking through a room. Half landings and split-level floors do not cut it; the number of flights stands beside it, and the words say that it may stop at a floor half way up.
2. Two plans show one staircase when the printed step numbers go on; else when the width is within 2 cm and the going within 5 mm; else only when one is left on each plan, and then with a question.
3. Where several fit, none is picked: as many are counted as the plan with fewer has, and which is which is a question.
4. Printed numbers that cannot be of one stair keep two apart, however alike.
5. The balustrade's length is a question with no number. With no printed number, steps are "about", assumed and asked, only where both plans draw as many lines within one, with the same turns; else they are not known, and asked.
6. A staircase is an element of the BIM model and enters through the validator, as every quantity must. One it refuses, and a run that is not sure to be a stair, was not measured or fits no other, is counted nowhere and asked about.

## Consequences

- The list has a new line, by the storey the staircase leaves, only where the stairs step was run on every storey. It takes nothing off a floor or a ceiling.
- The 2 cm and 5 mm are fitted on ten seen houses. Only a house not used can prove them.
- Two different stairs of one size on two plans are counted as one, with no question, if nothing else tells them apart.
