# 0138. A tag with no door found by it is a place the AI is asked about, in a second question

Date: 2026-12-29. Status: **proposed** (the manager said yes to the plan, 29 Dec 2026; it stands or falls with the marks of its brief).
Brief: [W1.314](../requirements/briefs/W1.314.md). Design: [inside doors](../architecture/design/bim-reader-job.md#inside-doors).

```mermaid
flowchart LR
    q1["first question:<br/>swings and breaks"] --> left["tags no found<br/>door carries"] --> f{"a frame as wide<br/>as printed?"}
    f -- yes --> m["place measured"] --> q2["second question"]
    f -- no --> l["printed hole laid at the tag:<br/>place assumed, never sure"] --> q2
```

## Context

Code offers a door where it sees a swing or a clean break. A pocket door and a door drawn shut have neither, so nobody asks the AI about them: 6 of 118 and 9 of 133 doors on the floors counted (P292, P298). Most have a tag.

## Decision

1. A schedule mark on the doors' own sheet that no found door carries is a place offered. One rule, no list of door kinds.
2. It is asked in a second question, with a prompt of its own. The first question stays as it is, so no door found today can change by it.
3. The place is between two frame marks as wide apart as the row prints. With none, the printed hole is laid at the tag: the place is assumed, the door is never sure, and its question says so.
4. Where code cannot tell (two walls or frames as near, two tags at one place, a place found already), nothing is offered and the tag stays a question.

## Consequences

- One more AI call on a floor with such a tag; none on the others, whose output is the same byte for byte.
- A laid door is a door counted with its printed size at a place nobody measured. The count needs it; a position must not be taken from it.
