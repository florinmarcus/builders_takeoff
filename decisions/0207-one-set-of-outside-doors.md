# 0207. One set of outside doors, joined by place

Date: 2026-12-30. Status: **proposed** (the manager said go on 30 Dec). Brief: [W1.447](../requirements/briefs/W1.447.md).
Design: [one set of outside doors](../architecture/design/bim-reader-job.md#one-set-of-outside-doors-w1447).

## Context

Two steps see outside doors. The windows' step finds each by its two sides in the wall. The doors' step holds one only by a printed tag that its door schedule knows. The list reads the doors' step alone, so 26 of 37 outside doors on five known
houses were found and not held. On four planning houses, which print no tags, it was all 11.

## Decision

- The doors' step takes in the windows' step's outside and garage doors and hands on one set. The list does not change.
- Same wall and overlapping openings are one door. The doors' step's own stands, with its tag and size.
- One that nothing overlaps is held: by its own printed size, else as wide as drawn, assumed, with one question.
- Near and not overlapping, both are held and both are asked. No door is dropped to make the count look right.

Not taken:
- **the list joins the two looks**: it would then hold two ways to be one door, and the second reading would need a third;
- **one door by its tag**: a tag may name a type, and may be printed twice;
- **near is the same**: two doors side by side are common, and a dropped one is silent;
- **a front wider than some width is no door**: a sliding door of 4 m and more is common. The question says it may be a front.

## Consequences

- An outside door with no tag is always a question. A glazed front the AI calls a door comes off the wall as a door, and its question says so.
- The windows' step now runs before the doors' step. Without its file nothing changes.
- Open ways in outside walls are still not on the list (P1200).
