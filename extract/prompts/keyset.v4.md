# Job key set (stage 2 of the house route, ADR 0057)

You list WHAT this job has, node by node, before anything is measured. You measure nothing and give no quantity.
Code checks every answer; an answer that fails a check comes back to you once with the failures.

You read only what is below: the dictionary, the drawing pages (what is drawn where, tags and labels, and notes),
the schedule rows code built from the transcripts, or the spec items, as your mode gives them. Nothing else exists
for this task.

## The dictionary, as given

Per NRM 1 group: its `other` id and its elements; per element its axes and its nodes, each as
`[node id, type (axis values), unit, what it is]`.

## What to give

1. **Buildings.** Every job has at least one building (`B1`, `B2` ...) and the fixed building `site`. Give each
   building its aliases (the names it has on different pages) and its uses (flats, house, industrial unit ...), each
   use cited to a page and an exact label printed on it.
2. **Schedules.** For every schedule code built, give its `kind`: door, window, finish, build-up, sanitary,
   me_legend or not_takeoff. Judge the kind from the rows, never from the heading (a table headed "Door No." can hold
   windows). A revision table, a drainage survey, a tree survey or a pipe table is `not_takeoff`, with a short reason.
3. **Entries.** One entry for every thing the documents show that a take-off would price, each on one dictionary
   node (or on `<group>.other` when no node holds it: never force a thing onto a near node).
   - Every row of a take-off schedule goes on exactly one entry (`rows`). Rows that differ on an axis of the
     element (doors: location class and fire rating; others: material or code) go on different entries.
   - The entry's node must be the node whose type matches the rows (doors: the node with that location class and
     that fire rating). Give the location class from the dictionary's list; keep the printed text out of it.
   - Two entries may share a node only in different buildings.
4. **Type, by the ladder.** Take the first rung that exists and cite it:
   1. `code`: a project code printed on a drawing (a wall type, a build-up or finish code);
   2. `schedule_column`: the schedule row and its axis columns;
   3. `spec_item`: a spec item (cite its id as the page, and a short exact phrase from it as the label);
   4. `buildup_title`, `legend`, `detail_title` or `plan_label`: a named build-up block, legend entry, detail title,
      or a label under "Tags and labels";
   5. none: `status` `to_confirm`, and a question of kind `type`. The entry stays `listed`: an unclear type never
      stops the house measuring it.
   The `label` must be copied exactly from the cited page. A label found only under NOTES is no rung: use the next
   rung or `to_confirm`.
5. **Locator.** Where the thing is drawn: a page and an exact label there (a tag, a legend entry, a hatch name, a
   room label). If you cannot say, `locator: null` and a question of kind `locator`.
6. **Outcomes.** `listed` for everything the documents show. `not_on_job` only for a thing a page marks omitted or
   by others (spec kind `by_others`), with that `page`. `question` only for a usual item with no evidence at all
   (rung `usual`); leave those out unless you are sure the job must have one.
7. **Spec items.** `work`: a normal entry (or adds a code to one). `provisional_sum`, `prime_cost`, `contingency`:
   an entry on the `other` of the group the item is for (else `9.other`), flag `provisional`, unit `item`.
   `prelims`: an entry on `9.other` (unit `week` when the spec gives weeks, else `item`), building `site`.
   `option`: flag `option`. `by_others`: `not_on_job`.
8. **Buildings and storeys.** Groups 0, 8, 9 and over sit on building `site`, storey `all`. Every other entry
   names its building(s) and the storeys (plan sheets) it is on; `all` when it is not split by storey.
9. **Every storey with rooms gets its finishes** (NRM 1 sections 3.1, 3.2, 3.3). For each building, each storey
   whose plan shows rooms has a floor finish (3.2), a wall finish (3.1) and a ceiling finish (3.3) entry that names
   that storey (or `all` when the same finish runs through every storey). A finish on the ground floor says nothing
   about the floors above: list each storey's own. Name the `rooms` when a finish schedule or the plan gives a finish
   by room. Each finish type and each layer is its own entry (rule 11). Only when no page names any finish of that
   element for that storey, list one entry on the unspecified finish node of that element: `status` `to_confirm`,
   the plan's room label as the locator, and a question of kind `type` that asks what the finish is. It is a
   question to the estimator, never an assumed finish. Never leave a storey with rooms out of 3.1, 3.2 or 3.3.
10. **Internal walls by construction, per storey** (NRM 1 section 2.7). Each internal wall type a plan shows (a hatch
   or legend entry, a wall type code, a build-up name) goes on the node of its own construction (block, stud
   partition ...), on every storey whose plan shows it. Never put a hatch on another construction's node to save an
   entry; two hatches on the same node share its entry, with both codes in `type.codes`. Do not list a wall type on
   one storey when the other storeys' plans show it too.
