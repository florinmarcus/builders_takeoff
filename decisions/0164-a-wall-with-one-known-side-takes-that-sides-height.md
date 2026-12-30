# 0164. A wall with one known side takes that side's height, assumed and asked

Date: 2026-12-29. Status: **proposed** (the manager's ruling, Florin to be told). Brief: [W1.364](../requirements/briefs/W1.364.md). Widens
[ADR 0128](0128-an-inside-wall-stops-at-the-ceiling-until-answered.md), and changes point 3 of [ADR 0129](0129-inside-walls-wait-for-a-height-one-by-one.md). Design:
[wall areas](../architecture/design/quantities.md#wall-areas).

```mermaid
flowchart LR
    w["an inside wall with no<br/>height of its own printed"] --> s{"a side slopes, or two<br/>heights beside it?"}
    s -- yes --> wait["waits: no area"]
    s -- no --> k{"one side known whole,<br/>the other not?"}
    k -- "neither known" --> wait
    k -- yes --> d{"a door in it taller<br/>than that ceiling?"}
    d -- yes --> wait
    d -- no --> take["the known side's height,<br/>assumed, with its own question"]
```

## Context

A hall, a garage or a cupboard with no height made each wall round it wait, though the room on the wall's other side had one. In our 17 saved readings of five known houses 546 of 949 m of
inside wall waited.

## Decision

1. An inside wall whose listed rooms on one side all have one flat, read height, and whose other side has a room with none, takes that height. It is `assumed`.
2. Its question names the wall group, the rooms on both sides and the height. It stands beside the storey's question; each is answered by itself.
3. It waits, as before, when a side slopes or steps, when two heights stand beside it, or when neither side is known whole. A space
   that an answer made of two (ADR 0142) speaks with each of its parts: one that slopes, or has another height, makes the wall wait.
4. It waits too when a door in it, with a height read, is taller than that ceiling: the wall must go higher than that, and the door keeps its size.
5. The room with no height keeps no wall lining, and its own question.

## Consequences

- 48 more walls get an area, 165 m. No wall that had one changes ([the numbers](../architecture/results/outside-and-openings.md#a-wall-with-one-known-side)).
- A wall that is really lower, such as that of a cupboard under a stair, gets too much area. A wall beside a hall open to the floor above may go higher, and gets too little. The question says so of each.
- **Point 3 holds only for a slope that reaches the list.** The heights step hands its slopes on for one house only (ADR 0131). On any other, a sloping room comes as one with no
  height, and the wall under it takes the other side's flat height, assumed and asked: 65 m of the 165 m on the 17 known readings (P683).
- Point 4 is not in the manager's brief. It was added when five doors on one known floor lost their printed heights to an assumed one.
- Seen on known houses before the rule was written, so no proof for new ones. The second blind test judges it.
