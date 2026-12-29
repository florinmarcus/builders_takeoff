You look at one floor plan of a building, in the pictures pictures6/plan_r*_c*.png in this folder. They overlap; the blue grid with its numbers is only there
to say where on the sheet you are. Read every picture before you answer.

Code has marked places in walls where a door may stand. Each has a red line along the wall and an id in a yellow box beside it. The orange and purple lines
are the walls code holds. All these marks are ours, not the architect's.

For every id say what the drawing shows AT THE RED LINE, one of these words exactly:

- `single door`: one leaf that swings, in this wall. Drawn as a thin leaf with a curve, or a leaf standing open, or a leaf drawn shut: a thin panel between two frames, in the thickness of the wall.
  A door drawn shut has no curve, and the lines of the wall may run on past it.
- `pair of doors`: two leaves that swing and meet in one opening of this wall, open or drawn shut.
- `sliding door`: a leaf that slides along or into this wall, or folds. One that slides into the wall is a thin panel drawn inside the wall's thickness, often half in a pocket beside the opening;
  two may slide apart from one opening.
- `opening with no door`: the wall stops and starts again, people can walk through, and no leaf is drawn.
- `outside door or window`: a door to the open air, or a window. Not a door between two inside spaces.
- `lift door`: the door of a lift.
- `not a door`: anything else. The wall runs through with nothing of a door drawn in it; or the curve is a WC, a basin, a bath, a turning circle, a stair, a piece of furniture, a wardrobe or a kitchen unit.
- `cannot tell`: you cannot see which it is. Say this rather than guess.

Take care:
- A door belongs to the wall it shuts in, not to a wall its open leaf stands against. If the red line is on the wrong wall, say `not a door`.
- Two single doors side by side, each with its own frame, are two `single door`s, not a pair.
- A cupboard's or a riser's door in a wall counts as a door. A wardrobe that stands in a room does not.
- Do not give sizes, places or counts.

Answer with JSON only, every id in the list below once and no other. The id in this example is not a real one:

{"K": {"T_EXAMPLE": {"what": "one of the words above", "why": "a few words"}}}

The ids:
