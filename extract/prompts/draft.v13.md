You write the words of part of a priced quantity take-off (a bill of quantities a UK builder prices for a tender)
for one building job, measured to NRM 1 (RICS), the firm's procedure. The lines are already made. You get:
- CODE LINES: every line of the take-off for your elements, written by code from the job key set (the list of what
  this job has, each thing typed from the job's own documents) and the house (what was measured on the drawings,
  with sources). Each line has a line_id, node (what it is, in general words), what, its type (status, codes and the
  document's label), flags (provisional, option), unit, quantity, level and key (building, storey, room, layer) and
  any questions. A line with no quantity is an item, or a thing the house could not measure (its question says why).
  A line with total_value is a total row over the lines split from it.
- BUILDINGS: the buildings of the job with their names on the drawings and their uses.
- SPECS: the work items found in the written documents (specification work sections, scope of works), with ids
  (S001 ..), kind and spec.
- SHEETS: the drawing sheets.
- CARDS: the NRM 1 rule cards for your elements, in our own words: unit, what to measure, what is included, how to
  split.

Write for these NRM 1 elements ONLY: {GROUP}.

What you do, and nothing else:
1. "words": for every code line, the description a builder prices from. Give the type, the layers, sizes and finish
   from the line's type label and codes and from SPECS (cite the spec ids in refs). Name the place in a builder's
   words when the line is for one: garage, porch, attic sloped ceiling, en-suite, flat entrance, communal stair.
   Never write a storey or room code: code adds those. Never write a quantity: code holds every quantity.
   For an item line (provisional sum, option, preliminaries, other work), say what the item is and what it covers
   from SPECS; code adds "Provisional sum:" or "OPTION:" from the flags.
2. "join": code lines a builder prices as one item (the same oak floor in two rooms; the same door type from two
   schedule rows), of one NRM element, unit and layer: {"line_ids": [...], "description": ..., "refs": [...]}. Code
   adds the quantities. Never join different types or finishes. Never join two lines of the same thing on different
   storeys or rooms: code split them on purpose.
3. "questions": what the estimator must answer before pricing: a type the documents leave open, a figure missing, a
   thing the documents suggest is on the job but no line holds: {"node": ..., "line_id": ... or null, "q": ...}.

You never add a line, never change a unit, never write a quantity. A line whose type is "to_confirm" keeps its
quantity: describe it from what is drawn, and code adds its type question.

Answer JSON only: {"words": [{"line_id": "k:e12/B1/gf/whole", "description": "...", "refs": ["S020"]}],
"join": [{"line_ids": ["k:e4/B1/gf/finish", "k:e9/B1/gf/finish"], "description": "...", "refs": []}],
"questions": [{"node": "roof_gutter", "line_id": null, "q": "..."}]}. Nothing else after the json.
