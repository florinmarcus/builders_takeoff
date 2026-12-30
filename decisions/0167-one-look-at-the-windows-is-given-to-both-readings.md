# 0167. One look at the windows is given to both readings, and is never two that agree

Date: 2026-12-29. Status: **accepted** (the manager, for W1.368; it holds for the windows of W1.389).
Design: [windows on the list](../architecture/design/quantities.md#windows).

## Context

The list is made from two readings of the walls, and is sure where they agree. The windows are looked for once a floor, on the first reading's walls. The second reading has none.

## Decision

1. The one look is given to both readings. Each window goes on the outside wall that stands at its place.
2. A line that rests on it says so, and is never sure because the two readings agree.
3. Windows are grouped by size, their tags in the note.
4. No answer takes a window off. Outside doors of the same look wait for a piece of their own.

## Consequences

- The alternative, the windows on the first reading only, would ask about every window: "the second reading did not find it". It would say nothing true.
- No line with a window is clear until there is a second look (P892).
