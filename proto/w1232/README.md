# proto/w1232: a rough reading of rooms on one plan (a prototype, not the drawing reader)

Every room and door result is run here. Its design page: [drawing reader, a whole job](../../architecture/design/reader-walls.md#two-looks).
Step 4 of [inside the building](../../architecture/design/bim-model-inside.md#build-order), brief
[W1.232](../../requirements/briefs/W1.232.md). No firm content here: paths and page names come from a config outside git.

1. `python -m bim.reader.floor.find CONFIG RUN`, from the repo's own folder (product code by now, W1.500): the drawing reader's finders, as they are; the long hatched strips become H1 ...; pictures for the AI. Draw `plan_box_mm` about 10 mm wider than the walls, so that the
   printed dimensions round the plan are in it (P620). It takes the plan's own scale, proved on its lines
   where it can be; a lone printed scale, or one only a far-off scale bar says, is used and said to be not checked; else it stops with a question. The config answers: `"scale_id"` picks one of the printed scales, `"scale"` gives one, and `"scale_sure": true` stays with it where the drawing says otherwise (W1.335, [the rule](../../architecture/design/reader-scale.md#page-scale)).
2. `python -m bim.reader.floor.look_walls RUN` (this and the next three are product code by now, W1.561): a fresh AI session says what each H is and traces the walls and piers the strips do not give whole (W1.242: each strip is
   shaded from end to end in `pictures1`). A strip it does not label is not offered; the run lists it. The prompts are in `bim/reader/floor/prompts/` (W1.482), one file a version; `trace_walls.v1.md` is the wording up to W1.241.
   Then `python -m bim.reader.floor.look_names CONFIG RUN` (W1.337): what each text on the plan is the name of, by id, once a reading, into `names.json`, with `prompts/room_text.v1.md`; the looks again copy it. Without it code reads the names alone.
3. `build.py`: measures each trace on the page's drawn lines, each face on one line (W1.239, `bim/reader/job/faces.py`), settles pieces and traces (W1.237), offers the walls, finds the empty spaces, ends the open lines and marks the rooms that rest on one (W1.244, W1.245, `bim/reader/job/open_lines.py`), offers the
   rooms, runs the floor check. Writes every wall and room one by one (`answers.json`).
4. `python -m bim.reader.floor.look_gaps RUN`, then `... look_rooms CONFIG RUN`: a fresh AI session names each gap, then each room's ceiling, by id. `build.py` runs again after each. The config's `"ceilings"` is the sheet it is shown for the ceilings, and `"ceilings_number"` that sheet's printed number:
   `build.py` and `sheet.py` write it in a room's source ("ceiling from ..."). Without it the run stops at the first room with a ceiling's word.
5. `look_again.py` (W1.242): once, after the last build. Shows what is still open by id; the answer goes into `RUN/again`, where
   `build.py` and the two looks of step 4, each with `--before RUN`, run as before, on a new BIM model. Run it once a reading.
6. `glass.py` (W1.249): once, after that. The lines that could be a thin glass screen, by id; the answer goes into `RUN/again/glass`, where `build.py`, `look_rooms ... --before RUN/again` and `build.py` run.
   `RUN/again` stays the same reading without them. The gap prompt is now `prompts/gaps.v2.md`; v1 was worded for one plan.
7. `doors.py` (W1.254): the inside doors, after the rooms. Its steps: [inside doors](../../architecture/design/reader-doors.md#inside-doors). A schedule's heading that code does not know is asked about once, by id, with `prompts/door_columns.v1.md`; the answer is `columns.json` (W1.316).
   A door drawn with no wall held is shown close up, once, by id (`near_look.py`, `prompts/door_alone.v1.md`; the answer is `near.json`, the pictures are in `near/`; W1.377).
   Before it, and before `openings.py`, once a job: `schedules.py OUT.json --floors CONFIG ... --files PDF ...` (W1.415) lists the pages that print sizes; code only. Put OUT.json's path in the sheets file as `"found"`; without it the schedules listed by hand are read as before.
   [Its rules](../../architecture/design/reader-windows.md#which-sheets-print-the-sizes); a file named in `never_open.txt` beside it is not opened. About half a second a page.
8. `openings.py` (W1.318): the windows and outside doors, after the last `build.py`; needs the held outside walls only. [Its rules](../../architecture/design/reader-windows.md#outside-openings). Then once a job, also one of a single floor, `openings.py --storeys OUT OUT ...`: a tag on two floors' plans is a question, and so are, by name, the schedule's rows on no plan read (`job_questions`, the same in each file). A sheet with two plans needs `"other_plans_mm": [[x0, y0, x1, y1]]` in the config.
9. `stairs.py` (W1.326): the stairs of one floor, by itself: it failed on new houses (W1.340) and was mended on those (W1.345). **No quantity reads the stairs before a new blind test, with one exception (W1.372): the floor that a stair takes off the room it is drawn in, as it is always assumed and always asked about.** **When:** once a reading, on every storey, the lowest too, after the last `build.py` and before the list is made; with the page, box and scale of that storey's rooms. `measure` writes `stairs.json`; HOUSE.json names it, one a reading, as the storey's `"stairs"` (`proto/w1272/house.py`); [the single run](../../architecture/design/run.md#the-stairs-step-w1463) does all of this itself. Left out: the list is as before. `find` (the places, the pictures), `ask` (two blind looks a place), `measure`. Its config and its design: [stairs](../../architecture/design/reader-rooms.md#stairs).
10. `compare.py`: the rooms against the frozen count. `sheet.py`: the list and the coloured plan.

`cases.py`: one small made-up case for each slip met on the real plan.

A step that asks the AI asks once more when the answer is refused (W1.309) or cannot be read as one JSON object (W1.362), and says "asked twice"; the first answer stays as `NAME_refused.json`. Refused again, the step stops: do not run it a third time, report the reading as not made.
