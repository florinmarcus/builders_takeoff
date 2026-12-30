# 0197. A room outlives a wall that is not held

Date: 2026-12-30. Status: **proposed** (the manager set the rule; Florin has not been asked).
Brief: [W1.417](../requirements/briefs/W1.417.md). Design: [a room on a wall that is not held](../architecture/design/quantities.md#a-lost-wall).

## Context

The list builds the BIM model again from a saved reading, and may refuse a wall the reading held. A room's side then fell back to the reading's number for that wall. In the BIM model that number was the next wall's, so the room was measured against a wall elsewhere and refused.
On one known floor three rooms, 37.01 m2, were lost by one wall 51 mm thick. The question said only that "something here" may be a room.

## Decision

1. A reading's wall number never names a wall in the BIM model. A side whose wall is not held goes by the held wall that runs there, within 10 mm, or else is `other`: a thing drawn there.
2. The room is offered to the BIM model like any other, and where it is held the question on the lost wall is about it too.
3. But a space with no name, along over 10 mm of a refused outside wall, is not held, as before (W1.299).
4. A room not held, whoever refused it, is asked about by its name, its m2 as read (where the reading saved it) and why, and is named under "not measured".

The validator is not changed.

## Consequences

- Rooms that were lost are in the totals, as a question. A total that was too low goes up; it was a question before and is one still.
- A thing refused as an outside wall that was none, beside a named space, closes that space now. The question on that wall is about that room too, but its words do not say that the refused thing closes it (P1111).