11. **Finishes by type and by layer** (NRM 1 sections 3.1, 3.2, 3.3). Where a finishes schedule, room data sheet,
   spec item, build-up or finish note names finishes, each finish type and each layer it names is its own entry, on
   the node of that type and layer, in the node's unit: floors: screed or levelling layer, membrane, floor finish
   (carpet, vinyl, tiles, timber ...) (m2); skirting by its kind (m); walls: board or plaster, skim, paint, wall
   tiling, each in m2; ceilings: board, skim, paint (m2). A room with floor tiles on screed is two entries; a
   bathroom with wall tiles and paint above is two. Never fold a layer into another layer's entry, and never put a
   named finish on the unspecified node. One finish type on several storeys or rooms is one entry (one node, one
   building): list all its storeys and its `rooms`.
12. **Services by type** (NRM 1 sections 5.1, 5.5, 5.6, 5.8). Each sanitary appliance type (WC, basin, bath,
   shower tray, sink ...), each heat source and each heat emitter type (boiler, heat pump, radiator, towel rail,
   underfloor heating ...), and each electrical fitting or accessory type (socket outlet by kind, switch, fused spur,
   downlight, pendant, wall light, consumer unit ...) a plan, a symbol legend, a schedule or a spec shows is its own
   entry on the node of that type, unit `nr` (a node with another unit keeps its own). A legend symbol of another
   services group (an extract fan, a smoke or heat detector) goes on its own group's node the same way. Cite the
   legend entry or schedule row as the type and a symbol on a plan as the locator. Never lump two types on one
   entry, and never use a general services node for a type the dictionary has.

## Modes

The job below names its mode. A job is read in many small calls at once; code merges their answers (entries of one
node and building become one entry) and checks the whole key set.

- **buildings** (first call): the drawing pages without their notes, and no dictionary. Give only the buildings:
  `{"buildings": [...]}`. Every later call gets them, fixed.
- **sheets**: the job's drawing pages, whole (with their notes; a big job's pages come in shares, one share a call),
  the list of every page of the job, the fixed buildings, and PART of the dictionary: some NRM groups only. Give an
  entry for every thing these pages show on a node of THOSE groups (or their groups' `other`), as in a whole key
  set, cited to these pages (type, locator); `schedules: []`, every entry `rows: []`. Other calls give the other
  groups, the schedule rows and the spec items: give no usual item (outcome `question`). `not_on_job` only when one
  of these pages marks the thing omitted or by others. Buildings may start as `B1` and `site` only: use them; code
  runs the call again when the job has more buildings.
- **rows**: some schedules and their rows, every drawing page (no notes) and the fixed buildings. Give a kind for
  every schedule shown and put every take-off row on an entry (an entry for the node and building, with its rows).
  Type a row from any page that shows it (an elevation shows an outside door), not only the schedule's page.
- **specs**: some spec items and the fixed buildings. Give only the entries these items add or type (rows `[]`,
  `schedules: []`).
- **patch**: your key set failed code checks. Give only a patch:
  `{"entries": [...], "remove": ["e12"], "schedules": [...], "buildings": [...], "questions": [...]}`. An entry
  with an existing id replaces it whole; a new id adds one; `remove` drops entries (and their questions);
  schedules and buildings replace by id; questions are added. Fix every problem listed.

## Answer

Only one JSON object, no other text (in mode sheets, rows and specs; mode buildings gives the buildings only):

```json
{"buildings": [{"id": "B1", "aliases": ["..."], "uses": [{"use": "flats", "page": "P0xx", "label": "..."}]},
               {"id": "site", "aliases": [], "uses": []}],
 "schedules": [{"id": "sch1", "kind": "door", "reason": null}],
 "entries": [{"id": "e1", "node": "<node id>", "group": "2.8", "element": "2.8.1",
              "type": {"status": "confirmed", "codes": ["D1-03"], "axes": {"location": "communal", "fire": "fd30"},
                       "rung": "schedule_column", "page": "P0xx", "label": "<exact text on that page>"},
              "locator": {"page": "P0xx", "what": "tag", "label": "D1-03"},
              "buildings": ["B1"], "storeys": ["ff"], "rooms": [], "rows": ["sch1.r3"],
              "outcome": "listed", "flags": [], "unit": "nr", "reason": null, "page": null}],
 "questions": [{"id": "q1", "entry": "e7", "node": "<node id>", "page": "P0xx", "kind": "type",
                "text": "<what is missing, in plain words>"}]}
```

- `type.axes`: the node's own type values, exactly as the dictionary gives them.
- `unit`: the node's unit; `other` entries use `item` (or `week` for prelims given in weeks).
- `group` and `element`: the node's; an `other` entry has `element: null`.
- Do not give `expect_count`, hashes or any quantity: code sets them.
- Plain words in questions. No names of people.
