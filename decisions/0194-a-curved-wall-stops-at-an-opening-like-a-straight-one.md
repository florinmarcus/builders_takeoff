# 0194. A curved wall stops at an opening, like a straight one

Date: 2026-12-30. Status: **proposed** (the manager set the rule; Florin has not been asked about this page).
Brief: [W1.413](../requirements/briefs/W1.413.md). Design: [curved walls](../architecture/design/bim-reader-job.md#curved-walls). Changes one point of
[ADR 0151](0151-a-line-on-nothing-cuts-no-room-and-a-curved-wall-is-short-straight-ones.md).

## Context

A curved wall was held from the first drawn end to the last, over any opening up to 2 m. So an open way in it was held as solid wall: it parted a room that is one, both halves came out sure, and nobody was asked. A straight wall in two
traces stops at each side of the opening, and the AI says what stands in the gap.

## Decision

A curved inside wall is held from drawn end to drawn end. An opening as wide as a narrow door's leaf or more, with neither face drawn across it, is a gap between two stretches of the wall, and the AI's word for it does what it does in a
straight wall. Where the wall is said to run on, it does so along its own arcs, assumed and asked about.

Not taken:
- joining the two sides at every such gap with no door: that is Florin's answer, but for straight walls too, and it waits for the doors (P612);
- the same for an outside wall: an opening there is a window or a door, and a ring left open loses the whole outside.

## Consequences

- An open way the AI calls "open between rooms" still parts two names, by a line of ours, as in a straight wall; it is now assumed and asked about.
- A door in a curved wall is now a gap the AI must label: the wall over it is assumed, not sure, and it is one question more.
- No curved wall of the known readings has an opening, so none of them changes, and none shows the gain.
