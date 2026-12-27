# Handover: manager state, 26 Dec 2026

For the next manager session. Open [ARCHITECTURE.md](../architecture/ARCHITECTURE.md) (the 8 principles),
[bim.md](../architecture/design/bim.md) and [bim-model.md](../architecture/design/bim-model.md) first: the gates block
edits, commits and starting a session until you have. Then this file, the work plan and the parking lot. This file is
overwritten at each handover; git keeps the old ones.

## Where we are, in one picture

```mermaid
flowchart LR
    drw["PDF drawings<br/>(S3 takeoff/)"] --> rd["designed drawing reader:<br/>code finds, the AI labels, code measures"]
    drw --> pr["prototype: the AI points at the walls,<br/>code measures (scratch)"]
    rd -. "outside walls closed on<br/>0 of 5 real jobs" .-> bim
    pr --> bim[("BIM model, always valid<br/>outside walls, storeys, heights, parts,<br/>openings, partitions by type")]
    bim --> qty["quantities by code"] --> list["2 rough lists, 1 for each<br/>pilot firm (26 Dec)"]
    list -.-> cal["our calibrated take-offs<br/>10 jobs, 1,211 lines"]
    classDef proto stroke-dasharray: 5 5
    class pr,list proto
```

Dashed boxes: scratch, not product code.

## How far the BIM model gets us (26 Dec, counted on the calibrated take-offs)

All 1,211 lines of the 10 work jobs, grouped by element. A count of lines, not of money.

| Part of the job | Lines | In the BIM model today |
|---|---|---|
| Outside walls, windows, outside doors | 170 | partly |
| Inside walls | 45 | started: partitions by type, one plan read |
| Rooms: floor, wall and ceiling finishes, inside doors | 323 | designed only ([inside the building](../architecture/design/bim-model-inside.md)) |
| Floors, foundations, frame, stairs | 157 | no |
| Roofs | 124 | no |
| Fittings and services | 264 | no |
| Drainage, demolition, alterations, outside works | 128 | no |

**The calibrated take-offs are not all our own measure:** 664 of the 1,211 lines still carry the firm's number (what the
line is was checked, the quantity was not measured again); 547 are ours, 431 of them by 2 or more methods. For outside
walls, windows and outside doors: 50 of 170 are the firm's. A miss on such a line may be the firm's slip.

## Done on 26 Dec

1. **Both pilot firms are the pilot** ([ADR 0112](../decisions/0112-both-pilot-firms-first.md)).
2. **First rough lists**, every quantity read from the BIM model:
   - B-002, new partitions by type, one plan (W1.228): 17 of 17 runs held, length by type within 3% of an AI count. An
     easy plan (each type in its own colour); a height for 3 of 17 runs only.
   - F-013, outside walls, windows, outside doors (W1.226, prototype): 6 of 8 lines within 10%, but 4 of the 6 rest on
     one wall area, and it was not a blind test. All areas assumed: no height checked by code.
3. **BIM model**: wall types, status and own height on inside walls; valid whatever the order of the adds (W1.229). Next
   gap: parts of one floor closed apart are never compared (P264).
4. **Gates**: big picture first (W4.2, [ADR 0113](../decisions/0113-big-picture-first.md)); the lock on the firms' own
   take-offs in the repo (W1.224); every gate judges the folder a command acts on, a helper's worktree too (W4.3).

## In flight

1. **Rooms** (W1.233) and the **blind count of all 10 jobs** (W1.234): see Next.
2. **The prototype** (W1.226b) is not on GitHub: its change is over the review's size limit. It is in S3 (below).

## Next

