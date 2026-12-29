# 0157. A person's answer on the scale wins over a weak witness

Date: 2026-12-29. Status: **proposed** (the manager set the rule; Florin has not been asked).
Brief: [W1.350](../requirements/briefs/W1.350.md). Design: [the rule](../architecture/design/bim-reader-job.md#page-scale).
Changes point 5 of [ADR 0150](0150-a-drawings-own-lines-prove-its-scale.md); its other points stand.

## Context

ADR 0150 proves a person's answer like any other voice. On one public house's loft a person gave the right scale, 1:100. The code refused it, because 7 curves it took for doors would be half as wide
as a door, and asked the same question again for ever.

## Decision

1. A scale a person gives, or picks by id, is used where only the door leaves speak against it. It is marked `given`, and their doubt stands beside it on the first page.
2. A size no house has, the dimensions, a scale bar or the printed scale against it: it is asked about once more. `"scale_sure": true` ends that, and everything against it is written beside the scale.
3. It is used without that second question where the sheet itself is of two minds and one side is the person's: a lone bar against the printed scale, or dimensions against a bar.

4. A bar away from the drawing, on a sheet of several scales, still proves nothing. It is a weak witness: a doubt beside a person's answer that differs from it.

## Consequences

- No question on a scale can come back for ever once a person has answered it and is sure.
- A slip of the pen (1:1250 for 1:125) is still caught by the house's size, once.
