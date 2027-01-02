# Which part of a wall stands (W1.529)

**Purpose:** on a house that is altered, how the BIM model holds which part of each wall stands already, is new, or is not clear, and how the run, the draft and its first sheet say it.

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → [bim model](bim-model.md) → **this page**. Code: `bim/reader/job/plan_lines.py`, `bim/reader/job/old_plan.py`, `bim/bimmodel/wall_parts.py`, and the three `_by_state` of `bim/bimmodel/quantities.py`; `bim/joblist/old_walls.py` from there to the list. In the run: `bim/run/gates.py`, `bim/run/old_plans.py`, `proto/w1451/`.
> Tests: `tests/test_old_plan.py`, `tests/test_wall_parts.py`, `tests/test_old_in_draft.py`. Why it is so: [ADR 0254](../../decisions/0254-a-held-wall-says-which-part-of-it-stands.md).

On an altered house some walls stand already, and one wall may be old for half its length. The plan of the floor as it is now, laid over the new one, tells them apart ([ADR 0254](../../decisions/0254-a-held-wall-says-which-part-of-it-stands.md)). Code alone does it; the AI is not asked.

```mermaid
flowchart LR
    m[("the walls held,<br/>their ends moved<br/>and joined")] --> l
    n["the lines of<br/>the new plan"] --> l
    o["the lines of the old plan<br/>of this very floor"] --> l{"old_plan.lay: do half of the walls' faces lie<br/>on the new plan's own lines, and is there<br/>one place where both faces<br/>of a third of the held walls or more<br/>lie on old lines, 50 mm off at most,<br/>and no other place<br/>comes within 90% of it?"}
    l -- "no" --> w["why not, in words;<br/>no wall gets a part"]
    l -- "yes" --> p["each wall from its start:<br/>stands, new, not clear"]
    p -- "add_wall_parts" --> c{"wall-parts"}
    c -- "fails" --> r["Refused"]
    c -- "passes" --> h[("wall_parts, by wall")]
    h --> q["walls_by_state,<br/>centre_line_by_state,<br/>outer_girth_by_state"]
```

