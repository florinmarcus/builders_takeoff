# Open questions (not decided: ask Florin or the coordinator)

Part of the [data dictionary contract](README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026; no code yet.
Do not guess these. A worker who meets one stops and asks.

1. **Whole-plan elements vs "storey = sum of rooms".** The house-depth note says slab, screed, structural floor
   and roof must come from the plan outline per storey, never the sum of room areas (14.9 money points). The rule
   here says the storey total is always the sum of its rooms. Do whole-plan nodes have no room level (the storey
   is measured from the outline), or must the rooms include corridors, walls and voids so they add up to the
   outline?
2. **Which nodes have rooms at all?** External walls, roofs, foundations and drainage have no room. Is room a level
   only for finishes and internal items?
3. **Two meanings of type.** The dictionary must hold a generic type list per element (door by use: flat entrance,
   communal, cupboard, double); a job's types are its own codes (D03, FC-01). The contract maps each job code to a
   dictionary type (`type_code` on the entry). Confirm, or should a job code be its own node?
4. **Layer position.** The key order puts layer last (after room), but merges dedupe by "NRM code > element > type
   > layer", so a layer is a separate dictionary node. The contract keeps layer on the node and last in the key. Confirm.
5. **Counts against the schedule.** The key set checks its counts against the schedule. Must the house count
   also equal the schedule (a fail), or may it differ with a question?
6. **How code checks "every schedule entry is used".** Code cannot read schedules from free text reliably. This page
   has Claude list the schedule rows in the key set and code check each row's code appears in the cited page text.
   Is that check enough?
7. **Short circuit denominator.** Do firm lines not on the drawings (prelims, provisional and PC sums, groups 0 and
   9 to 14; 3.4 money points in house-gaps) count in the 90% share? And are firm lines placed by the model (judge
   step, 3 votes) before the house? Today F-011 would be about 38%.
8. **Second firm, B-004** carries totals only (ADR 0051). Is it in the union for the dictionary?
9. **Plugin route.** This contract is for the house route (`extract/`). Does the plugin's draft-takeoff skill take
   the same key set stage now, or later?
10. **Statuses of ADR 0055 and 0056.** Both are proposed. ADR 0057 changes 0055's key set (before the house,
    from the scan) and keeps 0056's judge with job-key-set candidates. Should 0056 stay on hold until the v2
    dictionary exists?
