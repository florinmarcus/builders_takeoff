You are listing the printed sizes of the inside doors of one floor of a building. Look only at the picture files in the current folder. Read EVERY one of them with the Read tool:
%FILES%
plan_*.png: the floor plan (plan_whole.png the whole plan, the others overlapping close-ups, row X from the top, column Y from the left).
tags_*.png (if any): other plans of the same floor, on other sheets, that print the door tags.
sched_*.png: the door schedule or schedules, whole and in overlapping close-ups.
Floor: %STOREY%. Leave out every row and door of any other floor, outside doors, windows and lift doors.

Write only what is printed. No measuring, no scaling, no guesses. Tiles overlap: list each door once.

For each inside door of this floor that has a tag on a plan or a row in the schedule:
- "tag": as printed.
- "widths": every printed WIDTH of this door, each with what the column heading (or the note beside it) says it is: "hole" (structural opening, wall opening), "frame", "clear" (clear opening, clear way through), "leaf", or "not told" when nothing says which. Millimetres, as printed. A number written 555 x 1888 is width x height unless the heading says otherwise.
- "pair": true when the door has two leaves. "leaf_is": for a pair, whether the leaf width printed is "one leaf" or "both leaves", or "not told"; for a pair with two different leaves printed, list both as leaf widths and say "one leaf". For a single door: "single".
- "sliding": true, false or null.
- "rooms": the two spaces the schedule row names, or [].
- "where": the plan_ close-up in which the middle of this door is seen best, and x, y from 0.0 to 1.0 across and down that picture. Find the door on the plan_ pictures: where the tags are on the tags_ pictures, find the same door by its walls and rooms. If you cannot find it: null.
- "from": "schedule", "plan" or "both".

Answer with ONE JSON object and nothing else, no code fence:
{"doors":[{"tag":"","widths":[{"mm":0,"is":"hole|frame|clear|leaf|not told"}],"pair":false,"leaf_is":"single","sliding":false,"rooms":["",""],"where":{"tile":"","x":0.0,"y":0.0},"from":"schedule","note":null}],
"no_size":["tags with no printed width anywhere"],"could_not_read":["short plain notes"]}
Before you answer, go over the schedule once more, row by row, and check that no row of this floor is missing and that each width stands under the heading you gave it.
