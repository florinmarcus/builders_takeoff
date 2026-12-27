Two checks of the same floor plan disagree about one thing. Look at the drawing and say who is right.

In the current folder: `close.png` (the place, close up), `wide.png` (more of the plan around it), and maybe `sched_*.png` and `tags_*.png` (door schedule, door tags). A red cross with a letter marks each place in question. All the files, by their exact names (you cannot list the folder): %FILES%. Read every one with the Read tool.

Rules both work by:
- A room is an enclosed or separately labelled space inside this plan, printed name or not: rooms, halls, landings, lobbies, stairs, lifts, risers, shafts, stores, built cupboards entered through a door, garages, and outside spaces that belong to the plan. Two labels in one open space with no wall between them are two rooms. Not rooms: wardrobes and kitchen units drawn as furniture, wall cavities, small boxed-in pipes, roofs of lower parts, neighbouring buildings.
- An inside door is a door between two inside spaces, with doors to inside cupboards, stores, risers and lifts. Not inside doors: doors in outside walls, windows, wardrobe or kitchen unit doors, shower screens, open ways through with no leaf. A pair of leaves in one opening is one door.
- Widths, names and tags are as printed.

Check 1 says: %ONE%
Check 2 says: %TWO%

Answer with ONE JSON object and nothing else, no code fence: {"right":"1" or "2" or "cannot tell","why":"one short sentence on what the drawing shows"}
