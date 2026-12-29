# 0184. One question a storey for what has no height

Date: 2026-12-29. Status: **decided by the manager** in the brief [W1.390](../requirements/briefs/W1.390.md); Florin can change it.
Design: [one question for what has no height](../architecture/design/quantities.md#no-height-one-question). Adds to [ADR 0179](0179-an-answered-height-is-the-rooms-height.md).

```mermaid
flowchart LR
    w["rooms and walls<br/>with no height"] --> q["one question<br/>a storey, by name"] -- "a number" --> a["their areas"]
```

## Context

On a storey where no ceiling height was read, the walls had no area. The list said so to us, not to the estimator: 72 inside walls, 178.8 m, on five storeys of the known houses, were named nowhere.

## Decision

1. Each room and wall that waits for a height is named in a question a person is asked. What no other one names goes into one question for the storey.
2. It takes a number: the height of the rooms it names.
3. On a storey with no height at all, "not printed" is not asked apart: it is the same question.

## Consequences

- One more question on a storey with no height, and one fewer where the step had asked "not printed" there.
- The length lines of those walls name it. Their number, and whether they are clear, stay as they were: a length does not hang on a height.
- Where all rooms have a height and only outside walls wait (an attic with sloping ceilings), the walls are asked about, but no number is taken (P810).
