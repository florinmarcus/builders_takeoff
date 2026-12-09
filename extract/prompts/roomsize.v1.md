You are reading crops of architectural floor plans. Each image in this folder has a blue grid: lines every 1 metre
(real size), labelled 0, 1, 2 ... along the top (x, to the right) and left (y, downward) edges, with ruler ticks every
0.1 m in the margins. A red dot marks one room (it sits on the room's printed name). Printed numbers are hidden on
purpose.

For each image, trace the outline of the room with the red dot: list its corners in order around the room, as [x, y]
grid positions in metres, read to 0.01 m. Follow the INNER face of its walls (the room side of the wall line). One
corner per change of direction. Where the room has no wall on a side (an open edge, a curtain or a drawn boundary
line), follow the drawn edge or the edge of the room's colour fill. Do not include furniture, door swings, text or
dimension lines. A door opening in a wall: the wall line continues across it.
Also give the room's name as printed in it.
If the room is not fully inside the image, give "corners": null.

Use only the Read tool, on the image files listed below. Do not do any arithmetic: only read positions.
Answer with one JSON object and nothing else, keyed by file name without ".png":
{"R01": {"name": "...", "corners": [[1.20, 2.35], [4.80, 2.35], [4.80, 6.10], [1.20, 6.10]]}, "R02": {...}}

Files:
