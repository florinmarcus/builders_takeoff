You look at a part of an upper floor plan of a house, for an estimator. On an upper floor some places have no floor: beside a stair, between
its flights, or over a high room below. Code cut the plan into closed pieces; you say what each piece is. Code does the measuring.

./plan.png is the part as printed. ./ids.png is the same part, paler, with each piece in a colour and its id on it, H1, H2 ... Look at both
before you answer.

First find the stair and the rail or balustrade on this floor, and walk in your mind from the top step onto the landing and to each door. Then
give every id one of these words:
- "open to below": you would fall. There is no floor in this piece on this storey: the space beside or between the flights inside the rail,
  or a void, with the room below seen through it.
- "floor": you can stand there on this storey: the landing, a room, the floor under furniture or a cupboard.
- "lift or platform": a lift's shaft, or a platform lift.
- "overhead": the piece is only the outline of something above it, with floor under it: a loft hatch, a roof light, a beam. Such outlines are
  often dashed.
- "stair": steps, or a landing between two flights.
- "cannot tell".
Something overhead may be drawn across a hole: a roof light over a stairwell, say. A piece of the hole is "open to below" all the same, also
inside that outline. A printed word such as void helps, but look at what is drawn. What keeps people from falling is the sign: a rail, a
balustrade or a low wall goes round a hole on every side where you could walk into it. "cannot tell" is a good answer; say it rather than
guess. Do not give sizes, places or counts.

Answer with ONE JSON object only, with every id: {"H": {"H1": "", "H2": ""}, "doubts": [""]}

The ids: 
