# 0135. A wall whose status is asked about may be as thick as an old one, and is asked about by itself

Date: 2026-12-29. Status: **accepted** (Florin, 29 Dec 2026): a wall up to 1,000 mm thick is held, and over 600 mm the list asks "Is it a wall?".
It had stopped at its own limit: it puts 4 new questions on one floor, and 3 were allowed. Florin took it with those questions.
Brief: [W1.299](../requirements/briefs/W1.299.md). Design: [check 2](../architecture/design/bim-model.md), [doubts](../architecture/design/quantities.md#doubts).

```mermaid
flowchart LR
    w["a wall: new or existing?"] --> s{"said?"}
    s -- "new, or nobody asks" --> n["the limits of a new wall:<br/>outside 100, inside 50,<br/>to 600 mm"]
    s -- "existing" --> e["50 to 1,000 mm"]
    s -- "a question asks it" --> e2["no thinner than a new one,<br/>up to 1,000 mm"]
    e2 --> t{"over 600 mm?"}
    t -- no --> held["held"]
    t -- yes --> ask["held, and asked:<br/>is it a wall?"]
```

## Context

The drawing reader offers its walls as existing, up to 1,000 mm. The list offers the same walls with no status, only a question, and they fell under the limits of a new wall. A wall of
635 or 703 mm was refused, and every room beside it was lost: on F-005 and F-009, on all their floors.

## Decision

1. A wall with no status and a question held that asks it may be up to 1,000 mm thick, for it may be an old one. With no such question, the limits of a new wall hold, as before.
2. It is no thinner than a new wall of its kind: 100 mm outside, 50 mm inside.
3. The list asks about each held wall that no new wall could be as thick as: is it a wall? "Yes" settles it. "No" and "I don't know" leave its lines a question.
4. The answer "all new" does not settle that.

**Tried and left: 50 mm for an outside wall too.** On the six known houses it let in one strip, a door's threshold, which is no wall. That closed a real part of a hall, and one line stood within 10% by luck. On an old house nobody had
seen, two edges of a garage roof closed a false room of 19.5 m2.

## Consequences

- Changes [ADR 0094](0094-route-builds-a-bim-model.md), D17, in part: its check 2, "thickness 100 to 600 mm", stays for new walls and for walls nobody asks about.
- On the six known houses: 10 questions, on F-005 and F-009 only. 9 are walls. One is not, and the question is all that says so: the numbers hold it until code can take a wall out.
- F-009's attic gets 4, one for each side of one ring of thick walls. An old house gets more: 10 and 8 on the two floors of the one tried. [ADR 0132](0132-ask-the-big-doubts-mark-the-small.md) allows about three a floor to be asked; the cut is not built.
