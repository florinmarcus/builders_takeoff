# Work plan

Item IDs: `W<area>.<n>`. The manager edits this file. Finished items are removed (git keeps them).
Next free: see `python tools/next_id.py w`.

## Area 1: first draft take-off

| ID | Item | Who | State |
|---|---|---|---|
| W1.1 | Repo set-up: README, rules, context, architecture, loop, hooks, plugin skeleton | manager | done |
| W1.2 | Research: public UK take-off and BoQ samples, typical length, NRM 1 vs NRM 2 ([findings](../research/takeoff-samples.md)) | helper agent | done |
| W1.3 | Test inputs: about 10 public planning jobs with scaled, readable drawings (from planning-harvest) | planning-harvest stream C | running |
| W1.4 | ADR: the draft take-off format (sections, columns, units, confidence) | manager | next |
| W1.5 | Draft take-off skill v0: one test job, end to end | stream | next |
| W1.6 | Run v0 on five test jobs; list what fails | stream | later |

## Area 2: the firm's side

| ID | Item | Who | State |
|---|---|---|---|
| W2.1 | Discovery: what a pilot firm keeps in its cloud folder (read-only, with consent); questions for the estimator | manager | next |
| W2.2 | Plugin install guide for a firm's laptop | stream | later |

## Area 3: quality

| ID | Item | Who | State |
|---|---|---|---|
| W3.1 | Eval: compare a draft with an estimator's own take-off, element by element | evals | later |
