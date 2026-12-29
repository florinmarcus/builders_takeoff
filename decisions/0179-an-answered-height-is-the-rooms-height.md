# 0179. An answered height is the room's height, and only its own question is settled

Date: 2026-12-29. Status: **decided by the manager** in the brief [W1.382](../requirements/briefs/W1.382.md); Florin can change it.
Design: [an answered height](../architecture/design/questions.md#an-answered-height). Changes the last consequence of [ADR 0175](0175-an-assumed-height-is-on-the-list-with-its-question.md).

```mermaid
flowchart LR
    q["a height question"] -- "a number" --> h["the height,<br/>said by the estimator"] --> l["every line on it<br/>worked out again"]
    q -- "no number" --> k["written down;<br/>the line stays a question"]
```

## Context

A person could answer "another height", and nothing moved: the room waited, or stood on the assumed number.

## Decision

1. A height question can be answered with a number. It is the height of the rooms the question is about, or of the storey from floor to floor.
2. It goes in through the validator as said by the estimator, tied to its answered question. The BIM model is built again; nothing held is edited.
3. A number that can be no height is refused with the reason.
4. It settles its own question and no other.
5. A line is "said by the estimator" only where every height under it is. Else it stays "read by eye".

## Consequences

- An answer without a number does what it did before, so old answers files still read.
- Such a line counts as clear, as every line on a person's word does, once no other question reaches it. The heights step has no part in it.
- Where a wall stops at its top is still answered without a number (P810). Heights nobody is asked about still wait (P811).
