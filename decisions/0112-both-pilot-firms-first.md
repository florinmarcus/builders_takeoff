# 0112. Both pilot firms are the pilot; what both need is built first

Date: 2026-12-26. Status: **accepted** for point 1 (Florin, 26 Dec: "They both would be the pilot").
Points 2 to 4 are the manager's order of work under it, **proposed**: Florin can change them.
Brief: none, a manager's planning record (W1.225).

```mermaid
flowchart LR
    a["1. first list for an estimator:<br/>outside walls, one job"] --> b["2. inside walls,<br/>rooms, inside doors<br/>(both firms need these)"]
    b --> c["3. wall, floor and<br/>ceiling finishes from rooms<br/>(both firms)"]
    c --> d["4. floors, roof, the rest<br/>(first firm only)"]
    b -.-> t["each step: an estimator<br/>of a pilot firm looks at the list"]
    c -.-> t
```

## Context

The first firm (F-0xx) prices whole buildings. The second firm (B-0xx) prices dry lining, partitions and decoration,
mostly inside existing buildings. Outside walls are the only element measured so far, in a prototype. Nobody at
either firm has seen a list from the BIM-model route.

## Decision

1. Both firms are pilots. Neither waits for the other to finish.
2. One rough list first, outside walls and their openings only, for one work job, through the BIM model. It is a
   draft to learn from, not a release. It comes before the full build order of the
   [whole-job design](../architecture/design/bim-reader-job.md).
3. Next comes what both firms need: inside walls, rooms, inside doors, then the finishes measured from rooms. Wall
   type and status (new, existing, lined) comes with inside walls, since the second firm's jobs need it.
4. Elements only the first firm needs (floors, roof, foundations) come after that.

## Consequences

- The full outside-wall build order pauses after the parts the rough list and inside walls share.
- The second firm can try a useful list sooner; the first firm gets a whole-building list later.
- Still open for Florin: what score is good enough to ship.
