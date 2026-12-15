# Open questions (not decided: ask Florin or the coordinator)

> Where am I: [map](../../README.md) → [method](../method.md) → [dictionary contract](README.md) → **this page**.

Part of the [data dictionary contract](README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026; no code yet.
Do not guess these. A worker who meets one stops and asks.

## Open

4. **Layer position.** The key order puts layer last (after room), but merges dedupe by "NRM code > element > type
   > layer", so a layer is a separate dictionary node. The contract keeps layer on the node and last in the key. Confirm.
   (A firm line on two layers is now a set of nodes, [stages/5-judge.md](stages/5-judge.md); that does not settle this.)
8. **Second firm, B-004** carries totals only (ADR 0051). Is it in the union for the dictionary?
9. **Plugin route.** This contract is for the house route (`extract/`). Does the plugin's draft-takeoff skill take
   the same inventory stage now, or later?
12. **How a usual list is drawn** (C3). [build.md](build.md) proposes: a node the firm lines carry on every job of
    that building use. Confirm, or set another rule (for example most jobs, or a list Florin writes). Until then
    no usual list counts toward any bar (deep dive 2, N6).
13. **Order of work: dictionary v2 before stage 2.** The inventory points to dictionary v2 nodes and types, and v2 is
    not built. Build v2 from the 8 work jobs first ([build.md](build.md)), or let stage 2 on F-008 and F-012 run
    against a v2 built from those two jobs only, as a trial? Ask before building stage 2.
14. **Wrong-job control bar and pairs.** The control bar is 10% ([rules register](../rules-register.md)), a guess:
    E42 gave 3% and 5%. Only one pair is named (F-011 lines against F-007's draft); the rest go in
    `evals/controls.json`. Confirm the bar and the pairs. E78 (v2.2 node judge): 9%, 9%, 4%, and 14% on sm-r1-g3,
    which passes the bar: a draft with many generic lines in big groups (F-011 walls, floors) can reach 25% of a
    group's total by chance. Decide: raise the bar, or more pairs and a mean. E79: generic nodes no longer prove a
    match; the control is 10.0%, on the bar. What is left is a **known limit**: two houses of similar size agree by
    chance within 25% on real totals (blocks 78/81 m2, gutter 58/60 m, trims). Until this is decided the node judge
    is a view beside the pair judge, never the headline.
15. **Ladder order of spec items.** Deep dive 2 (N4) adds spec items as a type source; the contract puts `spec_item`
    as rung 3, above build-up titles, legends and plan labels ([levels.md](levels.md)). Confirm the order.

## Closed 13 Dec (night run, ADR 0058)

1. Whole-plan elements (slab, screed, structural floor, roof): measured at the storey per building, from the
   frame's outline inside the external walls less named voids, never a sum of rooms; a whole-plan entry under
   0.9 x the outline is a code question ([stages/3-house.md](stages/3-house.md), ADR 0058).

## Closed 12 Dec after the deep dive

11. Holdout coverage bar: 85% of counted firm lines, pooled over F-003, F-006, F-010 (coordinator for Florin, 13 Dec;
    [rules register](../rules-register.md)).

10. Status of ADR 0056: it stays on hold until dictionary v2 exists, as ADR 0057 says (deep dive 2, N11).

2. Which nodes have rooms: each node carries `measured_at` and `line_at` ([levels.md](levels.md), M6).
3. Two meanings of type: a job's codes go in `type_codes[]` on the entry, typed by the ladder; the entry points to
   a dictionary type ([levels.md](levels.md), [model.md](model.md), C2, m1).
5. Counts against the schedule: a house count that differs is a question, not a fail ([stages/3-house.md](stages/3-house.md), M3).
6. Schedule use check: schedule kinds, normalised tags, the revision rule, and the ladder's label checked in the
   cited page text ([stages/2-keyset.md](stages/2-keyset.md), C2, M3).
7. Short-circuit denominator: every firm line counts; both shares reported (document source, all); firm lines are
   placed once per job before the house ([stages/6-score.md](stages/6-score.md), C3, C4).
