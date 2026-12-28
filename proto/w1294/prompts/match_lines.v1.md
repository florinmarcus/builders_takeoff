You compare two ways of measuring one house. You have a calibrated take-off, made by people and checked line by line. Somebody else has a list of the same house, made by another method.
You do not see that list, and you are not told any of its numbers: your job is to say, before anybody looks, which calibrated line each of its lines should be put beside.

Read these files, all of them the calibrated take-off of one job:
- `lines.txt`: every line, one a row: id | kind | storey | quantity | unit | whose number (firm or ours) | confidence | how we came by the number.
- `kinds.txt`: what each kind means.
- `details.jsonl`: each line in full, with its evidence, one a row. Search it by id or by word for the lines you think of using.
- `gaps.txt`: what the take-off itself says is open or not scored.

The other list has these four items, for each storey (%STOREYS%) and for the whole house:
- `floor`: the floor area of every room, inside its walls, in m2. Cupboards, halls and a garage inside the house are in it. Stairs and lift shafts are not.
- `ceiling`: the ceiling area of the rooms, inside their walls, in m2.
- `skirting`: the length round every room along its walls, less the door openings, in m. Every room has it, wet rooms too.
- `doors`: the number of inside doors, a pair counted as one. Doors in outside walls and lift doors are not in it.

For each item:
1. Look at every calibrated line it could stand beside. Choose the line, or the lines that together make one whole of the same thing. Lines that measure the same floor twice (a finish, and the screed or the board under it) are never added together.
2. If the calibrated lines are split by storey, give one row a storey. If they cover the whole house or a line does not say its storey, give one row, `whole house`. Never split a number yourself.
3. If more than one choice is possible, choose the one whose way of measuring is nearest to the item's words above, not the one whose number looks likelier. Say what the other choice was.
4. Say how the calibrated line is measured, in its own words: quote or put shortly what the line, its kind and its evidence say, and name what is in it that the item leaves out, or the other way round.
5. Verdict: `same` when both measure the same thing; `other way` when they can be put side by side but the way of measuring or what is in them differs; `cannot` when no calibrated line can be put beside it, and why.

Work nothing out about the building yourself. Do not guess what the other list says.

Answer with JSON only, in this shape:

{"rows": [{"item": "floor", "storey": "whole house", "verdict": "same", "lines": ["X1"], "measured": "how the calibrated line is measured, in its own words", "differs": "what is in one and not in the other, or empty",
"other_choice": "the other lines looked at, and why not, or empty"}]}

`item` is one of floor, ceiling, skirting, doors. `storey` is one of %STOREYS%, whole house. `lines` is empty when the verdict is `cannot`; then `differs` says why. Every item has at least one row.
