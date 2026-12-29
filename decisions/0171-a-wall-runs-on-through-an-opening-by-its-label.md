# 0171. An inside wall runs on through an opening, by the label of its gap

Date: 2026-12-29. Status: **proposed**, by the manager's brief.
Brief: [W1.356](../requirements/briefs/W1.356.md). Design: [a wall runs on through its opening](../architecture/design/bim-reader-job.md#on-through-an-opening).

```mermaid
flowchart LR
    g["a gap at an inside wall's end,<br/>labelled 'wall line through an opening'"] --> c["code: what stands<br/>straight ahead?"] -- "a wall that crosses, or<br/>a stretch in line" --> w["a stretch of its own,<br/>assumed, one question"] --> d["a place for a door"]
```

## Context

A door needs a held wall to stand in. Where a trace stopped at a door there was none, and the door was lost, 14 times of 14. For ten of them the AI had said that the wall goes on. The answer made only a line for the rooms.

## Decision

1. The label, and only the label, lets an inside wall's end cross a gap as wide as an opening may be. Any other word: as before.
2. It runs to the side of a wall that crosses, or to the end of a stretch in line and as thick within 10 mm. Anything else ahead is a question.
3. The stretch is a wall of its own, assumed. The measured wall stays measured: a wall has one basis, and one stretch nobody drew must not make all of it a guess.
4. Outside walls are left out. Their ring has its own rule, and a porch's arch is an opening nobody hangs a door in.

## Not chosen

- **A stretch needed on both sides**, as the brief first said: none of the ten doors stands so.
- **Holding a door with no wall**: the validator refuses it, rightly.
- **A new trace prompt**: every floor would have to be read again (P660).

## Consequences

- The saved reading now says each wall's basis, and the steps after it hold the wall with that basis. A reading saved before has none: its walls count as scaled.
- Lengths of inside walls grow by the stretches, as assumed.
