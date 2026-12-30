# 0208. An outside wall goes to the floor line above, never to the room's ceiling

Date: 2026-12-30. Status: **proposed** (decided by the manager; Florin has not been asked).
Brief: [W1.440](../requirements/briefs/W1.440.md). Design: [two heights](../architecture/design/quantities.md#two-heights).

## Context

The first try (W1.363, W1.435, neither merged) took the ceiling beside an outside wall as the wall's height. On two known houses that was most of what was missing. It also put the height in the field the room walls read, and a room higher than its storey lost wall.

## Decision

- Outside, a wall is measured from the floor line it stands on to the floor line of the storey above; on the top storey to the eaves, or the coping of a flat roof.
- Inside, a room's walls go up to the room's own ceiling. The two are held apart, and neither is read for the other.
- No such height known: the ceiling beside each stretch is taken as "at least", assumed, with one question a storey; with no height read there, the lowest of the storey. A stretch under a slope waits.
- A level or a height picked by id and read by code is used: it comes from the heights step's file, put on the list by code ([ADR 0173](0173-the-heights-step-feeds-the-list-by-code.md)). One read by eye is not, and where the two differ both are said, until Florin says yes ([ADR 0131](0131-heights-read-by-eye-on-any-house.md)).

## Not chosen

- One height a wall, for both sides: they differ by the depth of the floor, and more under a high ceiling.
- No line without a floor line: the metres would be lost with the height.

## Consequences

The outside height stands beside the BIM model, in what the list holds, as the BIM model has one height a wall (P1210). A top storey, and a part with a flat roof, stay "at least" until an eaves or a coping is read (P350): on the two known houses this was meant for, no coping is printed, only drawn.
