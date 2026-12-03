# Posting progress to the live flow page (optional)

Only when the job folder holds `progress.json` with `{"url": "<artifact url>"}` and you have the `ArtifactData`
tool. Otherwise skip this file entirely. Progress never stops or slows the take-off: if a write fails, carry on.

Write one document, `collection` "live", `doc_id` "run": first `get` it for its `version`, then `set` it fresh
for this run, then `update` it; pin every write with `if_version` from the last result. Fields:

- `job`: the job id (folder name). `state`: "running", then "done" at the end.
- `step`: the step you are on, as numbered on the page: 1 drawings in, 2 register and scales, 3 openings compared,
  4 NRM rule per section, 5 item checklist, 6 measure each line, 7 code checks, 8 independent reviewer, 9 fix or
  ask, 10 Excel workbook, 11 go through it together. `done`: the list of finished steps.
- `lines`, `questions`: counts so far. `round`, `max_rounds`, `verdict` ("ship" or "fix_first"), `findings`
  ([{round, total, by: {kind: n}}]) only when a review runs.
- `updated`: now, ISO time. `log`: the list so far, plus one entry `{t, step, text}` per step, at most 30 kept.

Post at the start of each step and when it ends; not per line.

**Only counts and kinds go to the page.** Never quantities, descriptions, addresses, names, drawing titles or any
text from the drawings: the page may be shown to others. "77 lines measured, 6 questions" is right; "rear wall
9.0 m" is not.
