# Handover: manager state, 26 Dec 2026

For the next manager session. Open [ARCHITECTURE.md](../architecture/ARCHITECTURE.md) (the 8 principles),
[bim.md](../architecture/design/bim.md) and [bim-model.md](../architecture/design/bim-model.md) first: the gates block
edits, commits and starting a worker until you have. Then this file, the work plan and the parking lot. This file is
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
   take-offs in the repo (W1.224).

## In flight

1. **Gates, W4.3b**: a helper agent's push from its worktree is not reviewed (P262). Florin merges its PR. Until then a
   helper runs the push gate by hand, or the manager pushes from the main checkout.
2. **The prototype** (W1.226b) is not on GitHub: its change is over the review's size limit. It is in S3 (below).

## Next, put to Florin on 26 Dec, waiting for his yes

1. Finish outside walls on all 8 whole-building jobs: heights found by code, gables, walls below ground, the layers of a
   cavity wall; the designed reader in place of the prototype. Ring found by code or outline given is not settled (P258).
2. Before that, measure the 50 lines of outside walls, windows and doors that carry the firm's number.
3. Then rooms.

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
- Workers need Florin's own words in their own chat for S3 writes, merges outside this repo, deletes and big
  steps. Batch those asks; give him the exact line to paste.
- Autonomy (21 Dec): the manager decides worker questions itself; when unsure, asks 2+ independent subagents.

## Open asks for Florin

1. The order above: outside walls finished before rooms, the 50 lines measured first.
2. Merge the W4.3b PR when it is ready.
3. The AWS steps of the lock (ADR 0104): untested; the manager walks him through them.
4. An estimator at each firm for half an hour with the rough lists; what score is good enough to ship.
5. Accept, or change, the proposed ADRs 0098, 0099, 0101, 0104 to 0109, 0111, and the proposed points of 0112 and 0113.
6. The full NRM 1 text, if the client has it, into builders_takeoff_nrm (P245).
