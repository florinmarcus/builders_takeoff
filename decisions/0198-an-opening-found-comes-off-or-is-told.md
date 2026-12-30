# 0198. An opening found in an outside wall comes off its area, or is told

Date: 2026-12-30. Status: **proposed** (ordered by the manager; Florin has not been asked).
Brief: [W1.435](../requirements/briefs/W1.435.md). Design: [the table](../architecture/design/quantities.md#openings-in-outside-walls). Adds to [ADR 0163](0163-how-high-an-outside-wall-is-taken.md).

## Context

The area of the outside walls less their openings was built before the list held windows. When both met, rules were added one at a time, and a garage door the look at the openings had found was neither taken off nor told.

## Decision

- Every way an opening meets its wall is one row of a table in the design, with one result and a test: it comes off, its wall waits, or it is asked about. What was found and does not come off is told, on the net line or, where that cannot stand, on the gross one.
- An opening taller than the stretch of wall it stands in: that wall alone waits, never the storey, and the opening keeps its size. Doors and windows by one rule.
- A sill nobody read holds no area back: how high an opening sits changes no area.
- An outside door or open way that only the look at the openings found is asked about, and not counted yet.

## Not chosen

- Cutting a tall opening off at the height of the wall: it hides a wrong height.
- A net area for only the walls whose openings are all known (W1.433): on two known houses most of it stood in walls with a door we had lost.

## Consequences

More questions on the net line, at most two a storey. The rule for tall openings has never fired on a real house. An opening that both steps missed is told by no rule: the line gives only the number of walls with none, and their metres.