1. **One loop for every piece, and a grid of what ran on which job**: [ADR 0116](../decisions/0116-what-functional-means-and-one-loop-for-every-piece.md),
   [work plan, the grid](workplan.md#the-grid-every-piece-on-every-practice-job). Read the grid first.
2. Now: rooms (W1.233 fixes the open review findings of W1.232; W1.234 freezes a blind count of all 10 jobs). Then rooms on
   B-004 and the first firm's jobs, code unchanged. Outside walls pause ([ADR 0115](../decisions/0115-rooms-next-inside-the-outside-walls.md)).
3. **Nobody at either firm sees a list until we have something functional** (Florin, 26 Dec). Do not ask him for
   estimator time before that. What counts as functional: ADR 0116, point 1. The risk the red team named stays:
   we do not know yet whether the lists are what the firms need.
4. **Wall tables, blind, by hand, from printed numbers only** (W1.231; Florin's idea of an expected BIM model, cut down by
   the red team: lengths are a real second opinion, heights and opening sizes are the same printed numbers, and a clash is
   a question, not our miss). About 3 minutes a job. Compared on totals only: the prototype saved no upper walls one by one.
   - F-007: no new miss. First floor 48.1 m, ours 48.2; net area 197 and 201 m2, ours 197.
   - F-012: ground 81.6 m. The prototype's **length scores were taken from 76.2 m**, which leaves out one wall code could
     not measure; the BIM model holds 81.7 m. Read from the BIM model, two lines go from -6.7% and -8.2% to +0.2% and -1.5%.
     First floor 64.1 m, ours 64.5. Net area 305 m2, ours 308. Its wall height is 2.702 (to the plate) or 2.337
     (to the soffit): 23 m2 of difference, which one we measure is not settled.
   - Rules from it: every length is read from the BIM model, like every area (principle 2); every run saves its walls one by one.
   - Not done: jobs that print few dimensions (F-008, F-009), where our areas are furthest out.
5. The firm's numbers in our calibrated take-offs are presumed right until something is obviously wrong
   ([ADR 0114](../decisions/0114-firm-numbers-presumed-right.md)): a miss over 10% on such a line is measured afresh first.

## S3 (eu-west-2, bucket builders-estimate-jobs-090536882862, prefix takeoff/)

- Calibrated take-offs: takeoff/bt-cloud/calibrated/<job>/ for all 10 (expected.json, expected.md, team/ traces,
  base/), marker calibrated/expected-set.json; expected-CURRENT.md points there. Older versions are copied to
  takeoff/bt-cloud/old/ (checked); the originals at the top level (expected, expected-v2 to v6) stay as history
  (Florin, 22 Dec: "Old can stay"). Never score from them. `evals.expected_set.require` refuses a set that isn't
  approved, and reads calibrated/ by default. Every prefix, who writes and reads it, and the code that reads it:
  [data map](../architecture/design/data-map.md) (`evals/s3paths.py`).
- Drawings-only lists: `takeoff/bt-cloud/drawn-set-v2/` (9 jobs). Job cards: `takeoff/bt-cloud/job-cards/`.
- The first two rough lists with their raw readings (26 Dec, Florin's yes): `takeoff/bt-cloud/proto-w1.226/` (F-013; the
  prototype's code is there too, `code/`, a git bundle to put on `main` at 64b4a7d) and `takeoff/bt-cloud/proto-w1.228/` (B-002).
- Firm drawings: `takeoff/drawings/<job>/`.
- The firms' own take-offs: ADR 0104. The repo guard is in place (merged 26 Dec): only the answer-key builder
  (`evals/drawn.py`, `evals/drawn_set.py`, `evals/expected_set.py`, `evals/answer_key.py`, `evals/team.py`) may name
  the drawings-only set, the ideal set or the raw take-offs. The AWS lock is in place only once Florin has done the
  steps in ADR 0104. The plain judge (`evals.expected_judge`, no `--golden`) uses our calibrated take-offs. The pair
  judge headline (`evals.judge_flow`) and the ledger still score the drawings-only set (ADR 0073), so a Claude
  session cannot run them; they run only from Florin's own terminal until P238.
- Holdout, never tuned on or read: F-003, F-006, F-010, B-001, B-003.

## How we work with Florin (from his own words)

- He listens rather than reads: one point at a time, top-down, short, plain. Numbers and asks first.
- His words: "calibrated take-off", "the firm's take-off", "runtime", "drawing reader", "BIM model validator".
  Never "key", "ruler", "product" or ADR and item numbers alone; name things by what they are.
- Every result carries its scope: which jobs, how many lines, what was left out. Bands by number.
- BIM model first, take-off second. No shortcut from a drawing to a quantity.
- One change at a time; reproduce a failure in a test before fixing it; prototype first, then design.
- Opinionated over undecided: a wrong default that is scored gets found and fixed; an unscored line is a hole.
- Developers need Florin's own words in their own chat for S3 writes, merges outside this repo, deletes and big
  steps. Batch those asks; give him the exact line to paste.
- Autonomy (21 Dec): the manager decides developers' questions itself; when unsure, asks 2+ independent subagents.

## Open asks for Florin

1. The AWS steps of the lock (ADR 0104): untested; the manager walks him through them.
2. An estimator at each firm, only once something is functional (ADR 0116).
3. Accept, or change, the proposed ADRs 0098, 0099, 0101, 0104 to 0109, 0111, and the proposed points of 0113.
4. The full NRM 1 text, if the client has it, into builders_takeoff_nrm (P245).
