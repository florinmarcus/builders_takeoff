# 0167. One look at the openings is given to both readings, and is never two that agree

Date: 2026-12-29. Status: **accepted** (the manager, before the run of W1.368).
Design: [windows and outside doors on the list](../architecture/design/quantities.md#windows).

## Context

The list is made from two readings of the walls, and is sure where they agree. The windows and outside doors are looked for once a floor, on the first reading's walls. The second reading has none.
Some outside doors are found by the inside doors' step too, so one door can come twice.

## Decision

1. The one look is given to both readings. Each opening goes on the outside wall that stands at its place.
2. A line that rests on an opening only that look found says so, and is never sure because the two readings agree.
3. An opening both steps found is held once: the openings' step says what it is and where; each side of its size comes from the step that knows it better; the doubts of both stay. A door in one and a window in the other is a question.
4. Windows and open ways are grouped as outside doors are: by kind and size, the tags in the note.

## Consequences

- The alternative, the openings on the first reading only, would ask about every window: "the second reading did not find it". It would say nothing true.
- No line with a window is clear until there is a second look (P700).
