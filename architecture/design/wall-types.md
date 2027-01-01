# The type of an inside wall, by a person (W1.546)

**Purpose:** how a person gives the type of each inside wall at the stops of the run, and how the draft lists the walls by it.

> Where am I: [architecture](../ARCHITECTURE.md) → [the run](run.md) → **this page**. Code: `bim/run/by_type.py` (asked and taken), `bim/joblist/wall_types.py` (into the BIM model, and the lines' groups), `bim/joblist/runs.py`; the record: [the type a person gave](bim-model-inside.md#the-type-a-person-gave). Tests: `tests/test_by_type.py`, `tests/test_lines_by_type.py`.

A dry lining firm prices each kind of partition by itself, and most plans do not show which wall is which. So a person says it ([ADR 0261](../../decisions/0261-a-person-gives-the-type-of-an-inside-wall.md)). Only some firms need it: the first stop asks once, and without a yes nothing more is asked or shown.

```mermaid
flowchart LR
    f{"first stop: do you price<br/>inside walls by type?"} -- "no, or<br/>no answer" --> t["all as before"]
    f -- yes --> p["second stop, a second picture:<br/>each straight run of inside<br/>wall has a number"]
    p --> a{"a person"}
    a -- "S1, framed: 7, 8<br/>S2: 9" --> m["say_type: a record<br/>beside each wall"]
    a -- "no type" --> t
    m --> l["the list, for each floor: a line for each<br/>type and thickness, and 'type not given';<br/>the draft: section 20, 14 or not settled"]
```

- **The numbers** go on from those of the outside sides, so a wall has one number on both pictures (`walls.png` is the second). A run is the one of [the shared sides](run-questions.md#a-wall-shared-with-a-neighbour-w1531) (`runs.straight`). Of 58 known floors two have more than 40 runs: there the picture is drawn twice as large, and the stop says so (`by_type.MANY`).
- **The answer files**: at the first stop `"by_type": true`; at the second `"types": {"S1": {"walls": ["6.00 m at 5.05;3.00"], "made": "framed"}}`. A wall goes by its place, never by its number. `made` is "framed" or "brick or block", or left out.
- **Refused in a plain sentence**: a wall under two types; a place that is none of the floor; two names that differ in capitals or spaces alone; a name that reads "not given"; types on a floor where none was asked for; one name written twice (`gates.answered`, for every answer: JSON would lose the first without a word). A refusal goes into the status file, so it says "type 2", never the name, which is the person's own.
- **The lines** (`wall_types.by_type`) are by floor, type and thickness, for the length and both areas, and add up to those of before. A floor where nobody gave a type keeps its lines to the letter. No type is added up over the house: one name may mean two walls on two floors, and the first sheet says so once.
- **A height given for the doors** ([one for the house](run-door-height.md)) comes off the net area of the type whose walls hold them, on each floor.
- **The question which type each wall is** (`type`) stays for the walls that have none.
- We say that we do not read types and that the plan may not show them. It is not asked where inside walls are not the person's work. A floor that is read anew has a question of its own, and no type given before is used for it.
- **Not built**: two types in one straight run (P1458).
