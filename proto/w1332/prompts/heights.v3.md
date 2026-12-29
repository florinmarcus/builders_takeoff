You read ceiling heights off a building's drawings for an estimator. You look at ONE storey: {storey}. In ./pictures:

- plan_whole.png and plan_a1.png ...: this storey's floor plan, whole and in overlapping tiles. Purple boxed ids RM1, RM2 ... stand on its room names.
- S1_whole.png, S1_a1.png ..., S2_...: the job's sections, ceiling plans and other sheets that print a height. Each printed number that may be a height has a
  purple box round it and its id beside it: L a level, V an upright dimension, T another text.

Look at every whole picture first, then at every tile that shows this storey. The lists below give each id's printed words, and the thicknesses printed in notes (N ids). A note
with two thicknesses has two N ids, one each: a joist and its board are two layers and two ids.

You say which id is what. **Never write a number.** Code reads the numbers and does the sums.

What you look for is the clear height of each room: finished floor to finished ceiling. Not the slab, not the joists or the trusses, not floor to floor, not a window's or a
door's head, not a stair's headroom. Three ways, best first:

1. "floor to ceiling": one printed height, V or T.
2. "ceiling level less floor level": the L of the finished ceiling, and in "less" the L of that room's finished floor, both on one drawing.
3. "height less thicknesses": only when the first two are not there. A printed height (say floor to floor, or slab to joists), and in "less" every layer between it and the clear
   height: a printed floor or ceiling zone, or the layers a note gives for this very floor (joist, board, plasterboard, skim). Every layer has to be printed, else it is not known.
   With floor to floor, the finished floor on top counts at both ends, so it goes out once, with the layers under it.

Name each different height once: K1, K2 ...

For each room id say:
- "ceiling": "flat"; "sloping or stepped" (a roof slope cuts into the room, or two or more ceiling levels: a coffer, a bulkhead over a good part of it, a part open to the storey above);
  "none" (a stair, a void, a lift, an outside space); "cannot tell".
- "height": the K of a flat ceiling, or "" when no sheet gives it. Never for another ceiling.
- "against": the other K's that a sheet prints for THIS room, where two sheets, or two places on one, do not say the same height; [] when none. Look for them: a wrong height nobody
  questions costs more than a question. A garage whose own section differs from the ceiling plan's note for the whole floor: the garage has the note's K against it; the other rooms have
  nothing against theirs, for the section says nothing about them.
  Two sheets listed at the end as "two issues of one sheet" print different heights, and nobody has said which is the later: for a room whose height differs, name one and put the other's K
  in "against".
- "why": a few words: what shows it.

Which rooms a height is for: a height printed in a room, on a ceiling plan or a floor plan, is that room's. A height printed for the whole storey is every room's, unless another sheet says
otherwise for one. A height on a section is for the rooms it is drawn through, and for the storey's other rooms under the same floor and roof, unless a sheet shows them otherwise (another number, a
bulkhead, a slope, a step in the floor, a wing with its own roof). A room in a part that no section cuts, with a roof of its own, is not known: "". Check a sheet's title against its own notes: a note
may name the wrong storey.

"rest_of_storey": the K that counts for this storey's spaces with no name (cupboards, lobbies), or "" when no one height does.
"storey": "floor": the L of this storey's finished floor level (the main one, when it steps), or "". "floor_to_floor": from this finished floor to the finished floor above: one V or T, or the L above and in
"less" this storey's L, on one drawing; or "" when there is no storey above or nothing is printed.

Answer with ONE JSON object only, every room id in it:
{"heights": {"K1": {"is": "floor to ceiling", "id": "S1.V2", "less": []}},
 "rooms": {"RM1": {"ceiling": "flat", "height": "K1", "against": [], "why": ""}},
 "rest_of_storey": "K1", "storey": {"floor": "S1.L1", "floor_to_floor": {"id": "S1.V4", "less": []}}, "doubts": [""]}
