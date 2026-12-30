# 0188. A wall between two heights goes up to the highest flat ceiling beside it

Date: 2026-12-30. Status: **proposed** (the manager's yes, Florin to be told). Brief: [W1.399](../requirements/briefs/W1.399.md). Changes point 3 of
[ADR 0129](0129-inside-walls-wait-for-a-height-one-by-one.md) and of [ADR 0164](0164-a-wall-with-one-known-side-takes-that-sides-height.md). Design: [wall areas](../architecture/design/quantities.md#wall-areas).

```mermaid
flowchart LR
    w["an inside wall with no<br/>height of its own printed"] --> r{"beside it: two flat heights,<br/>or a slope and a flat height?"}
    r -- yes --> top["up to the highest flat<br/>ceiling beside it: assumed,<br/>'at least this high'"]
    r -- "no flat height" --> wait["it waits: no area"]
    top --> q["one question a storey:<br/>where do these stop?"]
```

## Context

Such walls had no area at all: 35 walls, 125 m, on five known houses with each floor counted once. The sections of those houses were looked at once, by one session: 21 of the 35 are cut by none; of the 14 cut, 11 run on above
both ceilings, one stops lower (not sure), two cannot be told, and none is seen to stop at the higher ceiling. The 11 stand on three houses.

## Decision

1. An inside wall with no height of its own goes up to the highest flat ceiling read beside it, where two heights or a slope stand there. It is `assumed`.
2. **Why the highest:** a wall that closes a room reaches that room's ceiling. So this is the least the wall can be, whatever stands on its other side.
3. The line says "at least this high". One question a storey gives each group of walls with the heights beside it: at the highest flat ceiling, above it, or at the lower one. The first settles it. The other two are written down and the line
   stays a question, since an answer holds no number.
4. The linings stay at each room's own ceiling.
5. A height given for a room that slopes is no flat ceiling. A wall with only slopes beside it, or with nothing read, waits as before. So does one with a height for only a part of what stands beside it, and no other
   height or slope there. A wall with no listed room beside it still goes by all the rooms of its storey, and waits where those have two heights or a slope.
6. A taller door printed in it lifts it further ([ADR 0177](0177-a-printed-door-wins-over-an-assumed-wall-height.md)).

## Not chosen

- **Up to the floor above**, as most of the drawings show: no sheet gives the list the thickness of the floor zone, and we make up no number. W1.407 looked whether the top can be read: on one house of five.
- **The lower ceiling**: one wall of 14 is seen near it, and that is not sure.

## Consequences

- About 342 m2 of wall, one side, gross, on those houses stands on the list where there was none. For each 0.1 m that those walls go on above, 12.5 m2 is still missing; a later look found that it is mostly under 0.1 m, and 0.33 m under
  one hung ceiling ([where a wall stops](../architecture/results/outside-and-openings.md#where-an-inside-wall-stops)). If those between two flat heights really stop at the lower one, 11 m2 is too much.
- A long wall past several rooms gets one height, the highest (P970).
- Seen on known houses before the rule was written, so no proof for new ones.
