# 0134. A "do not scale" note does not stop us measuring

Date: 2026-12-29. Status: point 1 **accepted** by Florin on 29 Dec 2026, in his words: "Do not scale is just a trick from the architects. We always measure."
Points 2 to 4 are the manager's way to do it; Florin can change them.
Brief: [W1.311](../requirements/briefs/W1.311.md). Design: [how we measure](../architecture/design/measuring.md#do-not-scale).

```mermaid
flowchart LR
    s{"does the drawing<br/>have a scale?"} -- "yes, with or without<br/>a 'do not scale' note" --> m["measured;<br/>a printed size wins"]
    s -- "no: a sketch marked<br/>'not to scale', or none known" --> n["not measured"]
```

## Context

Many sheets print a scale and also a note not to scale from them. We took the note as a doubt on every length and area of the storey, and the review file refuses a line scaled
from such a sheet ([ADR 0005](0005-team-and-review-loop.md), section 5). Estimators measure these sheets all the time.

## Decision

1. A sheet with a "do not scale" note is measured like any other. The note makes no question and no doubt.
2. A printed size still wins over a measured one.
3. The scale itself must still hold: the rule on [the paper it is printed for](0133-a-printed-scale-holds-for-its-paper.md) stands, and a scale not checked is still said.
4. A drawing with no scale is another thing: a sketch marked "not to scale", or one whose scale nobody knows. Nothing on it is measured, as before.

## Consequences

- Changes ADR 0005, section 5, in part: `do_not_scale` no longer forbids `scaled`; `no_scale` still does.
- One question fewer on a job whose sheets carry the note.
- The code still acts on the note, in the list and in the review file's check. Changing it is P375.
- A wrong scale is no longer caught by the note's question. What can catch it is the paper size, and printed sizes laid against drawn lines, which is not built (P368).
