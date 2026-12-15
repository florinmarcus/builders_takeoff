# Expected set: settle the lines two rewrites disagree on (W1.86, ADR 0085)

A building firm's take-off lines were each placed twice, independently, on a node of our data dictionary (with a
building and, for nodes measured per storey, a storey). The two placements disagree on the lines below. You settle
each one by reading the drawings: the page readings are given below. Nothing else exists for this task.

Our nodes are given as `[node id, unit, level, what it is]`. A node at level `storey` or `room` takes a storey
(`all` when the line covers the whole building or names no storey); a node at `job` or `building` takes none.
Groups 0, 8, 9 and over sit on building `site`.

## What to give, per disputed line: exactly one answer

- `pick`: `run1` or `run2` when one placement is right; `other` when neither is, then give your own placement
  (`outcome` `node` with `node`, `building`, `storey`, and `dimension` only when the line's unit is not the node's
  and the line's own text prints the converting thickness, height or width, copied exactly; or `outcome` `no_node`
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
