# How to extend the drawing reader: a habit or a wall style finder

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → [bim-reader](bim-reader.md#layers-the-core-apart-from-drawing-habits-w1177)
> → **this page**. The rules behind it: [testing.md](testing.md) (no fix without a failing flavour; anchors; the
> isolation gates).

This shows the only two ways in. Both start red. Neither touches the core.

```mermaid
flowchart LR
    miss["a miss on a real plan,<br/>traced to its cause"] --> q{"a new way to<br/>draw a WALL?"}
    q -- "yes" --> f["a finder:<br/>bim/reader/finders/"]
    q -- "no: something drawn<br/>that is not a wall,<br/>or drawn oddly" --> h["a habit:<br/>bim/reader/habits/"]
    f & h --> core["bim/reader/core/:<br/>closed, do not touch"]
    classDef open fill:#d9f2dc,stroke:#2e7d32
    classDef closed fill:#e0e0e0,stroke:#616161
    class f,h open
    class core closed
```

Since W1.180 the storey's outline is given ([bim-reader.md](bim-reader.md#today-the-outline-is-given-w1180-florin-18-dec)):
the core picks, per side, the band whose inner face runs along the whole side. Habits still clean the ink (seam A) and
the candidates (seam B) before that; a habit matters when it changes which inner face a side sees, or makes a wall's
band whole.

## Add a drawing habit

| Step | What |
|---|---|
| 1. red first | a flavour in `bim/firm_sheet.py` (`FLAVOURS` and its drawing) and a tiny sheet in `tests/test_reader_causes.py`, both failing; strict expected fails naming the cause. Add the flavour to `FLAVOURS` in `tests/test_duplex_circle.py` |
| 2. the file | `bim/reader/habits/<id>.py`: a class with `id`, `flavour` (the flavour of step 1), `seam` (A ink, B candidates, C region), `media`, `after`, a pure `detect(drawing) -> Evidence or None` and a pure `apply(items, evidence) -> items`; `HABIT = <Class>()` at the end. Seam A marks lines `not_faces`, never deletes ink; seam B drops candidates by index |
| 3. the registry | one line in `bim/reader/habits/__init__.py` `REGISTRY`, at its place in the seam's order |
| 4. the bench | the tiny sheet joins `TINY` in `tests/test_habit_isolation.py` with its flavour; run the leave-one-out test (default suite and `-m bim`): on every sheet without the flavour, `detect` is None and nothing moves |
| 5. green | remove the expected-fail marks; the full circle green in code mode |
| 6. real plans | `tools/real_run.py --check RUN_A RUN_B`: only jobs where the habit is detected may move; then the AI gate, two runs |
| never | import another habit; read style or medium with an if-else; touch `bim/reader/core/`, a finder or the style profile in the same commit |

## Add a wall style finder

| Step | What |
|---|---|
| 1. red first | a style in `bim/firm_sheet.py` `STYLES` and in `tests/test_finders.py` `vectors()`, failing: the Duplex and the box in that style |
| 2. the file | `bim/reader/finders/<name>.py`: a class with `id` and `find(drawing) -> WallCandidate list`; thresholds from the style profile and `bim/reader/tolerances.json`, none built in |
| 3. the registry | one line in `bim/reader/finders/__init__.py` `FINDERS` |
| 4. alone | `tests/test_finders.py`: it finds its own style and nothing of another |
| 5. green | every style and flavour of the full circle; the real-plan ratchet (a finder change is a code change: two AI runs) |
| never | read another finder or a habit; drop candidates for the core; touch `bim/reader/core/` |

## Never touch without Florin

`bim/reader/core/` (bands, clashes, largest group, outer ring, walk, corners) and the L0 types. A core change needs
its own commit with `Core change: <reason>`, a failing test on hand-made `Band` objects (`tests/test_core_bands.py`)
first, and Florin's merge.
