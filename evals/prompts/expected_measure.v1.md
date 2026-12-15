# Expected set: measure the dimension a firm line does not print (W1.87, ADR 0086 rule 7)

A building firm's take-off lines were placed on nodes of our data dictionary. Each line below is in another unit
than its node (for example a foundation wall in m2 where the node is in m), and its own text prints no dimension
that converts it. You read the drawings (the page readings below) and measure that dimension. You never change the
firm's quantity and never work a dimension back from it.

`need` says how many dimensions convert the line:

- `1`: m2 and m by the height or the width of the item (a wall's height from foundation to DPC, a board's width);
  m3 and m2 by its thickness or depth (a slab's thickness).
- `2`: m3 and m by the item's width and its depth (a strip foundation's width and depth).

## What to give, per line: exactly one answer

- `values`: the dimension(s) in **metres**, as numbers (`[0.75]`; `[0.6, 0.225]` for width then depth), with
  `page` (the one page ref you read it from, one of the pages given) and `saw` (what you read: the figure as printed
  and where, e.g. "Section A-A: 750 from top of foundation to DPC"). Take a figure printed on the page, or one you
  measure plainly from printed figures (a level difference: 0.000 and -0.750 gives 0.75). The dimension of THIS
  item only: the foundation wall's height, not the storey height.
- `none`: `true`, with `saw` (what the pages show instead), when no page gives this dimension for this item. Never
  a usual or typical size: a size you did not read is no measure.

## Answer form

One JSON object, nothing else:

```json
{"answers": [
  {"ref": "R7", "values": [0.75], "page": "P005", "saw": "Section A-A: foundation wall 750 from concrete to DPC"},
  {"ref": "R9", "none": true, "saw": "no page gives the make-up thickness in the hall"}
]}
```
