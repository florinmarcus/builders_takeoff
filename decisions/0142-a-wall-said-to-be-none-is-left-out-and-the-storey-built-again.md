# 0142. A wall said to be none is left out of the reading, and the BIM model is built again

Date: 2026-12-29. Status: **proposed**, by the manager's brief.
Briefs: [W1.319](../requirements/briefs/W1.319.md), [W1.327](../requirements/briefs/W1.327.md). Design: [a wall that is none](../architecture/design/questions.md#a-wall-that-is-none).

```mermaid
flowchart LR
    r[("saved reading")] --> w["the reading without the wall;<br/>spaces that touched it found again"] --> v{"the validator"} --> m[("BIM model")] --> l["the list"]
```

## Context

"Is it a wall?" had a "no" that changed nothing: the wall's lines stayed, and the rooms beside it stayed too small. A wall holds up more than its own line: the outlines of the rooms on both sides,
their ceilings, printed areas, and the questions about them.

## Decision

1. The wall leaves the saved reading, not the BIM model. The BIM model is built again through the validator, whose contract does not change. No "remove" call is added to it.
2. Only spaces that touched the wall are found again, by the code that finds every room (`regions.empty_regions`). All others stay as they were read, so their numbers cannot move.
3. Two rooms that run together are one space with both names. What was said of one part only (its ceiling, its printed area, an answer) is not said of the whole: it is open again.
4. A room that is now open to the outside is not held. It is listed as found, not closed, with a question: the rule we already have for such a space. No side is made up to close it.
5. The answer is replayed on the saved reading at every run, so taking it back gives the first list again.
6. The answer is about the shape asked about. The other reading loses its wall there only when it is the same shape (they share over half of each); one of another shape stays, and is a difference to ask about.

## Consequences

- An answer about one of two rooms that became one may have to be given again.
- A real wall that ended on the false one now stops short. The rooms on its two sides run together there, and its end is asked about; we do not run it on (P421).
- Not chosen: a designed removal in the validator. It would have to undo rooms, doors and checks in turn, a second way to the same state.
