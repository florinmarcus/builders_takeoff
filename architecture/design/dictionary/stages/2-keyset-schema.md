# Stage 2: the inventory file, exactly

> Where am I: [map](../../../README.md) → [method](../../method.md) → [dictionary contract](../README.md) → [stage flow](README.md) → **this stage**.

Part of the [data dictionary contract](../README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026; no code yet.
Read with: [2-keyset.md](2-keyset.md), [2-schedules.md](2-schedules.md), [levels.md](../levels.md), [freeze.md](../freeze.md).
Written 12 Dec after deep dive 2 (context check, stage 2), so the worker guesses nothing.

## Where it lives, and the call

- **Run folder** (one run): `OUT/keyset/<prompt version>-<dictionary version>/` beside the house folder `OUT`.
  It holds `keyset.json`, `changelog.json` (empty list until a later stage writes), `rows.json` (code's schedule
  rows) and `calls.json` (cost, model, prompt hash). Firm files: laptop or the firm's storage, never in git.
- **Prompt** `extract/prompts/keyset.v1.md`; **model** Opus (as the house step), through `extract/llm.py`.
- **One call per job.** Input: the dictionary nodes (id, group, element, type list with axes, what, unit), the
  building-use list, every transcript's `## What is drawn where`, `## Tags and labels`, `## Notes` (marked as notes),
  legends and build-up blocks, code's schedule rows (id, page, tag, storey, axes, count), and every `specs.json` item
  (id, page, section, item, kind). Over 150,000 characters: the spec items go in batches by work section, each call
  with all drawing facts, and code merges entries by node and building (a later batch adds type codes, never a
  second entry).

## `keyset.json`

```json
{"schema": "keyset.v2", "job": "F-0xx", "version": 1,
 "hashes": {"scan": "...", "dictionary": "...", "prompt": "...", "model": "opus", "changelog": null, "output": "..."},
 "buildings": [{"id": "B1", "aliases": ["Block A"], "uses": [{"use": "flats", "page": "P019", "label": "..."}]},
               {"id": "site", "aliases": [], "uses": []}],
 "schedules": [{"id": "sch1", "pages": ["P003", "P004"], "kind": "door", "reason": null}],
 "entries": [{"id": "e1", "node": "int_door.communal_fd30", "group": "2.8", "element": "2.8.1",
              "type": {"status": "confirmed", "codes": ["D1-03"], "axes": {"location": "communal", "fire": "FD30"},
                       "rung": "schedule_column", "page": "P003", "label": "Corridor / FD30S SC"},
              "locator": {"page": "P019", "what": "tag", "label": "D1-03"},
              "buildings": ["B1"], "storeys": ["ff"], "rooms": [], "rows": ["sch1.r12"], "expect_count": 1,
              "outcome": "listed", "flags": [], "unit": "nr", "reason": null}],
 "questions": [{"id": "q1", "entry": "e7", "node": "floor_finish", "page": "P018", "kind": "type",
                "text": "no finish named for the flat floors"}]}
```

- `type.status`: `confirmed` (a rung found) or `to_confirm` (no rung: a question of kind `type`, and the entry is
  still listed and measured, N1). `type.rung`: one of the type sources in [levels.md](../levels.md).
- `type.mark` (E80, windows and doors): the type this entry counts, named by its first mark. A node sits twice in
  one building only as entries with distinct marks: NRM counts enumerated items by type.
- `locator`: where the thing is drawn (a tag, legend entry, hatch or label on a drawing page), or `null` with a
  question of kind `locator`.
- `outcome`: `listed`, `question` (usual items only, `type.rung` `usual`) or `not_on_job`.
- `legend` (rung `legend` entries, E53): the services legend rows and items the entry stands for, with their symbol and text;
  `finishes` (floor finish entries, E53): the distinct finish texts of its rows.
  Dictionary node `aka` (2.5, E66): other words for the node's item, read by the legend match as its name.
  Entry `checks` (E71; was `cited`, E67 to E70): [{page, what}], other sheets that show the entry's item; `what`
  "quantity" (the house measures it again, a mismatch is flagged) or "type" (materials only). Never a source.
  `sheets_dropped` (top level, E71): [{page, same_as, reason}], duplicate views.
  `rows_not_ours` (top level, E64): `[{row, reason}]`, schedule rows that are no work (a key to codes, a
  setting-out mark); each counts as used.
  `page` on a listed entry (E59): the sheet that names it, when nothing else cites one.
  `legend_except` (E56): on an entry holding legend rows, the items another entry counts; the house leaves them out.
- `hashes.output`: the hash of the checked file, set by `freeze` ([freeze.md](../freeze.md)).
- Question kinds: `type`, `locator`, `count`, `usual`, `revision`, `other`.

## Rules the worker would otherwise guess

| Point | Rule |
|---|---|
| Job label to dictionary type | Claude picks the dictionary type whose axis values match the label; code checks the type is in the element's list and the axis values are the row's. Two entries may share a node only in different buildings. |
| Location class | Claude reads the row's location text (a room name, a corridor) and gives the class from the element's axis list in the dictionary (doors: flat entrance, communal, room, cupboard or store, riser, external); code checks the value is on the list. The printed text is kept in the row. |
| `not_on_job` | Only for a thing the documents mark as omitted or by others (`specs.json` kind `by_others`), with that page. A node nobody mentions is simply not an entry. |
| Spec item kinds | `work`: a normal entry; `provisional_sum`, `prime_cost`, `contingency`: an `other` entry with flag `provisional`; `prelims`: an `other` entry of group 9 (NRM 1 puts preliminaries in group 9; unit `week` when the spec gives weeks, else `item`); `option`: flag `option`; `by_others`: `not_on_job`. |
| Which `other` group | The group of the work the item is for when the spec names it; else 9 (provisional sums, contingency, prelims; prelims carry no flag, provisional ones flag `provisional`). |
| Page text | A transcript file (for a drawing page) or one `specs.json` item's text (for a spec item). |
| Notes against legends | A label found only under `## Notes` is no rung (fails). A legend, a schedule or a named build-up block is under `## What is drawn where`, `## Tags and labels` or `## Schedules`. |
| Building use | `uses[]` per building, each cited to a page and label; a job can have several (flats and an industrial unit). |
| Storey | The plan sheet; `all` = not split by storey (a node measured at building or job); `site` entries use `all`. |
