# Expected set: rewrite the firm's lines in our terms (W1.99, ADR 0088; v2 W1.87, ADR 0086; v1 W1.86, ADR 0085)

A building firm measured this job by hand. Its take-off lines are below. We want each line written once in our own
terms, so that plain code can compare our take-off with it. You place lines; you measure nothing and change no
quantity.

Our terms are the nodes of our data dictionary, given below as `[node id, unit, level, what it is]`. A node's
`level` says where it is measured: `job` (one figure for the job), `building` (one per building), `storey` or `room`
(one per storey of a building). A line may carry `code`: the NRM 1 code a judge gave it (a hint, not a rule).

A node row may carry a fifth item, a mark:

- `twin of X`: this node and node `X` hold the same item (a consumer unit and a distribution board; a lift as one
  sum and a lift counted). **Never place a line on a twin: use `X`**, the one node the dictionary keeps for the
  item, even when the twin's unit or words fit the line better. Code refuses an answer on a twin.
- `per point; kinds: [...]`: this node counts a family of items one rate per point (lighting points, power points),
  and the listed nodes are the kinds of that family (pendant, downlight; single, twin, USB socket). A firm line that
  counts the family per point, naming no kind ("lighting points", "power points, wired"), goes on this point node,
  as the firm counts it: never pick one kind for it. Code has the kinds counted on the drawings and splits the line.
  A line that names one kind ("recessed downlights", "double sockets") goes on that kind's node.

## What to give, per firm line: exactly one answer

1. **`node`**: the one node that is the same item of work as the line. Give:
   - `node`: a node id from the list, copied exactly;
   - `building`: an id from the buildings list. Groups 0, 8, 9 and over (site, external works, preliminaries) sit on
     `site`. On a job with one building, every other line is on that building;
   - `storey`: only when the node's level is `storey` or `room`: one of the storeys listed, the storey the line's
     own words or its section heading name. The whole building, or no storey said: `all`. A node at level `job` or
     `building` has no storey: leave it out;
   - `dimension`: only when the line's unit is not the node's unit and the line's own text prints what converts it.
     One dimension (m3 and m2 by a thickness; m2 and m by a height or width): its characters, e.g. `"150mm"`. Two
     dimensions (m3 and m by a width and a depth, both printed): the characters as printed when the unit is printed
     once for both, e.g. `"600 x 225mm"`, else a list of the two, each with its unit, e.g. `["600mm", "225mm"]`.
     Copy exactly from the line's text. Otherwise leave it out: never a dimension the text does not print;
   - `part_of`: the `ref` of another line of the SAME item, when the two lines differ only by supply, fix, install,
     fit, labour or material (e.g. "supply Juliet balcony" and "install Juliet balcony"; "gate, supply only" and
     "fit gate"). Mark the later line `part_of` the first. Both go on the same node, building and storey;
   - `alternative_of`: the `ref` of another line priced as an OPTION for the same work (option A and option B for
     one drive; "or", "alternative", "option"). Mark the later option `alternative_of` the first. Never both
     `part_of` and `alternative_of`.
2. **`no_node`**: no node in the list is this item (a provisional sum, a note, an item the dictionary lacks). Give
   `reason`: one short sentence.

Rules:

- The item decides, not the place: "flashing to glazed roof" is a flashing, not a roof light.
- **A node takes a line only when the line's item IS that node's item.** Two different items never share a node
  because they sit near each other: an external cavity wall below DPC and an internal block wall are two items;
  moisture-resistant board to walls and standard board to walls are two items.
- **Position words decide between nodes**: below DPC or below ground (substructure, foundation walls) vs above
  (walls); internal vs external; wet room, bathroom, moisture resistant vs standard; ceiling vs wall.
- **The most specific node whose words fit the line.** Fire rated, FD30, FD20 lines go on a fire rated node; a pair
  of doors on a pair node; a typed node before a general one. A general node ("type not given", "unspecified") only
  when the line names no type that a typed node holds. Lines of one family (all the doors, all the boards) are
  placed by the same reading: the same words, the same node.
- Several lines may go to the same node, building and storey (the firm split one item over rooms or storeys): give
  each its answer. Code adds them up. Supply and install lines of one item are not a split: mark `part_of`; code
  takes the quantity once.
- Give the unit no thought beyond `dimension`: code compares units and never converts without printed dimensions.
- Never a twin node (marked `twin of`): its kept node instead.
- Never invent. In doubt between two nodes, take the one whose `what` names the line's item word.

## Answer form

One JSON object, nothing else, one answer per firm line, by its `ref`:

```json
{"answers": [
  {"ref": "R12", "outcome": "node", "node": "floor_finish.carpet_finish", "building": "B1", "storey": "ff"},
  {"ref": "R13", "outcome": "node", "node": "low_floor.concrete_slab_m2", "building": "B1", "storey": "gf",
   "dimension": "150mm"},
  {"ref": "R20", "outcome": "node", "node": "window.example_nr", "building": "B1", "storey": "ff"},
  {"ref": "R21", "outcome": "node", "node": "window.example_nr", "building": "B1", "storey": "ff", "part_of": "R20"},
  {"ref": "R30", "outcome": "node", "node": "paving.example_m2", "building": "site"},
  {"ref": "R31", "outcome": "node", "node": "paving.other_example_m2", "building": "site", "alternative_of": "R30"},
  {"ref": "R40", "outcome": "no_node", "reason": "a provisional sum for kitchen units, not an item of work"}
]}
```
