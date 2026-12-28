# 0131. Heights read by eye may be used on any house, each with its sheet

Date: 2026-12-28. Status: **accepted** by Florin on 28 Dec 2026. Asked: "May we use heights read by eye on the other houses too, each with its sheet and page?"
Florin: "yes and i can help". Point 2 is the manager's way to do it; Florin can change it.
Brief: [W4.15](../requirements/briefs/W4.15.md). Design: [read by eye](../architecture/design/quantities.md#read-by-eye-from-another-sheet).

```mermaid
flowchart LR
    eye["read by eye<br/>on another sheet"] --> what{"what is it?"}
    what -- "a printed floor to ceiling height,<br/>of a storey or a room" --> any["any house: sheet, page,<br/>printed words; two blind readings<br/>that agree, or marked as one"]
    what -- "a hole, a bay, a flat or sloping<br/>ceiling, a floor level" --> trial["still on trial,<br/>the F-007 list only"]
```

## Context

[ADR 0121](0121-a-first-whole-list-on-a-known-house-before-heights.md), point 4, kept all that is read by eye to the one F-007 list until Florin said yes. Wall areas need heights,
and no code reads them yet.

## Decision

1. The limit to the F-007 list is lifted **for heights**: storey and room heights printed on a sheet.
2. Each one has its sheet, page and printed words, and two blind readings that agree, or it is marked as one reading. It stays `read by eye`, never measured.
3. Holes, bays, ceilings and levels stay on trial for F-007 only: Florin was asked about heights.

## Consequences

- Changes ADR 0121, point 4, in part. It is still a known exception to [principle 3](../architecture/ARCHITECTURE.md#principles), now allowed for heights.
- The code does not check how many readings a height had: whoever gives it writes that with its source.
- Not settled: the inside walls' own printed height, which the question did not name; and how Florin helps.
