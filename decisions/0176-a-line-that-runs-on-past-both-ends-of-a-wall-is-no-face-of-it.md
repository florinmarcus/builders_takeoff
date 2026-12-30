# 0176. A line that runs on past both ends of a wall is no face of it

Date: 2026-12-29. Status: **proposed** (the manager set the rule; Florin has not been asked).
Brief: [W1.379](../requirements/briefs/W1.379.md). Design: [faces on one drawn line](../architecture/design/bim-reader-job.md#faces-on-one-drawn-line).

## Context

The face of a wall that code finds is moved out to a line drawn close along it, as plaster is. One house (P-011) has its site's boundary drawn 24 to 64 mm outside a wall. The wall's face went on to it: 300 mm drawn,
324 and 364 mm held.

## Decision

A line that runs on past both ends of the wall's own drawn line, by more than any wall is thick (600 mm), is not taken as its plaster. At one end only, it still is.

Not taken: the line's colour. The boundary is red there, but a sheet in one colour would not be helped, and a coloured face would be lost.

## Consequences

- The wall is held at 300 mm on both floors, in both readings.
- A first try, with 1.6 mm on paper in place of the 600 mm, dropped a real face on another house (F-005): a face runs on through the wall that crosses its end. That is why the limit is a wall's thickness.
- One house needed it. A short leaf found in a long wall can still be read wrongly (P780).
