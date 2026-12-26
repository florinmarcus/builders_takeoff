# proto/w1232: a rough reading of rooms on one plan (scratch, not the drawing reader)

Step 4 of [inside the building](../../architecture/design/bim-model-inside.md#build-order), brief
[W1.232](../../requirements/briefs/W1.232.md). No firm content here: paths and page names come from a config outside git.

1. `find.py`: the drawing reader's finders, as they are; the long hatched strips become H1 ...; pictures for the AI.
2. `trace_walls.py`: a fresh AI session says what each H is and traces the walls and piers no finder found.
3. `build.py`: measures each trace on the page's drawn lines, each face on one line (W1.239, `bim/reader/job/faces.py`), settles pieces and traces (W1.237), offers the walls, finds the empty spaces, offers the
   rooms, runs the floor check. Writes every wall and room one by one (`answers.json`).
4. `label.py`: a fresh AI session names each gap, then each room's ceiling, by id. `build.py` runs again after each.
5. `compare.py`: the rooms against the frozen count. `sheet.py`: the list and the coloured plan.

`cases.py`: one small made-up case for each slip met on the real plan.
