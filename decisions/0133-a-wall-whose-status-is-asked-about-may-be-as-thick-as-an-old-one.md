# 0133. A wall whose status is asked about may be as thick as an old one, and is asked about by itself

Date: 2026-12-29. Status: **proposed, waits for Florin**. It was stopped by its own limit: it puts 4 new questions on one floor, and 3 were allowed.
Brief: [W1.299](../requirements/briefs/W1.299.md). Design: [check 2](../architecture/design/bim-model.md), [doubts](../architecture/design/quantities.md#doubts).

```mermaid
flowchart LR
    w["a wall: new or existing?"] --> s{"said?"}
    s -- "new, or nobody asks" --> n["the limits of a new wall:<br/>600 mm at most"]
    s -- "existing" --> e["50 to 1,000 mm"]
    s -- "a question asks it" --> e2["50 to 1,000 mm"]
    e2 --> t{"could a new wall<br/>be so thick?"}
    t -- yes --> held["held"]
    t -- no --> ask["held, and asked:<br/>is it a wall?"]
```

## Context

The drawing reader offers its walls as existing, up to 1,000 mm. The list offers the same walls with no status, only a question, and they fell under the limits of a new wall. A wall of
635 or 703 mm was refused, and every room beside it was lost: on F-005 and F-009, on all their floors.

## Decision

1. A wall with no status and a question held that asks it may be 50 to 1,000 mm thick: the answer may be either. With no such question, the limits of a new wall hold, as before.
2. The list asks about each held wall that no new wall could be as thick, or as thin, as: is it a wall? "Yes" settles it. "No" and "I don't know" leave its lines a question.
3. The answer "all new" does not settle that.

## Consequences

- Changes [ADR 0094](0094-route-builds-a-bim-model.md), D17, in part: its check 2, "thickness 100 to 600 mm", stays for new walls and for walls nobody asks about.
- On the six known houses: 11 questions, on F-005 and F-009 only. 9 are walls. 2 are not, and the question is all that says so: the numbers hold them until code can take a wall out.
- F-009's attic gets 4, one for each side of one ring of thick walls. [ADR 0132](0132-ask-the-big-doubts-mark-the-small.md) allows about three a floor to be asked; the cut is not built.
- Not shown on a house nobody had seen.
