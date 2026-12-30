# 0168. An outside door traced as a thin wall is a wall as thick as its neighbours, all opening

Date: 2026-12-29. Status: **proposed**, by the manager's ruling.
Brief: [W1.369](../requirements/briefs/W1.369.md). Design: [a wall that is all opening](../architecture/design/bim-reader-job.md#all-opening).

```mermaid
flowchart LR
    t["a thin traced piece,<br/>80% or more of it opening"] --> n["as thick as the walls<br/>it ends on"] --> w["one wall, assumed,<br/>one question"] --> r["the ring can close;<br/>the room stops at it"]
```

## Context

Of 266 outside pieces on 17 readings, three are doors held as walls: one at the back of a porch, 51 mm thick, and one between two walls in line, 180 mm thick, in both readings. The first is refused by the list and opens the ring; the room runs on under the second.

## Decision

1. The piece is replaced by a wall on its own line, as thick as the thinner of the two walls it ends on. In line: on their faces. Across: from its own inner face out.
2. The wall is assumed and asked about. The openings step holds the opening.
3. It needs the openings, so the walls are built a second time after them, with no AI call.
4. An open porch is never floor.

## Not chosen

- **Two rules**, one for each place: one says both.
- **Letting the list hold a thinner wall**: the wall over the door is as thick as the house's, and the room would still run too far.
- **Reading the openings before the walls**: an opening is a place in a held wall.

## Consequences

- A reading has one more code step at its end.
- A room beside such a wall is no longer sure: its floor rests on a guess of up to a wall's thickness.
