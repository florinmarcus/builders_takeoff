# 0165. Two lengths pick among the printed scales

Date: 2026-12-29. Status: **proposed** (the manager set the rule; Florin has not been asked).
Brief: [W1.360](../requirements/briefs/W1.360.md). Design: [the rule](../architecture/design/bim-reader-job.md#page-scale).
Changes how many dimensions prove a scale under point 2 of [ADR 0150](0150-a-drawings-own-lines-prove-its-scale.md); its other points stand.

## Context

Three dimensions had to agree before code believed any. One public sheet prints three scales for the whole sheet, and each of its floor plans has two or three lengths of its own, most of them written "10.5m",
which code did not read. All its floors were asked about.

## Decision

1. To find a scale out of nothing still takes three dimensions. To pick one of several scales the sheet itself prints takes two long lengths that agree on it, with none for another. One length never picks.
2. "10.5m" is a length, true to 5 cm. Only the scale check reads it.
3. The scale check measures a dimension line that has an arrow head at both ends between the heads alone. A gate's swing across such a line had cut two lengths short.
   Where three lengths so measured prove nothing, the lines are measured as they are drawn: the heads only add a proof, they never take one away.

## Consequences

- Tried on the 255 known drawings: seven more are read, all of one sheet, all at their true scale; no scale is wrong and none is lost. One house's proof: new houses must test it.
- Two typing slips that agree on another printed scale would pick it. With three lengths that was less likely.
