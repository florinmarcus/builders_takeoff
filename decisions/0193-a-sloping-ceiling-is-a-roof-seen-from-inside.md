# 0193. A sloping ceiling is a roof seen from inside, plus heights

Date: 2026-12-30. Status: **proposed** (the manager's rulings, Florin to be told). Brief: [W1.412](../requirements/briefs/W1.412.md). Design: [sloping ceilings](../architecture/design/bim-model-ceiling.md).

```mermaid
flowchart LR
    s["what sheets print:<br/>a low wall, a line at x m,<br/>a flat part's edge, a pitch"] --> h["heights along lines<br/>on the roof's own slope"]
    h --> v{"planes cover the room<br/>and close"}
    v --> a["ceiling, true area;<br/>walls up to the slope"]
```

## Context

A room under a slope has no wall area and no ceiling area: 285 m round of rooms on four known houses. The BIM model had nowhere to keep such a ceiling. It does hold roofs, as flat slopes with a pitch, but not how high they are.

## Decision

1. A ceiling is held with the roof's objects and rules. Its outline is the room's own.
2. A part says how high it is along one line or more. One height and a pitch, or two heights, make a plane. So a low wall, a height line and a flat part's edge are one kind of fact.
3. The validator refuses planes that do not cover the room, or do not meet, and facts that contradict each other.
4. A dormer with no height on any sheet leaves out its own areas only, with one question.
5. An opening higher than the ceiling over it is cut there, and asked.

## Not chosen

- **A shape of its own for ceilings**: a second geometry, with every slope rule written twice.
- **The low wall's height as a field of the slope**: only one of the three things sheets print; three of four known houses print lines, none a dimension on the low wall.
- **The flat height for every wall**: 17% too much on the first drawn room.

## What it costs

`Roof` and `RoofPart` have fields that only a ceiling uses. Steps in a ceiling are still not held (P1061), nor is the wall's own height above it (P1060).
