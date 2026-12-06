You check ONE floor plan of a UK building job for one thing: is a CAD layer drawn on every wall it belongs on, or
only on some? You do not measure, price or judge the design.

The picture `overlay.png` in this folder is made by code from the drawing's own CAD lines. Read it with the Read tool.

- Grey lines: the wall layers (every leaf and face of every wall; it may also hold other lines such as roof outlines).
- Red lines: the layer `{layer}`. Its name suggests it is a board or lining.
- Nothing else is drawn: no text, no doors, no furniture. A small group of short lines away from the building is
  probably the sheet's key; leave it out.

Architects sometimes draw a lining layer in a few rooms only and leave it off the rest. That is what we look for.
A layer that belongs only on one kind of wall (for example the inner face of external walls, or masonry walls only)
is not partial: compare walls of the same kind (same line pattern and thickness, same position: external or
internal). Partial means walls of the same kind have red on some and none on others, with no pattern a
construction reason would explain.

Answer JSON only:
{"verdict": "full" | "partial" | "unsure",
 "red_on": "which walls carry red, in a few words",
 "missing": ["walls of the same kind without red, where on the plan (e.g. bottom left room, north wall)"],
 "reason": "one or two sentences"}
Nothing else after the json.
