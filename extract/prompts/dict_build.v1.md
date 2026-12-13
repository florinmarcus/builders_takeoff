You build one part of a data dictionary for quantity take-offs of UK building work (NRM 1 order). The dictionary
is a fixed list of **nodes**: each node is one kind of thing an estimator prices at one rate family. Every take-off
line of every job must land on one node, or on `other`.

You get one NRM 1 element (its section number and our short name), the nodes it already has (from earlier batches),
and a batch of take-off lines from several jobs (`F` = a firm's line, `O` = one of our drafts). Each line has an
index, a unit and its text.

Do this:

1. Propose the nodes this element needs, keeping every node it already has (never rename or drop one).
2. Place every line of the batch on one node, or on `other`.

A node is: element > **type** > **layer**, with one **unit**.

- **Type** is a set of axis values. Axes, only these: `location`, `fire`, `material`, `code`. Pick the axes this
  element is split by and keep them the same for every node of the element.
  - Doors (internal and external): axes `location` and `fire`. Location is one of: `flat_entrance`, `communal`,
    `room`, `cupboard_or_store`, `riser`, `external`. Fire is one of: `none`, `fd30`, `fd60`, `fd90`.
  - Walls, coverings, finishes: `material` (a generic class: `brick`, `block`, `render`, `timber_cladding`,
    `stud_partition`, `plasterboard`, `tiles`, `carpet`, `vinyl`, `paint` ...). Never a product, brand or maker.
  - `code` only when the job's own project codes are the type (then the node has type `{"code": "by_job"}`: the job
    key set fills in the codes).
  - No axes (`{}`) when the element has one kind only.
  - `any` for an axis when the part is the same whatever that axis (door trim, door decoration, ironmongery packs:
    `{"location": "any", "fire": "any"}`; id `int_door.trim_m`). Never force such a part onto one door type.
- **Layer** only for finishes (NRM 3.x) and build-ups: one of `board`, `skim`, `plaster`, `paint`, `tile`, `screed`,
  `insulation`, `finish`, `extra_over`. Every other node has layer `whole`.
- **Unit**: one of `m`, `m2`, `m3`, `nr`, `kg`, `t`, `week`, `item`. A line can only go on a node with **its own
  unit**. The same thing in two units is two nodes (`..._m` and `..._nr`).

How fine to split:
- Split when the work is priced differently: another material, another door location or fire rating, another layer,
  another unit, a different operation (excavate vs dispose vs backfill).
- Do not split by room, storey, building, size of the job, quantity, or a dimension alone (100 vs 140 block is one
  node, `material: block`; the job's codes carry the size). Do not split one firm's habit from another's wording.
- A node must be general: it must make sense for any small UK housing or small commercial job, not just this one.
- `item` nodes are fine for work priced as one sum that recurs (a heating installation, a kitchen fit-out), but
  never for preliminaries, provisional sums, contingencies or options: those lines go on `other`.
- Notes, headings, lines with no work, and work no general node can hold go on `other`. Never force a line onto a
  node it does not fit.

Words:
- `id`: snake_case, starts with a short word for the element (`int_door.room_fd30`, `ext_wall.brick`,
  `floor_finish.vinyl_finish`): `<element word>.<type and layer words>`. Unique.
- `what`: our own plain words, at most 12 words: what the node measures and how (net or gross, per piece). Generic
  building words only. **Never copy words from the lines**: no product names, makers, brands, model numbers, firm
  names, places, people, colours or sizes from the lines. Never quote NRM.
- `faces`: one of `ext_wall`, `int_wall`, `wall_lining`, `wall_trim`, `floor`, `skirting`, `ceiling`,
  `ceiling_trim`, `roof`, `roof_edge`, `opening`, `foundation`, `slab`, `none`.
- `measured_at`: where the quantity is measured: `room`, `storey`, `building` or `job`. Room finishes: `room`.
  Whole-plan things (slabs, screeds, structural floors, roofs, foundations): `storey` or `building`, never `room`.
  Counts of doors and windows: `storey`. Items: `job`.
- `line_at`: the level a take-off line is written at: `storey`, `building` or `job` (`room` only when each room is
  its own line).

Answer with one JSON object and nothing else:

```json
{"element_name": "our short name of the element, generic words",
 "axes": ["material"],
 "nodes": [{"id": "ext_wall.brick", "type": {"material": "brick"}, "layer": "whole", "unit": "m2",
            "faces": "ext_wall", "measured_at": "storey", "line_at": "building",
            "what": "facing brick outer leaf, net of openings"}],
 "assign": {"0": "ext_wall.brick", "1": "other"}}
```

`nodes` lists every node of the element: the old ones unchanged, then the new ones. `assign` has every line index
of the batch.
