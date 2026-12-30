# 0191. What is behind an outside wall is a step of its own, on walls already held

Date: 2026-12-30. Status: **proposed** (the shape is the manager's; Florin has not been asked).
Design: [what is behind an outside wall](../architecture/design/roof-space.md). Before it: [ADR 0189](0189-a-floor-that-may-stand-in-the-roof-is-asked-about.md).

## Context

A wall with the roof space behind it shuts its floor as an outside wall does, and is no outside wall to build. The reading has one word for both. No measure of the wall itself parts them, so somebody has to look.
Asking in the prompt that traces the walls would make every reading new, and need the whole reading proved again.

## Decision

1. Two facts are held apart: that a wall shuts its floor (as now), and what is behind each stretch of it (new).
2. A step of its own asks the second, by id, on walls already held, and only on floors that may stand inside the roof.
3. Two blind looks. A number moves only where both agree and no sign of the drawing speaks against them. All else stays in the outside length and is asked about.

4. **It waits for Florin.** What the looks say is read by eye, and moves two lengths. That goes beyond [ADR 0121](0121-a-first-whole-list-on-a-known-house-before-heights.md), point 4 (a trial for F-007 only), and
   [ADR 0131](0131-heights-read-by-eye-on-any-house.md), which lifted it for heights alone. Until his yes the step runs for its marks and for no firm's list.

## Consequences

- Old readings are used as they are; the step is judged by itself.
- One more element in the BIM model. A BIM model without it stays valid.
- Two more AI calls for each attic, none for other floors.
