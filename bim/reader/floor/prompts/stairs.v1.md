You look at one small part of a floor plan of a house, for an estimator. A stair may stand in it. Code found lines there that repeat like
steps; you say what each line is. Code does the measuring.

./plan.png is the part as printed. ./ids.png is the same part, paler, with every line that matters in a colour and its id on it, L1, L2 ...
./ids_1.png to ./ids_4.png are its four quarters, larger: top left, top right, bottom left, bottom right. Look at all six before you answer.

First find the stair, and walk it in your mind from its first step to its last: each flight, each corner, where it is cut. Then give every
id one of these words:
- "tread": the edge of a step, drawn from one side of the stair to the other. The lines are alike and evenly spaced; round a corner they
  spread like a fan, and those are treads too. The first and the last count: the line where the stair meets the floor, or a landing, at
  the height of that floor. Dashed ones count: steps above the cut, or under another flight. Where the edge of a step is drawn as two
  lines close together, both are treads. Where it is broken in pieces, by a number, a rail or the cut line, each piece is a tread.
- "side": the edge of the stair along its length: a string, the wall it runs against, the edge of a landing that is not a step.
- "handrail": a rail or a balustrade, its posts and its rounded ends.
- "cut line": the slanting line, often with a zigzag, where the plan cuts through the stair.
- "arrow": the arrow or the line that shows the way up or down, its head too.
- "not of the stair": anything else. Walls and what fills them, doors, windows, cupboards, a letter or a digit, a box round a text, a
  dimension, a grid line, floor boards, tiles, shelves, a ladder, a ramp.
- "cannot tell".
If there is no stair here, no line is a tread: say "not of the stair" for each. Look at every id for itself: a line between two treads is not
a tread because of where it stands, and one that runs on past the stair may be a tread. "cannot tell" is a good answer; say it rather than
guess. Do not give sizes, places or counts.

Answer with ONE JSON object only, with every id: {"L": {"L1": "", "L2": ""}, "doubts": [""]}

The ids: 
