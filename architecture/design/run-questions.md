# The questions of the second stop: what is asked of each floor beside its scale and outline

> Where am I: [architecture](../ARCHITECTURE.md) → [the single run](run.md) → **this page**.

What a person is asked about a floor at [gate 2](run.md#what-each-gate-shows-and-takes), in the same question and the same answer file as its scale and outline. Two have a page of their own: [how high the inside doors are](run-door-height.md), and [the type of each inside wall](wall-types.md).

## How high the ceiling is (W1.518)

The areas of the inside walls need a height, and no plan prints one. So the second stop asks, once a floor ([ADR 0247](../../decisions/0247-a-person-gives-the-ceiling-height-once-a-floor.md)):
"How high is the ceiling on this floor, and do the inside walls stop at it? If some rooms are higher or lower, name them. If you do not know, say so."

```mermaid
flowchart TD
    q["the second stop: 'yes',<br/>and the height"] --> h{"a height?"}
    h -- "none given, or<br/>not known" --> n["no area: 'Not measured'<br/>says what is missing"]
    h -- "one no room can have" --> r["refused in a plain<br/>sentence"]
    h -- "2.4, and rooms<br/>that differ" --> m["by_eye.Height, 'said by the<br/>estimator': into the BIM model"]
    m --> w{"do the inside walls<br/>stop at it?"}
    w -- yes --> y["their areas,<br/>'By your answer'"]
    m --> f["the rooms' walls to finish,<br/>'In doubt': windows<br/>are not taken off"]
    w -- "not known" --> d["their areas,<br/>'In doubt'"]
    w -- no --> no["no area for them,<br/>and the reason"]
```

- **The answer file** (`how_high.HOW`): `"height": {"ceiling_m": 2.4, "walls_stop": "yes", "rooms": {"Landing": 3.0, "Store": "unknown"}}`. The question's `height` lists the rooms by name; two of one name, or with none, have their place beside it. A room named with "unknown" gets no
  height, and no other one stands in for it.
- **The limits** are the BIM model's own for a room, 1.8 to 6.0 m. "2400" is refused with the words "in metres".
- **The word on the walls** goes to the list as the answer to its question (`wall_head`): so it is none of the ten, and stands on "Your answers".
- Walls under a sloping ceiling get no area, whatever is given for its floor, as their height is not known. Beside one, and beside a door taller than the ceiling, the list asks [as before](quantities.md#wall-areas).
- **The walls of the rooms, to finish** (`li.ROOM_WALLS`), follow from the same height: round each room, less its doors, section 28 or 29, a line a room and a total a floor. They do not hang on the word on the inside walls.
  Nobody looks for windows in this run, so each room with an outside wall says "windows are not taken off, so it is too large", stands "In doubt", and its totals with it (`listing._windows_left_in`). No part is taken off as a guess.
- **Nobody is asked twice**: the question on a storey's heights leaves the sheet "Questions" for each floor whose height was given. It stays for a room that was named with none.
- **No area that still holds a door stands without a word.** A door whose height is not known, by a sheet or [by a person](run-door-height.md), stays in: its line and its total are called "less 1 of its 2 doors", or "with its 2 doors still in it", say "the height of 1 door is not known, so it is still in it: too large", and stand "In doubt" by a
  doubt of their own, whatever else is known of that door (`listing._doors_left_in`). "Less its doors" stands only where all are off. The area with the openings left in is right as it is, and gets none.
- **A house total that lacks a whole floor names it** (W1.537, `listing._without`): "total of the whole house, without First floor", with the reason: "the First floor is not in it: no ceiling height". So for any total of the house: of a floor that was not measured, and of one with no line of that kind in it.
- **The first sheet** says by floor what was typed ("You typed its ceiling height: 2.4 m; Garage 3 m. The inside walls stop there."), and among what most hangs on always the doors of no known size and the windows that nobody looked for, which are still in the walls.
- It is not asked where neither the inside walls nor the wall finishes are the person's work. It reads no floor again, and goes with the answer it stands in.

## A wall shared with a neighbour (W1.531)

In a semi or a terrace the wall to the neighbour is held as outside wall, and no drawing we read says whose it is. So the second stop asks, on each floor by itself ([ADR 0256](../../decisions/0256-a-person-says-which-sides-join-a-neighbour.md)):
"Does a side of this house join a neighbour's? Give the numbers on the picture, or say none. If only a part of a side joins, say how many metres of it."

```mermaid
flowchart TD
    p["the picture: each straight run<br/>of outside wall has a number"] --> q{"which join<br/>a neighbour's?"}
    q -- "no answer" --> n["both lengths as before:<br/>'a wall shared with a neighbour<br/>is counted in, if this floor has one'"]
    q -- "none" --> z["the same lengths,<br/>without that warning"]
    q -- "side 2, or<br/>3.5 m of side 2" --> s["two lines for each length:<br/>outside walls, and<br/>wall shared with a neighbour"]
    s --> e["together the length<br/>as it was"]
```

- **The outline does not change**, and no question does: only a length is told in two parts, last of all (`listing._shared`, `sides.parted`). So both parts take every doubt and word of the whole. An open floor has one length, and that one is parted; the shared part may be too short there too.
- **A side** (`sides.sides_of`) is a straight run of outside walls that go on from one another. It is cut where it turns or where its thickness changes, never at an inside wall: that would give a number for each room. Its part of each length is the BIM model's (`quantities.ring_parts`). Where walls only touch, the ends that show belong to the side they stand on.
- **The answer file** (`shared.HOW`): `"shared": "none"`, or `"shared": {"6.30 m at 8.15;3.00": "all"}`, or a number of metres of it. A side goes by its place, never by its number, so an answer never moves to another side. The metres of a part are the person's own, and the line says so. They are fewer than the side has in either length: a wall that goes on in its line and is no part of the way round, as of a porch, is not counted (`Side.long`). Where later less of the side is left, the line says what was given and what was used.
- **On each floor by itself**: nothing is carried to another floor, as an extension may join on the ground floor only.
- **A side that is not held any more**, as after an answer that a wall is none, moves nothing, and the line says that the answer is not used.
- It is not asked where the outside walls are not the person's work, and then the picture has no such numbers.
- **Not built**: the wall between two houses of one job, which still stands among the inside walls; a wall that is none of the house (both #515); the words of the papers beside the question (P1451).
