# 0217. A person says how much of a space that is not counted is floor

Date: 2026-12-30. Status: **proposed** (the manager and the architect said yes to the way on 30 Dec).
Brief: [W1.470](../requirements/briefs/W1.470.md). Design: [the second stop](../architecture/design/run.md#a-space-that-is-not-counted-w1470), [the lines](../architecture/design/quantities.md#floor-that-a-person-gave), [the element](../architecture/design/bim-model-inside.md#floor-that-a-person-gave).

## Context

A space the AI took for a stair, a void or a lift is on no floor line. The draft names it, and no answer could put it back. On one known house such a space of 24 m2 holds landing, stair and void in one. A person can see how much is floor; no line is drawn round that part, so the BIM model, whose areas all come from outlines, had no way to hold it.

## Decision

- A new small element beside the room: how many m2 of it are floor, and whether that floor has a ceiling. No outline. Its basis is "said by the estimator", on a question that holds the answer, with the gate, the date and the time. Nothing about who answered.
- "None" is held too, as 0: the space was judged.
- The BIM model takes it only for a room held with no floor, once, and no more than its outline less what other rooms and holes cover.
- "All" takes away the hole that the space had cut over the floor below. A number leaves it, and that ceiling is in doubt: nobody said which part.
- A ceiling not said is no ceiling, and the total says so.
- An answer names the space by its size and place, and counts for the reading it was given on.

Not taken:
- **a room with a smaller outline**: we would draw a line nobody gave;
- **a share by rule** (half of a stair hall): a guess, against principle 4;
- **the number added to the total by the list alone**: then a quantity would not come from the BIM model (principle 2);
- **a new gate, or a question at gate 3**: the person already looks at that floor at gate 2.

## Consequences

- Skirting and walls of such a space stay unmeasured, and the draft says so.
- With no answer every number, state and line is as before. One sentence of the draft changes: "no answer can put it in yet" is no longer true of such a space.
