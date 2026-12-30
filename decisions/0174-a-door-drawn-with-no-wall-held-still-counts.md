# 0174. A door drawn where we hold no wall still counts

Date: 2026-12-29. Status: **proposed**, by the manager's brief; the rule itself is Florin's, of the same day.
Brief: [W1.377](../requirements/briefs/W1.377.md). Design: [a door with no wall](../architecture/design/bim-reader-job.md#a-door-with-no-wall).

```mermaid
flowchart LR
    s["a swing with its leaf,<br/>and no door held there"] --> ai["the AI, one close picture,<br/>by id: what is it?"] -- "inside door,<br/>cupboard door" --> d["held by itself, assumed,<br/>counted, one question"]
    ai -- "outside door,<br/>cannot tell" --> q["a question, not counted"]
    ai -- "screen or<br/>shower door" --> n["said by name,<br/>not counted"]
```

## Context

A door could be held only in a wall. Seven doors on 23 floors are drawn where we hold none: in glazing, a thin screen, a single line, or a wall we did not trace. They were lost, some with nobody asked. Florin: what is drawn as a door is a door, counted by default, and the estimator is asked.

## Decision

1. The BIM model takes a second kind of door: one that stands by itself, with a storey, a place and a width, and no wall. It is always assumed, and always has a question.
2. It is an element of its own and not an opening with the wall left out. An opening is a hole in a wall, and all that reads one asks for its wall. So nothing that comes off a wall, a skirting or a doorway's floor can come off for it by mistake.
3. No wall is made up for it.
4. One that hangs in front of an opening we hold, with the passage between them closed at both sides, is not held: code cannot tell the opening's own door from a second one. Nothing held changes, and the opening gets one question.
5. Only a swing with its leaf drawn is looked at again. A curve alone is mostly furniture: 125 of 145 on the floors we counted.

This changes one line of [ADR 0171](0171-a-wall-runs-on-through-an-opening-by-its-label.md), "Holding a door with no wall: the validator refuses it, rightly". It still refuses an opening with no wall.

## Not chosen

- **A finder for the walls**: only 2 of the 7 stand in a wall with two faces on both sides.
- **A question only**: the count would stay short by default.
- **One door when the two are near** (0.5 m was tried): one pair on F-012 hangs 0.65 m off its opening and was counted twice. A bigger number would only fit that case.
- **Giving the door to the opening behind it**: in a small lobby it would make one door of two.

## Consequences

- With no limit on the distance, a real door across a narrow room can be asked about and not counted (one on F-012, P763).
- One more look by the AI on a floor that has such a swing; none on the others.
- Wall areas, skirtings and the floor in the doorways do not know of these doors: they are too high, or too low, by them. The question says that a wall is missing.
