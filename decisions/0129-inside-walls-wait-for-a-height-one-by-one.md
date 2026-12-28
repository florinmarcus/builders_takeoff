# 0129. Inside walls wait for a height one by one, not a storey at a time

Date: 2026-12-28. Status: proposed by the manager in the brief ([W1.295](../requirements/briefs/W1.295.md)); Florin can change it. Replaces point 3 of
[ADR 0128](0128-an-inside-wall-stops-at-the-ceiling-until-answered.md); its points 1 and 2 stand, point 2 now wall by wall. Design:
[wall areas](../architecture/design/quantities.md#wall-areas).

```mermaid
flowchart LR
    w["an inside wall with no<br/>height of its own printed"] --> r{"the listed rooms on its two<br/>sides: one height, all flat?"}
    r -- yes --> take["that height, assumed"]
    r -- no --> wait["this wall waits: no area"]
    take --> q["one question a storey"]
    wait --> q
```

## Context

One room of another height, or with none printed, made all the inside walls of its storey wait. It is the usual case: 5 of the 6 houses whose heights were
read have such a ground floor, mostly by a garage. And an answer to the waiting question changed nothing, while the question went away.

## Decision

1. A wall takes the height of the rooms it touches, when all of them have one and the same height and a flat ceiling. It is `assumed`, as before.
2. A side with no listed room says nothing. A wall with no listed room on either side goes by all the rooms of its storey, as ADR 0128 had it.
3. Rooms that differ, one with no height, or one that slopes: that wall waits, and no other. No default is made up.
4. One question a storey still. While any wall waits, no answer settles it.

## Consequences

- An area line may hold part of its group. It says how many metres wait, and the "not measured" page names the rooms those walls stand between.
- A wall between a room of 2.4 m and one of 2.7 m waits: the code does not pick one of them.
