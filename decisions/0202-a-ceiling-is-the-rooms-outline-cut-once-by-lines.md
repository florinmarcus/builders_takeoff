# 0202. A sloping ceiling is the room's outline, cut once by lines

Date: 2026-12-30. Status: **proposed** (the manager's yes for step 1). Brief: [W1.424](../requirements/briefs/W1.424.md). Design: [a ceiling, cut once](../architecture/design/bim-model-ceiling.md). It takes the place of 0193, which was never
merged: there a ceiling was a roof of loose shapes laid in the room.

## Context

The first design (W1.412) held each part of a ceiling as a shape of its own, and measured by asking which part is nearest. Twelve faults were found in it, six by its own reviews and six by a fresh check. Most came from one thing: two shapes that
should share a side never quite do, so each measure had its own way over the gap. Areas were wrong and called sure.

## Decision

1. The input is **lines that cut the room**, by id. Not shapes laid in it.
2. The room's own outline is cut once, in one call. Nothing is added or cut later.
3. An edge is one object with two sides. A piece names its edges and has no corners of its own.
4. A line's end is moved by 50 mm at most, there and nowhere else, and each move is told. What does not fit is refused.
5. The cutting is shared with the one that finds rooms between walls, not copied.
6. Step 1 is the cut alone: no heights, no areas, no caller.

## Not chosen

- **Mending the first design.** Six rounds each closed a gap and opened another.
- **Shapes, moved to fit each other.** That is the same search by nearness, done earlier.
- **A library for shapes.** The BIM model needs none today, and it would round the points.

## Consequences

- The pieces add up to the room by construction, so that sum is no check on the reading any more. A missing line needs [checks of its own](../architecture/design/bim-model-ceiling.md#is-a-line-missing).
- A drawing with ends over 50 mm off is refused, where the first design gave a number.
