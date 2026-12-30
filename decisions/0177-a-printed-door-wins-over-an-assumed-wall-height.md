# 0177. A printed door wins over an assumed wall height

Date: 2026-12-29. Status: **proposed** (the manager's rule, Florin to be told). Brief: [W1.380](../requirements/briefs/W1.380.md). Changes point 4 of
[ADR 0164](0164-a-wall-with-one-known-side-takes-that-sides-height.md). Design: [wall areas](../architecture/design/quantities.md#wall-areas).

```mermaid
flowchart LR
    w["an inside wall that would<br/>take a ceiling's height,<br/>assumed"] --> d{"a door printed<br/>in it taller?"}
    d -- no --> take["the ceiling's height"]
    d -- yes --> st{"taller than<br/>the storey?"}
    st -- no --> up["up to the door's head,<br/>assumed; the question<br/>names the door"]
    st -- yes --> wait["it waits: one of<br/>the two is misread"]
```

## Context

Such a door lost its printed height, because the BIM model holds no door taller than its wall. So the door stayed in the wall's area and in the linings on both sides. A number read on a sheet gave way to one we assumed (P680).

## Decision

1. A wall is at least as high as the tallest door printed in it. Its assumed height is the greater of the ceiling's and that door's head: no limit of so many millimetres. The door keeps its size.
2. One question a storey names the tallest such door of each wall, with both heights.
3. The linings of the rooms stay at the rooms' own ceiling.
4. The wall waits, with no area, only where the door is higher than the storey: from floor to floor where a sheet prints both levels, else over 6.0 m, the most that any storey is.
5. Printed is the hole's height, or else the leaf's, also where the door has a question on it (its size is then held as `assumed`). A hole's height we worked out from a leaf (50 mm more) is no print: alone it moves no wall.
6. A wall known on one side only goes by the same rule. A wall whose own height is read on a sheet is not moved: two numbers read, and the door is asked about, as before.

## Not chosen

- **Let the wall wait** with no area: the first way built. On the known readings a house lost 30.8 m2 of wall for three doors 18 to 19 mm over their ceiling.
- **Move the 10 mm limit** until those doors fit: a limit fitted to three doors.

## Consequences

- Where the ceiling or the door was misread, the wall is a little too high. The question says both numbers.
- A doubted door whose printed hole is exactly its printed leaf and 50 mm looks like one we worked out, and goes by its leaf.
- Few sheets give the list both levels, so the storey's height seldom stops a misread door under 6.0 m (P790).
