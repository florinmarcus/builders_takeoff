# 0128. An inside wall with no height of its own is taken to stop at the ceiling, as a question

Date: 2026-12-28. Status: proposed by the manager in the brief ([W1.293](../requirements/briefs/W1.293.md)); Florin can change it. Design:
[wall areas](../architecture/design/quantities.md#wall-areas).

```mermaid
flowchart LR
    own{"the sheet prints the<br/>walls' own height?"} -- yes --> use["that height"]
    own -- no --> one{"every room of the storey has<br/>one height, and none slopes?"}
    one -- yes --> take["the ceiling's height, assumed,<br/>with one question a storey"]
    one -- no --> wait["no area, the same question"]
```

## Context

Sheets print a floor to ceiling height far more often than a partition's own height. A partition may stop at the ceiling or run on to the floor above. With
no rule, no inside wall has an area.

## Decision

1. A wall's own printed height always wins.
2. Without one, and with one flat ceiling height in every room of the storey, the wall takes that height. It is held as `assumed`, so its lines are a question.
3. With rooms of different heights, a room with no height, or a known slope, no inside wall of that storey has an area. No default is made up.

## Consequences

- One question settles a storey. If the walls run on above the ceiling, the area is too small by that strip, and the line says what it rests on.
- One low cupboard makes all the inside walls of its storey wait. Going wall by wall is parked (P344).
