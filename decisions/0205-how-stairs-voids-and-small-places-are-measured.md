# 0205. How stairs, voids, roofs and small places are measured

Date: 2026-12-30. Status: Florin's rules **accepted** (29 Dec); the manager's **proposed** (Florin has not been asked).
Brief: [W1.439](../requirements/briefs/W1.439.md). Design, each rule in full: [measuring](../architecture/design/measuring.md#stairs-voids-and-roofs).

## Context

NRM 2 says what is measured, not where a room ends at a bay window or who has the ceiling over a well. Our readings and our own reference measured such places each its own way, so a score could show a fault where only the rule was missing.

## Decision

**Florin's**, given on pictures of real plans:
- one staircase for each floor climbed, all its runs together;
- a room under a stair keeps its floor;
- under a sloping roof the whole floor counts, wall to wall;
- the strip under a bay window's glass is no floor;
- the floor of fitted wardrobes counts.

**The manager's**:
- what one staircase, one lift and one void are, and that a hole is judged by its whole size;
- the ceiling over a well counts once, on the storey where the well ends; a room open to the floor above has no ceiling under the opening;
- which printed words make a space a room; a word we do not know is asked about;
- a dormer's recess is floor; a roof light comes off its own room's ceiling;
- walls beside an open hall, under a landing, a stair or a roof; screens and piers apart. Once built, the first two take the place of [ADR 0164](0164-a-wall-with-one-known-side-takes-that-sides-height.md) there; till then it stands;
- an opening taller than its wall keeps its size. [ADR 0177](0177-a-printed-door-wins-over-an-assumed-wall-height.md) stands whole, and so does [ADR 0198](0198-a-roof-light-is-a-hole-in-its-own-room-s-ceiling.md) on roof lights.

## Consequences

- The reference for the known houses was put right by these rules, with the old and the new score both shown.
- Not all of it is built. The page says which part is not: the ceiling over a well, and walls beside an open hall or under a landing.
