# Which part of a wall stands (W1.529)

**Purpose:** on a house that is altered, how the BIM model holds which part of each wall stands already, is new, or is not clear, and the lengths read from it. Built; no run calls it yet.

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → [bim model](bim-model.md) → **this page**. Code: `bim/reader/job/plan_lines.py`, `bim/reader/job/old_plan.py`, `bim/bimmodel/wall_parts.py`, and the three `_by_state` of `bim/bimmodel/quantities.py`.
> Tests: `tests/test_old_plan.py`, `tests/test_wall_parts.py`. Why it is so: [ADR 0254](../../decisions/0254-a-held-wall-says-which-part-of-it-stands.md).

On an altered house some walls stand already, and one wall may be old for half its length. The plan of the floor as it is now, laid over the new one, tells them apart ([ADR 0254](../../decisions/0254-a-held-wall-says-which-part-of-it-stands.md)). Code alone does it; the AI is not asked.

```mermaid
flowchart LR
    m[("the walls held,<br/>their ends moved<br/>and joined")] --> l
    n["the lines of<br/>the new plan"] --> l
    o["the lines of the old plan<br/>of this very floor"] --> l{"old_plan.lay: one place where both faces<br/>of a third of the held walls or more<br/>lie on old lines, 50 mm off at most,<br/>and no other place<br/>comes within 90% of it?"}
    l -- "no" --> w["why not, in words;<br/>no wall gets a part"]
    l -- "yes" --> p["each wall from its start:<br/>stands, new, not clear"]
    p -- "add_wall_parts" --> c{"wall-parts"}
    c -- "fails" --> r["Refused"]
    c -- "passes" --> h[("wall_parts, by wall")]
    h --> q["walls_by_state,<br/>centre_line_by_state,<br/>outer_girth_by_state"]
```

- **A record beside the wall.** `status` ("new", "existing") is another thing: it decides how thick a wall may be, and is never written here. No wall, length, room or close changes by a part.
- **After the walls are held**, never on the strips: their ends are moved and joined first, and a part laid before that could lie past its wall.
- **The rule and its numbers are those of the try** ([old or new](evals.md#old-or-new-a-try-w1521)), held together by a test. Eight of 11 floors fitted there, and of what it called 98.7% was right.
- **The three make up the length of today.** Along the middle each side of the ring is split by its own wall. Round the outside a corner goes with the end of its own wall, and the step between two walls in one line with the part at that end of the thicker one. A thickness that is missing leaves the outside unknown by state too. In [a ring by bodies](bim-model-inside.md#a-ring-by-bodies) each side of it is its wall's, a step that of the wall whose end shows; the middle is half of the outer and half of the inner sides; what a wall runs on into the house, and a wall left out of the ring, is in no part.
- **A floor where the old plan does not fit, or that has none, has no parts**: then the three are not given at all, and it is as today. So each of the three `_by_state` answers metres by state, or `None`, and no `Value`: the length itself has the basis and the question. A wall with none among others that have some is "not clear".
- In code: `bim/reader/job/plan_lines.py` (the lines of a sheet, by the way they run), `bim/reader/job/old_plan.py` (where the old plan lies, and what each wall is), `bim/bimmodel/wall_parts.py`. Not in the IFC file.

| Id | Rule | Tolerance | Must refuse |
|---|---|---|---|
| `wall-unknown` | its wall is held | - | a wall not held |
| `wall-parts` | once a wall; in the three words; from its start to its end, with no gap and no part twice | 1 mm | a gap; an overlap; parts that end before the wall or past it; another word; a second record |
