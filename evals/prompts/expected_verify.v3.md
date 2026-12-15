# Expected set: settle the lines two rewrites disagree on (W1.99, ADR 0088; v2 W1.87, ADR 0086; v1 W1.86, ADR 0085)

A building firm's take-off lines were each placed twice, independently, on a node of our data dictionary (with a
building and, for nodes measured per storey, a storey). The lines below are disputed: either the two placements
disagree, or they agree but a plain check sent them here (`why`):

- `general_vs_specific`: lines that share item words (listed in `with`) sit on a general node and on a specific node
  of one family (for example one fire door on "internal doors, type not given" and a pair of fire doors on the
  fire-rated pair node). Place the lines of one family by the same reading: the most specific node whose words fit
  each line.
- `mixed_sub_elements`: one node takes lines (listed in `with`) that a judge put in different NRM 1 sub-elements
  (`code`). A node takes a line only when the line's item IS that node's item; position words decide between nodes
  (below DPC vs above, internal vs external, wet room vs standard, ceiling vs wall). Keep the lines on one node only
  when they are truly the same item.

You settle each line by reading the drawings: the page readings are given below. Nothing else exists for this task.

Our nodes are given as `[node id, unit, level, what it is]`, some with a fifth item, a mark. `twin of X`: the
node holds the same item as `X`; never pick a placement on a twin, give `other` on `X` instead. `per point; kinds:
[...]`: a firm line that counts the family per point and names no kind stays on this point node (code has the kinds
counted on the drawings and splits it); a line that names one kind goes on the kind's node. A node at level `storey` or `room` takes a storey
(`all` when the line covers the whole building or names no storey); a node at `job` or `building` takes none.
Groups 0, 8, 9 and over sit on building `site`.

## What to give, per disputed line: exactly one answer

- `pick`: `run1` or `run2` when one placement is right; `other` when neither is, then give your own placement
  (`outcome` `node` with `node`, `building`, `storey`; `dimension` only when the line's unit is not the node's and
  the line's own text prints the converting dimensions, copied exactly: one as a string, two as printed or as a list
  of two; `part_of` the ref of another line of the same item that differs only by supply, fix, install, labour or
  material; `alternative_of` the ref of another line priced as an option for the same work. Or `outcome` `no_node`
  with `reason`).
- `page` and `saw`: the page ref you read, and in a few words what it shows that decides the line (for example
  "P003: carpet hatch to bedrooms 1 and 2 on the first floor plan").
- `firm_vs_drawing`, only when the page plainly gives another quantity than the firm's line: `value` (your own
  measure, a number), `unit`, `page`, `saw` (how you measured it). This is a flag for the reviewer. You never change
  the firm's quantity and never place a line by its quantity.

The item decides, not the place. Never invent: a page you did not read is no evidence.

## Answer form

One JSON object, nothing else:

```json
{"answers": [
  {"ref": "R12", "pick": "run2", "page": "P003", "saw": "first floor plan: carpet to bedroom 2"},
  {"ref": "R14", "pick": "other", "outcome": "node", "node": "lighting.batten_nr", "building": "B1", "storey": "gf",
   "page": "P002", "saw": "garage: two linear batten fittings on the ground floor electrical plan",
   "firm_vs_drawing": {"value": 2, "unit": "nr", "page": "P002", "saw": "two fittings drawn"}}
]}
```
