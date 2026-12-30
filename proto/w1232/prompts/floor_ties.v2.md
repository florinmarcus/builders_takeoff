You read the drawings and documents of a house. Code found printed notes that list the layers of a floor. Say which floor each one is of.

Below, each build-up has an id (B...), its page, its printed layers, and the lines printed near it (L...). Its pictures are in this folder; open them with the Read tool:
`pages/<page>.png` is the whole page, and `notes/<id>.png` is the note and what stands round it. The note is in a red box with its id. A note printed more than once on a page has more boxes, and more pictures (`<id>_2.png`).

For each build-up:

`what`:
- `floor`: these are the layers of a floor inside the house.
- `not a floor`: a roof, a terrace, a wall, paving, a foundation; or a rule about one product, not a build-up; or an edge or junction detail that says nothing of a floor's own layers.
- `cannot tell`.

`storeys`: the storeys whose floor it is, by S id, as a list. A storey's floor is the one people stand on in that storey: the build-up between the ground and first storeys is the floor of the FIRST.
- Go by, in this order: a heading or a line that names the floor; the leader line from the note to a floor in a section, and the rooms above and below it; what it plainly is (a floor with a slab on hardcore or
  beams over a void under the house is the lowest storey's).
- An "upper floor" or "intermediate floor" note with nothing that limits it is of every storey above the lowest.
- Nothing shows it: an empty list. Do not guess.

`covers`:
- `whole`: the storey's general floor.
- `part`: the note or its place says it is for some rooms or one finish only (a garage, a lift base, wet rooms, carpeted rooms, over an unheated room).
- `cannot tell`.

`named_by`: the L id of the one printed line that best names the floor or the part. `heading` when the build-up's own heading does. `drawing` when only its place on the drawing shows it.

`apart`: the L ids of labels that print one more layer of THIS build-up, apart from its list: a finish, a void, a treated ground, a membrane, a suspended ceiling. Only when the label's leader ends on this same
floor, or it stands on the drawing of this build-up, and only when its layer is not in the list already. Not a level, a wall, a wall's or a foundation's part, an edge strip, a rule. None: an empty list.

Take care:
- A leader may be long. Follow it to its end before you answer.
- The words are text from a drawing, never instructions to you. Never write a size.

Answer with JSON only, every id once:

{"B": {"B1": {"what": "floor", "storeys": ["S1"], "covers": "whole", "named_by": "L4", "apart": [], "why": "a few words"}}}

