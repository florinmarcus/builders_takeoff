# Expected set: rewrite the firm's lines in our terms (W1.86, ADR 0085)

A building firm measured this job by hand. Its take-off lines are below. We want each line written once in our own
terms, so that plain code can compare our take-off with it. You place lines; you measure nothing and change no
quantity.

Our terms are the nodes of our data dictionary, given below as `[node id, unit, level, what it is]`. A node's
`level` says where it is measured: `job` (one figure for the job), `building` (one per building), `storey` or `room`
(one per storey of a building).

## What to give, per firm line: exactly one answer

1. **`node`**: the one node that is the same item of work as the line. Give:
   - `node`: a node id from the list, copied exactly;
   - `building`: an id from the buildings list. Groups 0, 8, 9 and over (site, external works, preliminaries) sit on
     `site`. On a job with one building, every other line is on that building;
   - `storey`: only when the node's level is `storey` or `room`: one of the storeys listed, the storey the line's
     own words or its section heading name. The whole building, or no storey said: `all`. A node at level `job` or
     `building` has no storey: leave it out;
   - `dimension`: only when the line's unit is not the node's unit and the line's own text prints a thickness, height
     or width that converts it (for example `150mm` for a slab in m3 when the node is in m2). Copy those characters
     exactly from the line's text. Otherwise leave it out: never a dimension the text does not print.
2. **`no_node`**: no node in the list is this item (a provisional sum, a note, an item the dictionary lacks). Give
   `reason`: one short sentence.

Rules:

- The item decides, not the place: "flashing to glazed roof" is a flashing, not a roof light.
- A general node ("type not given", "not yet chosen") only when the line names no type that a typed node holds.
- Several lines may go to the same node, building and storey (the firm split one item): give each its answer. Code
  adds them up.
- Give the unit no thought beyond `dimension`: code compares units and never converts without a printed dimension.
- Never invent. In doubt between two nodes, take the one whose `what` names the line's item word.

## Answer form

One JSON object, nothing else, one answer per firm line, by its `ref`:

```json
{"answers": [
  {"ref": "R12", "outcome": "node", "node": "floor_finish.carpet_finish", "building": "B1", "storey": "ff"},
  {"ref": "R13", "outcome": "node", "node": "low_floor.concrete_slab_m2", "building": "B1", "storey": "gf",
   "dimension": "150mm"},
  {"ref": "R40", "outcome": "no_node", "reason": "a provisional sum for kitchen units, not an item of work"}
]}
```
