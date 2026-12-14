# 0069. Parking lot: every row has a priority, at most 10 ship rows, a weekly sweep

Date: 2026-12-14. Status: **accepted** (Florin, 14 Dec: the parking lot is a pile; 135 open rows, no priority,
nothing makes us pick rows up). Work item W1.37. Builds on [production/README.md](../production/README.md) (ship
first) and [ADR 0005](0005-team-and-review-loop.md) (gates).

## Context

The [parking lot](../requirements/parking-lot.md) is where shortcuts go (definition of done, rule 3). Rows were
added and rarely removed: 135 open rows on 14 Dec, some done, some superseded by the house route, none ranked. A
session had no rule for which row to pick, so rows waited for ever.

## Decision

```mermaid
flowchart LR
    new["new row"] --> p{"priority?"}
    p -- "ship: first customer" --> s["ship list<br/>at most 10, in order"]
    p -- "next: score work" --> n["next"]
    p -- "later: no rush" --> l["later"]
    l -- "unchanged 4 weeks<br/>(parking.py --stale)" --> sw{"weekly sweep:<br/>anyone argues?"}
    sw -- no --> d["Dropped section<br/>(ID kept)"]
    sw -- yes --> l
    s --> sess["each session: top production<br/>blocker, then top ship row"]
```

1. **Every open row has a priority** in the table's second column: `ship` (needed for the first customer, see the
   production blockers), `next` (quality and score work: the house route, rungs, evals), `later` (useful, no
   rush). A row that is stale, superseded or no longer wanted moves to the **Dropped** section at the bottom (ID,
   reason, date). A row that is done is removed, as before. IDs are never reused.
2. **At most 10 `ship` rows**, ordered most important first. One in means one done or moved down. Florin approves
   the ship list.
3. **Where a session starts**: the top open production blocker, then the top `ship` row
   (`python tools/parking.py` prints the list).
4. **Weekly sweep**: `python tools/parking.py --stale` lists `later` rows whose line has not changed in git for 4
   weeks (git blame). They go to Dropped unless someone argues for them. A whole-table reformat is named in
   `.git-blame-ignore-revs`, so it does not reset the clock.
5. **The commit gate checks** (`parking_problem` in `tools/gates.py`, at commit, push and CI): a commit that leaves
   an open row without `ship`, `next` or `later`, or more than 10 `ship` rows, is refused with the reason.

## Consequences

- The first sort (14 Dec): 6 ship, 14 next, 85 later, 22 dropped, 9 removed as done.
- A branch that adds a row without a priority is refused at its next commit or merge that touches the file: add
  the priority.
- The cap is in the [rules register](../architecture/design/rules-register.md) (evidence: Florin's ask, 14 Dec).
- Order within `next` and `later` is not checked; the ship order is the table order.
