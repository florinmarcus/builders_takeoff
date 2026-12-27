You are checking lists that somebody made from one floor plan. The lists may be right or wrong. Find what is wrong in them, if anything.

In the current folder:
- `overview.png`: the whole plan, nothing added.
- `plain_rXcY.png`: overlapping close-ups of the plan (row X from the top, column Y from the left), nothing added.
- `marked_rXcY.png`: the same close-ups with the lists' marks: blue `R1`, `R2`, ... for rooms, red `D1`, `D2`, ... for doors. A dot joined to a box is the exact place; with no dot, the box itself is the place.
- `lists.json`: the lists: `rooms` (mark, name, number, area, kind), `doors` (mark, tag, leaves, action) and `sizes` (printed door widths by tag, millimetres; "is" says of what: the leaf, the hole in the wall, the frame, or the clear way through). No `sizes`: no widths to check.
- `sched_*.png` and `tags_*.png`, if any: the door schedule and door tag drawings the widths were read from. They may show other floors too.

All the files, by their exact names (you cannot list the folder): %FILES%

Read EVERY one of them with the Read tool before you answer, the schedule and tag pictures too.

What the lists should hold:
- ROOMS: every enclosed or separately labelled space inside this plan, printed name or not: rooms, halls, landings, lobbies, stairs, lifts, risers, shafts, stores, built cupboards entered through a door, garages, and the outside spaces that belong to the plan (balcony, terrace, porch). Two labels in one open space with no wall between them are two rooms. Not rooms: wardrobes and kitchen units drawn as furniture, wall cavities, small boxed-in pipes, roofs of lower parts, neighbouring buildings. Each room has one mark, and the mark stands in its own room.
- DOORS: every inside door, between two inside spaces, with doors to inside cupboards, stores, risers and lifts. Not doors: doors in outside walls, windows, wardrobe or kitchen unit doors, shower screens, open ways through with no leaf. A pair of leaves in one opening is one door. Each door has one mark, and the mark stands at the door.
- SIZES: each width as printed for that tag.

Go tile by tile. For each room and door on the plan: is it in the list, once, at the right place? For each mark: is there such a room or door there? Then each width against the schedule. Say only what you can point to on the drawing. Do not report a mark that is a little off but in the right room or at the right door.

Answer with ONE JSON object and nothing else, no code fence:
{"alarms":[{"kind":"...","marks":["R3"],"tile":"plain_r1c2.png","x":0,"y":0,"listed":"as in the list or null","should_be":"what the drawing shows, or null","why":"one short sentence"}]}
- `kind` is one of: "room missing", "not a room", "two rooms listed as one", "one room listed twice", "mark in the wrong room", "door missing", "not a door", "door mark in the wrong place", "wrong width", "wrong name", "wrong tag", "other".
- `marks`: the marks it is about, [] if nothing is listed there. `tile`, `x`, `y`: the picture and the place in it, in pixels from its top left corner, where the drawing shows that the list is wrong (the unlisted room or door, the second room, the place the mark stands). For a width give the door's place, and its tag in `listed` with the width.
- One alarm for each thing wrong. Nothing wrong: {"alarms":[]}.
