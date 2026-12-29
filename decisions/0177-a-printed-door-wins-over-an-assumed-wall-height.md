# 0177. A printed door wins over an assumed wall height

Date: 2026-12-29. Status: **proposed** by the developer of W1.380; the manager accepts it with the merge. Brief: [W1.380](../requirements/briefs/W1.380.md). Widens point 4 of
[ADR 0164](0164-a-wall-with-one-known-side-takes-that-sides-height.md) to a wall known on both sides. Design: [wall areas](../architecture/design/quantities.md#wall-areas).

```mermaid
flowchart LR
    w["an inside wall that would<br/>take a ceiling's height,<br/>assumed"] --> d{"a door in it, printed<br/>more than 10 mm taller?"}
    d -- no --> take["it takes the height"]
    d -- yes --> wait["it waits: no area.<br/>The door keeps its size,<br/>the question names the door"]
```

## Context

Such a door lost its printed height, because the BIM model holds no door taller than its wall. So the door stayed in the wall's area and in the linings on both sides. A number read on a sheet gave way to one we assumed (P680).

## Decision

1. The assumed wall gives way: no height, no area, and one question a storey that names each such door with both heights.
2. Printed is the hole's height, or else the leaf's, also where the door has a question on it (its size is then held as `assumed`). A hole's height we worked out from a leaf (50 mm more) is a guess too, and moves no wall that both sides speak for.
3. A wall whose own height is read on a sheet stays: two numbers read, and neither gives way by itself. The door is asked about, as before.

## Not chosen

- **Lift the wall to the door's top:** that would be a height nobody read.
- **Keep the wall's area and the door's size:** the validator refuses a door taller than its wall, and rightly.

## Consequences

- A doubted door whose printed hole is exactly its printed leaf and 50 mm looks like one we worked out, and goes by its leaf.
- A few walls that had an area have none until someone answers. Their doors come off the linings.
