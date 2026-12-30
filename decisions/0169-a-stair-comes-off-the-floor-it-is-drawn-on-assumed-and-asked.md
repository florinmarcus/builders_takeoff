# 0169. A stair comes off the floor it is drawn on, assumed and asked

Date: 2026-12-29. Status: **proposed**, by the manager's brief. Briefs: [W1.372](../requirements/briefs/W1.372.md), [W1.393](../requirements/briefs/W1.393.md). Design: [a stair drawn in a room](../architecture/design/quantities.md#stair-opening).

```mermaid
flowchart LR
    a["a stair drawn<br/>in a room"] --> c{"sure of its outline, and<br/>no room under it?"}
    c -- yes --> h["off that room's floor,<br/>assumed and asked"]
    c -- no --> q["a question on the room,<br/>nothing off"]
```

## Context

Halls and landings were counted as all floor, some with no question. The code that finds stairs is right on the houses it was mended on and not tried on new ones, so no quantity was to read it.

## Decision

1. One exception: the floor a stair takes off the room it is drawn in, on any storey. Always assumed and always asked about, also where the stair is sure.
2. It is read on that floor's own plan, as far as it is drawn. No other floor is looked at.
3. A stair not sure takes nothing off, and its room gets the question.
4. A room under a stair keeps its floor (Florin). That the steps come off the floor they stand on is our measuring page's rule; the manager asks Florin to confirm it. Where the outline may lie over one, nothing comes off and it is asked.

5. Rooms and stairs that touch are one group and get one question that names every area. Two questions on one room showed one area each, and a yes to one left the other unseen.
6. Where a stair starts, only its drawn steps up to the break line are no floor; where it arrives, the whole opening is. A stair that runs on past its break line where it starts, or shows none, is asked and not taken whole.

**Weighed:** only the floor above loses the opening, and only with one sure stair there and a sure one below. It left the ground halls and every middle landing as they were: of 15 upper floors 7 lost an opening.

## Consequences

- No hall in which the stairs step finds a stair is silent. One it does not find is no better than before.
- A wrong outline is a number taken off with a question on it, not a silent one.
- It goes in only if the tester finds that the gross error falls and rises on no house.
