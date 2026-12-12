# Open questions (not decided: ask Florin or the coordinator)

Part of the [data dictionary contract](README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026; no code yet.
Do not guess these. A worker who meets one stops and asks.

## Open

1. **Whole-plan elements vs "storey = sum of rooms".** The house-depth note says slab, screed, structural floor
   and roof must come from the plan outline per storey, never the sum of room areas (14.9 money points). Nodes now
   carry `measured_at` ([levels.md](levels.md)), but which level outline elements take (storey, from the outline;
   or rooms that include corridors, walls and voids) is still open. Answer before the house is built.
4. **Layer position.** The key order puts layer last (after room), but merges dedupe by "NRM code > element > type
   > layer", so a layer is a separate dictionary node. The contract keeps layer on the node and last in the key. Confirm.
   (A firm line on two layers is now a set of nodes, [stages/5-judge.md](stages/5-judge.md); that does not settle this.)
8. **Second firm, B-004** carries totals only (ADR 0051). Is it in the union for the dictionary?
9. **Plugin route.** This contract is for the house route (`extract/`). Does the plugin's draft-takeoff skill take
   the same key set stage now, or later?
10. **Status of ADR 0056.** It is proposed and on hold. After the deep dive (C4) its candidates stay as they are
    (all dictionary nodes of the group); it gains sets of nodes per firm line and one placement per job. Should it
    stay on hold until dictionary v2 exists?
11. **Holdout coverage bar** (m3). The bar must be written before the holdout check runs. What is it?
12. **How a usual list is drawn** (C3). [build.md](build.md) proposes: a node the firm lines carry on every job of
    that building use. Confirm, or set another rule (for example most jobs, or a list Florin writes).

## Closed 12 Dec after the deep dive

2. Which nodes have rooms: each node carries `measured_at` and `line_at` ([levels.md](levels.md), M6).
3. Two meanings of type: a job's codes go in `type_codes[]` on the entry, typed by the ladder; the entry points to
   a dictionary type ([levels.md](levels.md), [model.md](model.md), C2, m1).
5. Counts against the schedule: a house count that differs is a question, not a fail ([stages/3-house.md](stages/3-house.md), M3).
6. Schedule use check: schedule kinds, normalised tags, the revision rule, and the ladder's label checked in the
   cited page text ([stages/2-keyset.md](stages/2-keyset.md), C2, M3).
7. Short-circuit denominator: every firm line counts; both shares reported (document source, all); firm lines are
   placed once per job before the house ([stages/6-score.md](stages/6-score.md), C3, C4).
