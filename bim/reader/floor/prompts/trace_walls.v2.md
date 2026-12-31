You trace the walls of a building plan for an estimator. ./pictures1 holds overlapping tiles of one floor plan,
plan_r*_c*.png (r: row, c: column). ./pictures holds the same tiles with the ids only, so you can see the drawing
under the shading. Added by us: a faint blue grid with numbers along the top and left. The numbers are sheet units:
100 units = 10 mm of paper, one grid square. Give every position in these units; you can place a line to about 5 units
by its distance to the grid lines.

A program has already found some strips: H1, H2 ... Each is shaded on ./pictures1, exactly as wide and as long as the
program has it. A strip can be right, can be only a part of a wall, or can be no wall at all.

A wall is often drawn as several layers side by side: an outer leaf, a gap or insulation, an inner leaf, a lining. All
the layers together are ONE wall. Its two faces are the outermost drawn line and the innermost one, on the room's side.

Look at every tile. Do two things.
1. Say what each H strip is: outside wall, inside wall, or not a wall. A single layer of an outside wall is "outside wall".
2. Trace the walls the strips do not give whole:
   - every wall with no strip on it, outside and inside, thick and thin;
   - every wall whose strip is only one of its layers: trace the WHOLE wall, from its outermost line to its innermost;
   - every wall whose strip stops before the wall does: trace the whole wall, from end to end.
   Do not trace a wall whose shading already covers all its layers and its whole length.

How to trace:
- One entry for each straight wall, as its two faces (two drawn lines), each a line [x1,y1,x2,y2]. The two faces run side
  by side and start and stop at about the same place.
- A wall runs straight on through its doors and windows. So a wall whose line goes on past an opening is ONE wall from end
  to end, over the opening too.
- Where a wall steps in or out, changes its thickness or turns, trace each straight length by itself, the short ones too.
  The lengths must meet: no corner is left open.
- Where two walls meet, one runs through; the other stops at the face it meets.
- A door between two short stubs also stands in a wall: trace the wall from the one side wall to the other, as thick as
  the stubs.
- Do not trace: furniture, worktops, stairs, the lines of a window, door leaves, dimension lines, thin framed glass
  screens, dashed lines (something above or below), or an opening with nothing drawn in it.
- "piers": a column, pilaster, chimney breast or boxed-out shape that stands in or against a wall and sticks into a
  space: its outer rectangle, up to the wall's face [x1,y1,x2,y2]. A small one inside a bigger one: the bigger only.

Before you answer, walk round every space in turn, also the stair, lift, cupboards, shafts and corridors, and then once
round the outside of the building. Check that each side is a strip that is the whole wall, a wall you traced, a glass
screen, or truly open.

Answer with ONE JSON object only:
{"H": {"H1": "outside wall|inside wall|not a wall"},
 "walls": [{"id": "T1", "side": "outside|inside", "face_a": [x1,y1,x2,y2], "face_b": [x1,y1,x2,y2], "where": ""}],
 "piers": [{"id": "K1", "box": [x1,y1,x2,y2], "where": ""}],
 "doubts": [""]}
