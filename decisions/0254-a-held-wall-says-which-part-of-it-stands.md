# 0254. A held wall says which part of it stands, by the old plan

Date: 2027-01-01. Status: **proposed**; accepted when its pull request is merged. Brief: [W1.529](../requirements/briefs/W1.529.md). Design: [which part of a wall stands](../architecture/design/bim-model-inside.md#which-part-stands).

## Context

On a refurbishment the draft counts every wall as new work. A try laid the old plan of a floor over the new one ([ADR 0253](0253-old-walls-from-new-by-laying-the-old-plan-over-the-new.md)). Two of its three marks were missed: it fitted on 8 of 11 floors, where 9 were set, and left 31% not clear, where 25% were. The third held: 98.7% of what it called was right. The product owner looked at the misses, where it says that it does not fit and calls nothing, and said yes to walls only, with four conditions (ticket 372, 1 Jan 2027).

## Decision

1. The BIM model holds, beside each wall, its parts from start to end: stands, new, or not clear, and the old sheet they are from. The validator refuses parts that do not make up the wall.
2. It is a record of its own. `Wall.status` is not written: it decides how thick a wall may be, so it would let walls in or out and move lengths.
3. The rule is that of the try, with no number changed. The product has its own code for it, in small functions, and a test holds the two together.
4. A floor that does not fit gets no part at all, and says why.

## Not chosen

- **The wall's `status`**: one word for a whole wall, and it bears on what is held.
- **Three walls in place of one**: every length, room and corner that stands on the wall would change.
- **A better rule now**: the floors of the try are known, so a number tuned on them would prove nothing.

## Consequences

- A job with no old plan is as it was.
- Right or wrong on a job that was not in the try is not known.
