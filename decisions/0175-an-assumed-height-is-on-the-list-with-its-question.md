# 0175. A height the heights step assumes is on the list as assumed, with one question

Date: 2026-12-29. Status: **decided by the manager** in the brief [W1.378](../requirements/briefs/W1.378.md); Florin can change it.
Design: [what the step assumes and asks](../architecture/design/quantities.md#what-the-step-asks). Adds to [ADR 0173](0173-the-heights-step-feeds-the-list-by-code.md).

```mermaid
flowchart LR
    a["a height the step<br/>only assumes"] --> m["in the BIM model<br/>as assumed"]
    m --- q["one question,<br/>in the step's words"]
    q -- "as high as we took it" --> e["read by eye,<br/>never clear"]
```

## Context

ADR 0173 left out what the step only assumes and what it asks. Those rooms had no height, and no person was asked about them.

## Decision

1. An assumed height goes in as assumed, through the validator, tied to its question. A question without the height goes in the same way.
2. The step's questions are the list's: one a cause for the house, its places the rooms. Each place answers for its own room (the manager, 30 Dec).
3. A room is asked about once. Where the list has a question on its height already, that one takes the step's words.
4. A height given by hand ends the question: nothing is asked about that room.
5. A line on an assumed height is never better than assumed until the answer, and never clear after it.

## Consequences

- A heights file from before this change is refused: it does not say what the step asks. It is written again without the AI.
- An answer with another height does not change the number; a person gives that height by hand.
