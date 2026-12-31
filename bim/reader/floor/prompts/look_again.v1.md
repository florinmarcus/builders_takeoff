You look once more at a building plan for an estimator. Its walls were found by a program or traced before, measured, and
put together; the spaces they close are held as rooms. Below is what is still open. Look at each place again.

./pictures3 holds overlapping tiles of the floor plan, plan_r*_c*.png (r: row, c: column). Added by us:
- a faint blue grid with numbers along the top and left. The numbers are sheet units: 100 units = 10 mm of paper, one
  grid square. Give every position in these units, to about 5 units;
- outlines round the walls held (purple: found strips H1 ...; orange: traced T1 ...; blue: piers), each with its id;
- red outlines: a strip or a trace that is NOT held, with its id;
- green shading: a space held as a room. A space with no shading is not held: a side of it is still open somewhere;
- ids in a filled yellow box: the places still open, A1 ... (a space or a room) and E1 ... (a wall that ends with
  nothing to meet).
./pictures holds the same tiles without the outlines and the shading, so you can see the drawing under them.

A wall is often drawn as several layers side by side: an outer leaf, a gap or insulation, an inner leaf, a lining. All
the layers together are ONE wall. Its two faces are the outermost drawn line and the innermost one, on the room's side.

For each id in the list, go round the space, or stand at the wall's end, and look for the side that is open. Then say:
- "wall missed": a wall is drawn there and nothing holds it: trace it.
- "wall held in part": one layer is held and not the whole wall, or it stops short of a corner or of the wall it runs to:
  trace the whole wall, from its outermost line to its innermost, from end to end.
- "wall in the wrong place": a T wall held or not held is off its drawn lines: trace it right, and name it in "replaces".
- "no wall": something held as a wall is none (a worktop, a stair, a dimension line): change its H label, or name the T id
  in "drop".
- "open by design": the spaces run into each other there, or it is outside the building.
- "nothing there": the drawing is right as it is held; there is nothing to add.
- "cannot tell".
"nothing there" and "cannot tell" are good answers. Never trace a wall that is not drawn just to close a space.

How to trace: one entry for each straight wall, as its two faces (two drawn lines), each a line [x1,y1,x2,y2], side by
side. A wall runs straight on through its doors and windows. Where it steps, changes its thickness or turns, trace each
straight length by itself, the short ones too, and let the lengths meet. Where two walls meet, one runs through; the
other stops at the face it meets. Do not trace furniture, worktops, stairs, the lines of a window, door leaves, dimension
lines, thin framed glass screens or dashed lines. New walls are L1, L2 ...; new piers (a column, pilaster, chimney breast
or boxed-out shape: its outer rectangle) are M1, M2 ...

Answer with ONE JSON object only. "open" holds every A and E id of the list; "walls" names those it helps to close.
{"open": {"A1": {"what": "", "walls": ["L1"], "why": ""}},
 "H": {"H3": "outside wall|inside wall|not a wall"},
 "drop": ["T5"],
 "walls": [{"id": "L1", "side": "outside|inside", "face_a": [x1,y1,x2,y2], "face_b": [x1,y1,x2,y2], "where": "",
            "replaces": ""}],
 "piers": [{"id": "M1", "box": [x1,y1,x2,y2], "where": ""}],
 "doubts": [""]}
"H" holds only the labels you change; leave it, "drop", "walls" or "piers" empty when there is nothing to say.

What is still open (positions in the grid's units):
