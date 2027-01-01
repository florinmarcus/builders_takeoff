# How high the inside doors are: a person gives it once (W1.534)

> Where am I: [architecture](../ARCHITECTURE.md) → [the single run](run.md) → **this page**.

A part of [the questions of the second stop](run-questions.md#how-high-the-ceiling-is-w1518), gate 2, beside the height of the ceiling.
Code: `bim/run/how_high.py` (asked and taken), `bim/joblist/height_said.py` (which door takes it), `bim/joblist/held/doors.py` (into the BIM model), `bim/joblist/lines.py` (what the line says). Tests: `tests/test_run_door_height.py`.

On most drawings no height of an inside door is read: 0 of 255 on 20 known houses. So the same question takes one line more, once for the house ([ADR 0255](../../decisions/0255-a-person-gives-one-door-height-for-the-house.md)):
"How high are the inside doors, in metres: the door itself, or the hole in the wall? If you do not know, say so."

```mermaid
flowchart TD
    q["asked on the first floor<br/>that asks a ceiling height"] -- "the door itself" --> l["+ 50 mm for its frame<br/>(bim/bimmodel/leaf.py)"]
    q -- "the hole in the wall" --> h["as given"]
    q -- "not known" --> n["no such door comes off:<br/>'still in it: too large'"]
    l --> t["the next floors show it and<br/>take it; a number changed<br/>there is that floor's alone"]
    h --> t
    t --> d{"an inside door:<br/>does a sheet print<br/>its height?"}
    d -- "yes" --> r["its own, as before"]
    d -- "no" --> g["the given one, into the BIM<br/>model, 'said by the estimator';<br/>never above its wall"]
    g --> a["it comes off the walls,<br/>and the line says how many,<br/>and at what height"]
```

- **The answer file**: in `height`, `"doors": {"m": 2.0, "of": "door"}` or `"of": "hole"`, or `"unknown"`. 1.8 to 3.0 m ([a guess](rules-register.md#the-single-run)); anything else is refused in a plain sentence.
- **The words**: "5 at 2.050 m, as you gave it; 2 at the height read", and of a door itself "at 2.030 m, the door of 1.980 m you gave and 50 mm for its frame". Two known houses print both the door and its hole: the hole is 49, 50 and once 70 mm higher. The area is "By your answer" where nothing else is in doubt. Where the ceiling height was read off a sheet it stays "Read by eye": of two sources the weaker one names the state, and the words name both.
- In a room whose ceiling is lower than the door it comes off up to that ceiling, and the line says "up to this ceiling".
- **The door's own line stays as it is**: a given height is no reading of that door.
- **A printed height that cannot be** is a question about that door: the given one does not hide it, and the door stays in.
- **The first sheet** says it by floor, also where it was given for another: "Its inside doors with no height read are taken as 2.050 m, as you gave it for the Ground floor." It speaks of a ceiling only where one was typed.
- Outside doors, open ways and windows do not take it.
- On a later floor it keeps the date and time it was given at (`DoorSaid.when`), so a floor whose answer is only "yes" needs no time of its own.
- A floor that was answered before the height was given takes it at the next start, and is not asked again.
