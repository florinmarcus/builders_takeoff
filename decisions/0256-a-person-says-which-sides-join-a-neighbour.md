# 0256. A person says which sides join a neighbour's house, on each floor

Date: 2027-01-01. Status: **proposed**; accepted when its pull request is merged. Brief: [W1.531](../requirements/briefs/W1.531.md). Design: [a wall shared with a neighbour](../architecture/design/run.md#a-wall-shared-with-a-neighbour-w1531). The shape is the architect's, on ticket 515.

## Context

On 3 of 20 known houses a side is shared with a neighbour outside the job. It was counted as outside wall: 57.8 m on two of them. No sheet we read says it in a way that code can trust; the AI was tried with a word for it on 28 Dec 2026 and made another house worse (P360).

## Decision

1. A person says it at the second stop, on the picture that is there, by the numbers of the sides. On each floor by itself: nothing is carried to another floor.
2. The wall stays in the outline. Each length of the outside walls is told in two lines that add up to it.
3. "None" is an answer: it takes the warning off. No answer leaves all as it was, with the warning.
4. Who pays for the wall is for the firm to say, never for the tool.

## Consequences

- One more sentence at each floor's stop, also for a detached house, as nobody but a person knows that it is one.
- A side that is shared on three floors is named three times.
- The wall between two houses of one job, and a wall that is none of the house, come after it, on the same picture.
