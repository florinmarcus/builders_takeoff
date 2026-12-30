# 0163. How high an outside wall is taken, until someone reads its top

Date: 2026-12-29. Status: **decided by the manager** in the brief [W1.363](../requirements/briefs/W1.363.md); Florin can change it.
Design: [the area of the outside walls](../architecture/design/quantities.md#outside-wall-area).

## Context

The list had only the length of the outside walls. Nobody reads where they stop at the top (P350), but [heights.md](../architecture/design/heights.md) now gives ceiling heights and storey levels.

## Decision

1. The first that is there: the wall's own printed top; floor to floor, only for a stretch of wall with a storey standing over it; the highest ceiling of the rooms beside the wall; with no listed room beside it, the highest of the storey's rooms.
2. The ceiling is an assumption, marked and asked about. It is what a wing or an extension gets, and a storey we cannot lay over the one below.
3. Never a usual height, and never a gable. No height read: no area.
4. Two levels are subtracted only when one sheet prints both.

## Consequences

- An area to the ceiling is low by the floor's or the roof's depth. It stands as a question until someone answers.
- [ADR 0131](0131-heights-read-by-eye-on-any-house.md), point 3, kept floor levels to the F-007 list. Florin was asked about heights, not levels. The manager's brief uses levels and floor to floor heights on any house, each with its sheet and page: the manager's decision (29 Dec 2026), **waiting for Florin's yes**. If it is a no, a lower storey's outside walls go to the ceiling, assumed and asked about.
- [ADR 0128](0128-an-inside-wall-stops-at-the-ceiling-until-answered.md) says the same of inside walls, for its own reason. It is not changed.