- **A record beside the wall.** `status` ("new", "existing") is another thing: it decides how thick a wall may be, and is never written here. No wall, length, room or close changes by a part.
- **After the walls are held**, never on the strips: their ends are moved and joined first, and a part laid before that could lie past its wall.
- **The rule and its numbers are those of the try** ([old or new](evals.md#old-or-new-a-try-w1521)), which takes them from here; a test holds the numbers still. Eight of 11 floors fitted there, and of what it called 98.7% was right.
- **The three make up the length of today.** Along the middle each side of the ring is split by its own wall. Round the outside a corner goes with the end of its own wall, and the step between two walls in one line with the part at that end of the thicker one. A thickness that is missing leaves the outside unknown by state too. In [a ring by bodies](bim-model-inside.md#a-ring-by-bodies) each side of it is its wall's, and an end that shows goes as the [shared sides](run-questions.md#a-wall-shared-with-a-neighbour-w1531) have it, by the same function: with the wall in whose line it stands, or as a step with its own; the middle is half of the outer and half of the inner sides; what a wall runs on into the house, and a wall left out of the ring, is in no part.
- **A floor where the old plan does not fit, or that has none, has no parts**: then the three are not given at all, and it is as today. So each of the three `_by_state` answers metres by state, or `None`, and no `Value`: the length itself has the basis and the question. A wall with none among others that have some is "not clear".
- In code: `bim/reader/job/plan_lines.py` (the lines of a sheet, by the way they run), `bim/reader/job/old_plan.py` (where the old plan lies, and what each wall is), `bim/bimmodel/wall_parts.py`. Not in the IFC file.

<a id="in-the-run-and-the-draft"></a>
## In the run and the draft

```mermaid
flowchart LR
    g["stop 1: a floor's answer<br/>may name its old plan:<br/>file, page, box, scale"] --> r["the floor is read,<br/>as today"]
    r --> h["its walls are held, once,<br/>and the old plan is laid<br/>over the new one"]
    h --> f[("old walls.json:<br/>the parts by wall,<br/>or why not")]
    f --> s["stop 2: the walls in<br/>three colours, or why not"]
    f --> m[("the BIM model")] --> l["the list: each wall length<br/>with its parts"]
    l --> d["the draft: under the line<br/>up to three rows 'of it'"]
    f --> n["the first sheet: each floor<br/>not told apart, and why"]
```

- **The old plan is named by a person**, at the first stop beside the ceiling plan and the schedules: `"old": {"file", "page", "box_mm"}`, and `scale` only where it is not the new plan's. It is in no floor's mark: naming one reads no floor again. None named: as today. **A sheet of the new work is refused**, as its walls would all be said to stand: the plan of any floor, where the two boxes share half of the smaller (beside it on one page, in a box of its own, the old plan is taken); and a page that any floor is given as its ceiling plan or another plan, as an answer holds no box for those. The price: a sheet that holds the old plan and such a ceiling plan cannot be used, and its floor is told as not told apart.
- **Judged once.** The parts are worked out on the walls as the reading holds them, before any answer, and saved by wall. An answer that takes a wall out takes its parts along; a wall that an answer makes otherwise has none, and is "not clear". Only a floor that is read again, or given another old plan, is judged again.
- **The second stop asks nothing new.** The picture has each part in its colour (brown stands, orange is new, purple is not clear), and the question says what they mean; where the old plan does not fit it says why, and the picture is as today. Another box or scale for the old plan draws it again.
- **The line of today stays as it is**, with its number and its place in every total. **Worked out last** (`old_walls.on_lines`), once no length moves any more: of the walls that the line still names, and only where the three make up the length it still has, to the millimetre. Of an inside wall that a line holds [only in part](part-of-a-job.md#a-part-of-a-wall), they are those of these very metres (W1.572). What a person says [stands already](wall-types.md#a-wall-that-changes-kind-on-its-way) has none: their word holds, and the line says how much of it the old plan calls new. So an answer that takes a wall off, or a whole side shared with a neighbour, takes its parts along, and the shared line has its own. Where a person gave only a part of a side as shared, or as [not of this home](run-questions.md#what-is-not-of-this-home-w1571), or a line has the second reading's number, no three stand under it: it says that it is not told apart, why, and keeps its doubt. Under it up to three rows "of it", each with its metres, in no total, with no ref, each "by the old plan" and its sheet. Areas and doors have none: step 1 is of wall lengths alone.
- **In doubt.** On a job that is not all new every line says that some of it may be there already, but for the floors and ceilings of which [a person said what the work is](old-work.md). On a wall length whose parts leave under a millimetre not clear, that one doubt goes; all others stay, and it goes off no other line. Where some is not clear, the doubt says how many metres.
- **Nothing new at all.** Where no wall of a floor has a new part of 0.3 m or more, the doubt stays on its lengths, and the line, the second stop and the first sheet say: "the old plan and the new one show the same walls here: nothing new, or the wrong sheet". It catches a copy of the new plan in a file of its own. It asks nothing; a floor that is truly untouched only keeps a doubt it has today.
- **The first sheet names every floor that was not told apart, with its reason**, on a job that is not all new and wherever any floor has an old plan: the old plan does not fit, or none was named. Who named which pages of the old house makes no difference. It says which floors were told apart, for their walls alone, and that every other number counts all as new work.
- **It knows what a person said, too** (W1.592). On a floor with no old plan that fits, where they said that some inside walls [stand already](wall-types.md#a-wall-that-changes-kind-on-its-way) it says that these are no new work, and what is still counted as new, in metres: glazed screen, which only has no area, the inside walls they gave a type, those nobody spoke of, and the outside walls. "All its walls are counted as new work" stands only where they said of no wall that it stands. How much stands is said [in one place](wall-types.md#a-wall-that-changes-kind-on-its-way) alone. The metres are those of the draft's own lines (`old_plans.of_walls`), so whoever says that a wall stands feeds nothing here. With nothing said the words stay.
- **Not here:** floors, ceilings and rooms (step 2), walls taken out, openings made now.

| Id | Rule | Tolerance | Must refuse |
|---|---|---|---|
| `wall-unknown` | its wall is held | - | a wall not held |
| `wall-parts` | once a wall; in the three words; from its start to its end, with no gap and no part twice | 1 mm | a gap; an overlap; parts that end before the wall or past it; another word; a second record |
