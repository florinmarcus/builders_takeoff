# 0137. Holes in floors and ceilings go by NRM 2, not by a question

Date: 2026-12-29. Status: **proposed**, by the manager's brief. It rests on Florin's words of 29 Dec 2026, told to us by the manager: we go by the standards, show the builder how
we measured, and then discuss it.
Brief: [W1.313](../requirements/briefs/W1.313.md). Design: [holes in floors and ceilings](../architecture/design/measuring.md#holes).

```mermaid
flowchart LR
    m[("BIM model:<br/>every hole held")] --> q["plain quantities:<br/>every hole off"] --> n{"NRM step: 1 m2 or less,<br/>and at no side of the room?"}
    n -- yes --> i["left in, and said"]
    n -- no --> o["off, and said"]
```

## Context

The list took every hole it knew off, however small, and asked whether the floor runs on under a lift. NRM 2 (3.2.1 and section 28) settles both by the hole's size and place.

## Decision

1. One rule for stairs, lifts and voids, on floors and ceilings: a hole of 1 m2 or less inside the area stays in; a larger one, or one at the edge, comes off.
2. The rule lives in `bim/joblist/nrm.py` and is handed to the list. The BIM model and the plain quantities do not know it.
3. A space with no floor whose outline is known, not guessed, opens the ceiling under it, with no question, where the sheet prints what it is inside that outline: a lift,
   a void, or a stair on the top storey read. The AI's label alone will not do: on a real plan it called three gaps between walls a void, and 1.01 m2 came off two ceilings wrongly.
4. No outline and no size: the number stays, with its doubt and the reason. An answer "there is a hole" does not make it sure.
5. Our readings, where the standard's words leave it open: "at the edge" is within 10 mm of a side of the room; a hole over two rooms is judged by its whole size, and is at the edge of both.

## Consequences

- A stair, a lift or a void with no word printed in it keeps its question: more questions than by the label, and no silent error from it.
- Questions ask what is there, never how to measure it.
- An old answer to a question that an outline now settles is read, and changes nothing.
- A stair on the top storey read is taken to come from below. If it only goes up to a storey nobody gave us, the ceiling under it is too small and no question says so; the line does say what came off.
- Walls still lose every hole of known size (P248).
