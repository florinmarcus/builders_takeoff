# 0146. An open ring is cut another way; the check that it closes stays as it is

Date: 2026-12-29. Status: **accepted** (the manager, with PR #255).
Brief: [W1.331](../requirements/briefs/W1.331.md). Design: [the ring shut](../architecture/design/bim-reader-job.md#the-ring-shut),
[the outer face](../architecture/design/bim-model.md#the-outer-face-w1331).

```mermaid
flowchart LR
    open["outside walls,<br/>ring open"] --> cut["cut another way:<br/>corners to the outside walls,<br/>a thicker stretch as wall and pier"] --> judge{"walls-close,<br/>10 mm, unchanged"}
    judge -- "one ring" --> keep["kept, and listed"]
    judge -- "not" --> back["nothing changed,<br/>open ends named"]
```

## Context

On ten known floors read twice, the ring round the building closed on 3 and on 2. Most open ends had two causes: a wall inside the house was read right into the
corner, or a wall gets thicker on a stretch, so its middle line steps. In both the drawing itself is shut. To accept a step in `walls-close` was refused on 26 Dec 2026: it would weaken the check.

## Decision

1. The reader cuts the same walls another way and asks the unchanged check. All or nothing: a floor that still does not close keeps every wall as it was.
2. At a corner the outside walls go first. An inside wall there is cut back to their inner side. What an outside wall has past the corner, inside the ring, becomes an inside wall.
3. A short stretch thicker than the wall in line with it, one face straight on, is held as that wall at the thinner thickness and a pier beside it.
4. Two walls set apart get a return only where an inside wall already stands at the joint, on that wall's own two faces. With nothing drawn there, the ring stays open.
5. The outer face's area runs from corner to corner of the outer face; where the thickness changes the return goes with the thicker wall. A wall with no top read has no area, and is named.

Point 3 departs from the brief as first written (faces stay on their drawn lines). The manager agreed on 29 Dec 2026, and the brief says so.

## Consequences

- One face of a thicker stretch is held off its drawn line, on the line of the wall beside it. The pier keeps the rooms as drawn.
- A projection on the outside is not in the outer length or the outline. It is listed with length and depth for a person to add.
- Every closed ring still passed the old check, so a floor's double check means what it meant.
- **The mark of 7 floors in 10 is missed in the second reading**: 7 and 6 close, from 3 and 2. The manager accepts the piece in spite of it: no closed ring is wrong (13 readings of 13 within 5%), and every floor that stays open says so.
- A space that outside walls shut beside the house, a porch's parapet, still leaves the ring open. A rule for it was built and taken out: it helped one floor, and was tuned after seeing that floor (P460).
