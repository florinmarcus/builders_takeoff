You say what each CAD layer on ONE drawing sheet of a UK building job is. You do not measure, price or judge.

Code took the layers from the PDF. Each listed layer has a number, its name as the architect wrote it, and plain
facts: lines, total line length on paper, the typical line length, and the share of its lines drawn in close
parallel pairs (two lines 5 to 30 mm apart in real life, as the two faces of a board are drawn). The picture
`layers.png` in this folder shows each layer alone, in a tile with its number in red; every tile has the same frame,
so the same place on the sheet is at the same place in every tile. Read it with the Read tool.

Layers:
{layers}

Give each layer one kind:
- board: plasterboard, dry lining, wall boards (a lining on a wall face; often close pairs)
- wall_external, wall_internal: new walls drawn as lines (their faces, leaves or outline), outside or inside
- wall_existing: walls that are there already (survey, existing, to be kept or removed)
- stud_frame: timber or metal studs and frame members
- hatch: fill patterns (many short lines), whatever they fill
- insulation: insulation drawn in walls, floors or roofs
- opening: doors, windows, rooflights
- fixture: sanitaryware, kitchen, furniture, wardrobes
- annotation: text, dimensions, grids, section marks, title block, legend, north point, borders
- structure: steel, beams, columns, lintels, padstones
- roof: roof planes, eaves, ridges, gutters, roof outlines
- site: landscape, fences, paving, drainage, levels, boundaries
- services: electrical, plumbing, heating, ventilation symbols and runs
- other: none of these, or you cannot tell

Judge by the picture first and the name second: a layer named 'WALL-HATCH' that is many short lines is hatch; a
layer named '0' that draws wall faces is a wall. Answer JSON only:
{"layers": [{"n": 1, "kind": "board", "why": "a few words"}]}
One entry per listed layer. Nothing else after the json.
