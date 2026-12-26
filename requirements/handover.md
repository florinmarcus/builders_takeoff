# Handover: manager state, 22 Dec 2026

For the next manager session (a new account). Read AGENTS.md first, then this file, then the work plan and the
parking lot. This file is overwritten at each handover; git keeps the old ones.

## Where we are, in one picture

```mermaid
flowchart LR
    drw["PDF drawings<br/>(S3 takeoff/)"] --> rd["drawing reader<br/>+ the AI finds the outline<br/>(prototype W1.206)"]
    rd --> bim[("BIM model<br/>add API, checks 1-7,<br/>storeys + wall heights (W1.207)")]
    bim --> qty["quantities<br/>face areas, centre line,<br/>outer girth (built)"]
    qty -.-> cmp["compare with our<br/>calibrated take-offs<br/>(10 jobs, approved)"]
    classDef proto stroke-dasharray: 5 5
    class rd,cmp proto
```

Dashed: done only in the scratch prototype (W1.206), not product code. No draft take-off is written yet.

Vector pages and picture pages (22 Dec): a page is lines (vector) or a picture (a scan, an image PDF). The design is
one flow with two ways in, joined at the resolver ([drawing reader](../architecture/design/bim-reader.md#vector-pages-and-picture-pages-scans-image-pdfs-one-flow)).
The pixel finder is built and tested on code-made pictures only, never on a real scan. The outside-wall prototype reads
vector pages only and does not use the finders or the resolver: the gap, step by step, is in
[the same page](../architecture/design/bim-reader.md#where-the-outside-wall-prototype-w1206-to-w1220-stands-against-this-design).
What the prototype does that the reader had no design for (walls on every storey, parts, heights, openings) is
designed, not built, with a build order and 6 questions for Florin:
[drawing reader, a whole job](../architecture/design/bim-reader-job.md) (W1.222).

## Done (merged or saved)

1. **Calibrated take-offs, all 10 work jobs**, approved "Manager for Florin 22 Dec 2026": F-002, F-005, F-007,
   F-008, F-009, F-011, F-012, F-013, B-002, B-004. All 1,203 of 1,214 lines scored (ADR 0110, no holes); 11
   holes, each explained (9 wait on NRM 1 text, P245; 2 rows name a room but no work); 60 gaps, each with a
   default. Built by the estimator team (evals/team.py: a lead, 2 blind estimators, a 3rd and 4th method, a
   geometry check). Where they live: see "S3" below.
2. **Rules this stretch** (read the ADRs). Status: 0110 is accepted. 0098, 0099, 0101 and 0105 to 0109 are
   **proposed, waiting for Florin to accept**: the work follows them, but ask him before treating them as settled.
   0102 is proposed too, but Florin agreed the layering on 18 Dec and its status says the manager accepts it: that
   one is the manager's to accept, not an ask for Florin.
   - NRM 1 for whole buildings, NRM 2 for trade packages, by job kind from the job card (ADR 0107).
   - A job with no firm quantities is scored on our full take-off (ADR 0108; B-004).
   - Job discovery is the first stage, run later by its own manager and team (ADR 0109, proposed; P244).
   - No holes: every kept line is scored; confidence is a tag, not an exclusion (ADR 0110).
   - Geometry check before freeze, also on our biggest lines with no firm figure; a fail keeps the firm's figure
     where one exists, else ours as a low default (evals.md).
   - Fill gaps only inside the firm's scope from the job card; whole missing elements are a gap "by others".
   - Sign rule: firm deductions keep their sign.
3. **Item list** method/dictionary.v2.json at 2.9, checked against NRM 2 (fair ends and door trims in m;
   linings banded by width; skirting paint by length, girth band). Old prompt benches replay "as of" the version
   they saw.
4. **NRM text**, private repo builders_takeoff_nrm: NRM 2 and NRM 3 PDFs and text (supplied by a client firm with
   its agreement), 284 checked NRM 2 quotes in quotes/nrm2/. Full NRM 1 text is still missing (15 sections only).
5. **BIM model** (bim/bimmodel): add API with checks 1-7, storeys (floor level, height), wall height with a
   per-wall override, judged thickness must be ASSUMED with a question, and quantities.py (face areas, centre
   line, outer girth). 60 new tests, 28 of them must-refuse.

## In flight (the next manager picks these up)

1. **Outside-wall prototype (W1.206)**, scratch, not product. The AI reads the outline and storey heights from the
   job card and plans, code measures, walls go through the BIM model add API, quantities come from the BIM model.
   Last result, 5 jobs (F-007, F-008, F-009, F-012, F-013), 13 lines, 2 runs each, before wall heights:
   4 within 10%, 2 within 25%, 4 within 50%, 3 over 50%; noise between runs at most 1.9%. Walls close on 3 of 5
   (F-007, F-012, F-013). F-012 centre line 0.15% from ours once it went through the BIM model.
   Causes of the misses: one height per building (wings overstated 30-40%); F-008 is two blocks and a unit on one
   plan; which leaf or face a line counts (F-013 block both leaves); net of openings not yet measured.
   **Next step:** rerun with storeys and a height per wall (now possible), F-009 piers measured from their own
   faces, F-008's unmeasured spot left as a question. Then, one change each: openings from the elevations; a leaf
   rule per item; blocks measured apart. Stop rule: if per-wall heights don't move F-009 and F-012 close, stop and
   look at the reading, not the BIM model.
   State of the prototype: code on branch claude/proto-w1.206c (head b51a78e, pushed, scratch,
   no PR); results in S3
   takeoff/bt-cloud/proto-w1.206/ (W1.206 runs, scores, bim_add files, and the W1.193 100-run noise baseline under
   w193-noise/).
2. **Inside walls, rooms and doors** come after outside walls. They are what the second firm's jobs (B-002, B-004:
   dry lining, partitions, decoration in existing buildings) need. The BIM model must then hold existing walls with
   new linings ("wall type and status", not built).
3. **Gate PRs for Florin to merge:** #121 (bim/reader core) and the W1.224 PR, in place of #122 (lock away the firms' own take-offs, ADR 0104,
   plus the AWS lock steps).

## S3 (eu-west-2, bucket builders-estimate-jobs-090536882862, prefix takeoff/)

- Calibrated take-offs: takeoff/bt-cloud/calibrated/<job>/ for all 10 (expected.json, expected.md, team/ traces,
  base/), marker calibrated/expected-set.json; expected-CURRENT.md points there. Older versions are copied to
  takeoff/bt-cloud/old/ (checked); the originals at the top level (expected, expected-v2 to v6) stay as history
  (Florin, 22 Dec: "Old can stay"). Never score from them. `evals.expected_set.require` refuses a set that isn't
  approved, and reads calibrated/ by default. Every prefix, who writes and reads it, and the code that reads it:
  [data map](../architecture/design/data-map.md) (`evals/s3paths.py`).
- Drawings-only lists: `takeoff/bt-cloud/drawn-set-v2/` (9 jobs). Job cards: `takeoff/bt-cloud/job-cards/`.
- Firm drawings: `takeoff/drawings/<job>/`.
- The firms' own take-offs: ADR 0104. With the W1.224 PR (in place of #122) merged, the repo guard is in place: only the answer-key builder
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

1. Merge gate PR #121 and the W1.224 PR, in place of #122 (it brings ADR 0104 and the lock).
2. Accept, or change, the proposed ADRs 0098, 0099, 0101, 0105, 0106, 0107, 0108, 0109 (not 0102: the manager's).
3. The full NRM 1 text, if the client has it, into builders_takeoff_nrm (unblocks P245's NRM 1 codes).
