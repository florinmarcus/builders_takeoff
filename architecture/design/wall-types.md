# The type of an inside wall, by a person (W1.546)

**Purpose:** how a person gives the type of each inside wall at the stops of the run, and how the draft lists the walls by it.

> Where am I: [architecture](../ARCHITECTURE.md) → [the run](run.md) → **this page**. Code: `bim/run/by_type.py` (asked and taken), `bim/joblist/wall_types.py` (into the BIM model, and the lines' groups), `bim/joblist/runs.py`, `bim/joblist/new_walls.py` ([their total](#the-new-walls-together)); the record: [the type a person gave](bim-model-inside.md#the-type-a-person-gave). Tests: `tests/test_by_type.py`, `tests/test_lines_by_type.py`, `tests/test_parted_walls.py`, `tests/test_new_walls.py`.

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
- **Refused in a plain sentence**: a wall under two types; a place that is none of the floor; two names that differ in capitals or spaces alone; a name that reads "not given"; types on a floor where none was asked for; one name written twice (`gates.answered`, for every answer: JSON would lose the first without a word). A refusal goes into the status file, so it says "type 2", never the name, which is the person's own. One that only the BIM model refuses stops the run the same way, and never costs the floor ([`BadAnswer`](faults.md#the-kinds)): the person can mend it.
- **The lines** (`wall_types.by_type`) are by floor, type and thickness, for the length and both areas, and add up to those of before. A floor where nobody gave a type keeps its lines to the letter. No type is added up over the house: one name may mean two walls on two floors, and the first sheet says so once.
- **A height given for the doors** ([one for the house](run-door-height.md)) comes off the net area of the type whose walls hold them, on each floor.
- **The question which type each wall is** (`type`) stays for the walls that have none. So does the first sheet's "To confirm": it names the floors that still have such walls, and goes where there is none (W1.592).
- We say that we do not read types and that the plan may not show them. It is not asked where inside walls are not the person's work. A floor that is read anew has a question of its own, and no type given before is used for it.

## A wall that changes kind on its way

One number may cover a partition, a glazed screen and partition again, or new wall that goes on from old (W1.572). On 25 jobs the scorer found 24 such runs, 3.4% of the metres, up to 19% on one job, all on altered buildings and fit-outs.

```mermaid
flowchart LR
    a["wall 3, from the end<br/>with the dot: 0 to 4.2 m S1,<br/>4.2 to 6.3 m glazed screen"] --> c{"do they<br/>fit?"}
    c -- "past its end, or<br/>over each other" --> r["refused in a<br/>plain sentence"]
    c -- yes --> s["of each wall: from where<br/>to where, which type"]
    s --> l["lines by type: metres,<br/>both areas; a door comes off<br/>where it stands"]
    s --> w["glazed screen, stands<br/>already: metres alone,<br/>in no area"]
    s -- "nobody gave it" --> n["'type not given'"]
```

- **The answer**: beside `walls` a type may have `"parts": {"<place>": [[0, 4.2], [6.3, "end"]]}`, metres from the end with the dot on the picture: the left one, or the upper one of a run that stands more than it lies (`runs.from_end`; the question's `from`). "From where to where" and not only how many metres, as a door comes off where it stands. Of one that stands across the end of a part each part loses its own piece, names it and has its doubts, and the line says so (W1.580). One whose size is not known is still in the part that its middle stands in.
- **"Glazed screen" and "stands already"** are given as a type is, with `walls` or `parts`, and are none. Each has a line for its metres and no area, as nobody gave a screen's height, and what stands is no work; the area lines say how many metres are not in them. The walls of the rooms beside a screen stay as they are, and its line says so.
- **All others stand**, as one answer (W1.589): `"stands already": {"walls": "all others"}`, each wall that no type, screen or part names. It is written out at once into those walls, so all that follows is as if each had been named. On one job that was 128 walls by hand. Nothing else can be "all others", and what is left of a wall in parts is not among them: silence on a part does not say that it stands.
- **"New", for a wall whose type is not known** (W1.589): beside "all others" a wall left out stands, so a new one that the person cannot name by type would be gone with no word: on one floor played that was 4.13 m. `"new": {"walls": [...]}`, or `parts`, keeps it: it is listed as one that is left out is without "all others", new and its type not given. The question says so, and the session says back both sides, what stands and what is new, before it writes the answer. In a job that is not all new such a wall keeps "some of this may be there already", though the person said new (P1479).
- **The first sheet says it once, with a number**: "Stands already, as you said: 128 of its 131 inside walls, 330.04 m.", and so for screens; with parts of walls in the same figure: "67 of its 77 inside walls and parts of 2 more, 129.94 m." (W1.592). Right after it stands what is new by that: "New by that: 31.08 m, on 3 of its 131 inside walls, 4.13 m of it with no type given." A wall that is truly in parts is told by itself too.
- **Glass that nobody spoke of** (W1.589): the stop asks which walls are glazed screens, or if there is none (`"glazed screen": "none"`). Where types were given and no word on glass, each line of walls that may be new says "glass may be in it". On one job it was 18% of the new m2.
- **"Stands already" is the person's word**: where the old plan says that it is new the word holds, and the line says both. It is not asked any more whether that line may be there already.
- **No area is below zero, and the parts make the wall**, gross and net (`lines.parts_of_walls`, W1.580). A part has as much of the wall's gross as of its length, and as much of its net as of its solid wall: what the openings leave where they stand. Where the faces are shorter than the middle line a door may leave less than none there. Then the rest of the wall gives that hair, and a part with no door in it says "for its share of the openings in this wall". A wall that is all openings is shared by length. A whole wall goes as ever.
- **Refused**: a part past the end of the wall, two that lie over each other, a wall under `walls` and under `parts`. A centimetre past the end is the end, as lengths are told so.
- **A line that rests on such metres** is "By your answer" at best. The parts and what is left make up the run to the millimetre, with a part of the job and an old plan at once (`tests/test_parted_walls.py`).
- **Said without being asked**: at the stop, and on each line of a wall typed as a whole: "a wall may change kind on its way: part it by metres".
- **No wall of the BIM model is cut**: a line [says which metres of a wall it holds](part-of-a-job.md#a-part-of-a-wall). `say_type` holds the walls typed as a whole; the parts stand beside the model (`Held.typed`).
- **New and standing walls by colour** (W1.580, W1.583). Where the sheet tells them so, the session shows the person the plan in the sheet's own colours (`walls as drawn.png`: each number beside its wall, nothing drawn over one), says which colour it took for new and which for standing, and which walls are which by their numbers. One yes for all. Those that stand go under "stands already". **The colours on the plan hold, never the key alone**: on two of three sheets of the one job tried the printed key did not fit its plan. Where key and plan do not fit, or two sheets disagree on a wall, both are said in that same question, and which was taken; the plan that is measured holds for now. With no key and no colour, or one that is not plain, it says so and asks wall by wall, or leaves them "type not given". Our code reads no colour (#603), and what is kept is the person's answer. **Not built**: a line that is in doubt because two sheets disagree; the person settles it, or leaves the wall out.
- **Once a person said what stands**, or that none does (`"stands already": "none"`), and left no metre without a word, "some of this may be there already" is no longer asked of the inside walls of that floor, but where its old plan is not clear (W1.589). A type alone does not say that a wall is new.
- **Not built**: the tool finds no such place by itself. At doorways and by thickness alone a cut would be wrong; where fill or colour changes it would have been right each time (#399).

## The new walls together

A firm that prices the new inside walls alone wants one number, and the lines stand by type, thickness and section (W1.589, `new_walls.added`). So where a person spoke of types the draft begins with their total: length and both areas, by floor, and for the house where more than one floor has inside walls.

```mermaid
flowchart LR
    l["the length of<br/>inside walls"] --> t["with a type"] & n["type not given"] & g["glazed screen"] & s["stands already"]
    t & n --> new["NEW INSIDE WALLS,<br/>in no section"]
    g & s --> not["told beside,<br/>not in it"]
```

- **New is what nobody said stands or is a screen.** The line says how many metres of it have no type, so a person who typed half a floor sees it; and how many metres of screen and of standing wall are not in it. Together they make today's length, tested on 300 drawn houses.
- **An item of its own, in no section** (`doubts.NEW_WALLS`, `sections.TOGETHER`, refs T.1 and on): it is not to be added to its lines, and who adds up the lines of inside walls counts nothing twice. It adds finished lines and measures nothing.
- **Its doubts are those of its lines**, and one of its own (`new_by_you`): by the old plan some of it stands already, and nobody said so.
- **In a job that is not all new** it is in doubt until a person said what stands, and left no metre without a word.
- **The total of the house names the floor** of which nobody said which walls are new. A floor whose walls all stand lacks nothing.
- It is in the draft alone, not in `list.json`.
