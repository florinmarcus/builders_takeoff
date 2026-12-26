# 0115. Rooms come next, inside the outside walls; each checks the other

Date: 2026-12-26. Status: **accepted** (Florin, 26 Dec, to the manager, on pausing outside walls after the heights and
moving to rooms: "I'm not arguing against that ... you determine the space the moment you have the walls. So then when
you do rooms, that's already a double check"). Points 3 and 4 are the manager's way of working under it.
It settles the order that points 2 to 4 of [ADR 0112](0112-both-pilot-firms-first.md) proposed.
Design: [inside the building, the floor check](../architecture/design/bim-model-inside.md#the-floor-check). Brief: none, a manager's record.

```mermaid
flowchart LR
    out["outside walls<br/>fix the space"] --> rooms["rooms fill it"]
    rooms -. "a leak, an empty patch or a<br/>printed area that does not fit:<br/>a wall is missed or wrong" .-> out
```

## Context

A red team of three critics (26 Dec) attacked the plan to finish outside walls on all 8 whole-building jobs first. Rooms
are 323 of the 1,211 lines of the calibrated take-offs and serve both pilot firms; outside walls, windows and outside
doors are 170 and serve one. Nobody at either firm has seen a list yet.

## Decision

1. Heights found by code (W1.230) are finished. Then outside walls pause: gables, walls below ground and the layers of a
   cavity wall wait.
2. Next are rooms, inside doors and finishes, from the second firm's job (B-002).
3. The outside walls on plan do not pause: a floor's rooms are measured inside its outside walls, new or existing.
4. The rooms then check the walls (the floor check). What it finds is a question or a missed wall, never a silent fix.

## Consequences

- The first firm waits longer for a complete list of outside walls.
- Rooms are found from the walls, so shape alone proves nothing. The check is only as strong as what the drawing prints by
  itself: room names, room areas, dimensions. Printed room areas were seen on 3 of the 8 whole-building jobs.
