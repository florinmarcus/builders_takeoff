# 0169. The stair's opening comes off the floor above, assumed and asked

Date: 2026-12-29. Status: **proposed**, by the manager's brief. Brief: [W1.372](../requirements/briefs/W1.372.md). Design: [the stair's opening](../architecture/design/quantities.md#stair-opening).

```mermaid
flowchart LR
    a["one sure stair<br/>on this floor"] --> c{"and a sure stair<br/>on the floor below?"}
    c -- yes --> h["a hole here,<br/>assumed and asked"]
    c -- no --> q["a question,<br/>no hole"]
```

## Context

Upper halls and landings carried the stair's opening as floor. The code that finds stairs is right on the houses it was mended on and not tried on new ones, so no quantity was to read it.

## Decision

1. One exception: the opening in the floor above. It is always assumed and always asked about, also where the stair is sure.
2. It is read on that floor's own plan. No place between the floors is used, as how two floors stand on each other is not proved.
3. It comes off only where the stair is the only one found there and is sure, and the floor below holds a sure stair. Anything else is a question.
4. A room under a stair, or one a stair stands in at its foot, keeps its floor. The opening comes off the floor above only.

## Consequences

- On the 15 upper floors known, 7 lose an opening and 8 do not. All five that have a floor above them are questions, as their plan draws two stairs or more.
- A wrong opening is a number taken off with a question on it, not a silent one.
- It goes in only if the tester finds that the gross error falls and rises on no house.
