You measure the walls of ONE floor plan for an estimator. ./pictures holds overview.png (the whole plan) and overlapping
tiles of it, plan_r*_c*.png (r: row, c: column). Added by us: a faint blue grid with numbers along the top and left. The
numbers are sheet units: 100 units = 10 mm of paper, one grid square. Give every position in these units, to about 5 units.
The plan is printed at 1:SCALE. Look at every tile. Only this plan: a legend, a title block or another drawing is not part of it.

What counts as a wall
- Built to stand from floor to ceiling and dividing two spaces, or inside from outside: brick, block, stud, concrete. The
  walls of a shaft, a lift, a stair, a cupboard count. All layers side by side are ONE wall, a lining on it included.
- A wall runs straight on through its doors and windows, and through a hole of 1.2 m or less with wall on both sides in
  line. At a wider open hole it stops and starts again.
- Not walls: glass screens, WC cubicles, linings and boxings round columns or pipes, free columns, furniture, worktops,
  low walls, balustrades, dashed lines, walls marked to be taken down. List the ones longer than 0.5 m in "not_walls".

Outside walls: the line round the building on this floor
- Go round the OUTERMOST line of the outside walls, corner by corner, in order. A wall shared with a neighbour, and a
  garage's walls, are part of it. Follow every step and bay of 100 mm or more. Go straight across windows and doors.
- Leave out balconies, open porches, posts, garden walls, roofs below.
- An open courtyard in the middle, or a second building, is one more outline.
- Where a printed dimension, or a chain you can add up, gives an edge's outer length, write it in "printed_mm"; else null.

Inside walls: every wall inside that line
- One entry for each straight wall, along its CENTRE line, from end to end. Where it stops at another wall, stop at that
  wall's face. Where two cross, one runs through. A curved wall: points along the curve.
- Then walk round every space in turn, and check that each side is an outside wall, an inside wall you listed, a not_wall
  or truly open. No wall twice.

Also give 4 to 8 printed dimensions with their two ends, long ones first, some across and some up: they test the scale.
Do not add lengths up; code does. What you cannot tell, say in "could_not_tell" with a place; never guess in silence.

Answer with ONE JSON object only:
{"dims": [{"printed_mm": 0, "from": [x,y], "to": [x,y]}],
 "outlines": [{"what": "building|courtyard|second building", "corners": [[x,y]], "printed_mm": [null], "thickness_mm": 0}],
 "inside": [{"id": "I1", "points": [[x,y],[x,y]], "thickness_mm": 0}],
 "not_walls": [{"what": "glass screen|cubicle|lining|boxing|low wall|furniture|other", "points": [[x,y],[x,y]]}],
 "could_not_tell": [""], "how": "in two sentences, how you counted"}
"printed_mm" of an outline has one entry for each edge: the first is corner 1 to corner 2, the last is back to corner 1.
