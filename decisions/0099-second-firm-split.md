# 0099. The second firm's split: work B-002, B-004; holdout B-001, B-003

Date: 2026-12-18. Status: **proposed** (Florin accepts). Brief W1.169. Design and profile:
[second-firm split](../architecture/design/second-firm-split.md). Builds on ADR 0051 (consent), 0034 (numbers only in
git), 0060 and 0073 (the holdout is never tagged), 0093 (the holdout is never uploaded).

```mermaid
flowchart LR
    b4["B-004<br/>totals only, BIM model"] -->|rule 2a| work[("work<br/>B-002, B-004")]
    b2["B-002<br/>expected set built,<br/>uploaded to a market product"] -->|rule 2b| work
    b1["B-001<br/>measured"] -->|"rule 1, 3: the only 2 eligible"| hold[("holdout<br/>B-001, B-003")]
    b3["B-003<br/>measured"] --> hold
```

## Context

The second firm's 4 past jobs (ADR 0051) had no work/holdout split. Florin wants 2 for work and 2 held out, chosen by
a stated rule and fixed before anyone looks at results. The rule was written and committed before it was applied
(commit `b7f81b2`, design note). No score, reader run or quantity value was used.

## Profile (numbers and kinds only)

| | B-001 | B-002 | B-003 | B-004 |
|---|---|---|---|---|
| kind of work | refurbishment (private house) | refurbishment, office fit-out (healthcare) | fit-out (healthcare, listed building) | new build (flats, office workspace) |
| storeys in the drawings | 5 | 3 (part floors) | 8 and roof | 7 and roof |
| PDF files / pages | 19 / 19 | 13 / 17 | 294 / 829 | 1,183 / 2,359 |
| drawing pages: vector / picture / text only | 19 / 0 / 0 | 11 / 1 / 0 | 269 / 24 / 41 | 1,687 / 129 / 124 |
| main kinds | wall and ceiling type plans per floor, type sheets | GA plans, ceiling plans, setting out, section | GA plans, details, sections, elevations, schedules | GA plans, details, elevations, sections, setting out, schedules, roof |
| scales seen most (pages) | none printed as 1:N | 1:100, 1:50 | 1:50, 1:100, 1:25 | 1:100, 1:50, 1:10, 1:20 |
| CAD files (DWG) | 0 | 0 | 18 | 279 |
| the firm's take-off | measured (582 rows with a quantity) | measured (88) | measured (127) | **totals only** (quantity column empty: 0 rows) |
| BIM model (IFC) | no | no | no | **yes**, about 7 months newer than its PDFs (ADR 0094) |
| already used as a work job | no | **yes**: expected set built, 13 PDFs uploaded to a market product (17 Dec) | no | yes: IFC target (ADR 0094) |

Counts are by plain code on every PDF page in each job's `input/` folder (all revisions in the pack, so B-003 and
B-004 count superseded sheets too). Kinds come from file names and page text. "Measured" counts rows with a number in
the quote's quantity column; no value was read.

## Decision

1. **The rule** (manager's proposal, agreed by Florin, with clause 2b added by W1.169):
   1. Both holdout jobs must be scoreable: measured quantities with drawings behind them.
   2. a. Totals only, or a BIM model: work. b. Already used as a work job (tagged or rewritten into an expected set,
      or uploaded to a market product): work.
   3. Fill the rest by seed 20261203 (`random.Random(20261203).shuffle` of the eligible ids in order, first ones
      held out). Exactly 2 eligible: both held out, no draw.
   4. Balance check: swap only if the holdout is very unlike the work side.
2. **Applied.** B-004: work (2a, both reasons). B-002: work (2b). B-001 and B-003 are the only eligible jobs, so both
   are held out; the seeded draw did not run.
3. **Balance check: no swap.** The holdout is not all pictures (B-001 all vector; B-003 mostly vector). The work side
   has refurbishment and fit-out (B-002) and housing (B-004), so the holdout has no kind of work the work side lacks
   entirely.
4. **The split is fixed.** Work: B-002, B-004. Holdout: B-001, B-003. Never redrawn. The holdout is never tuned on,
   never tagged before a milestone run, and never uploaded to a market product (as ADR 0093 says for F-003, F-006,
   F-010). The F split is unchanged.

## Why clause 2b

The rule as first written would let a job that method work has already touched be held out. B-002's lines were
rewritten into an expected set and its drawings went to a market product on 17 Dec. ADR 0060 and 0073 say the holdout
is never tagged; ADR 0093 says it is never uploaded. A held-out B-002 would break both, and it would not be unseen.
Without 2b the seeded draw would have held out B-002 and B-003. With 2b, B-001 takes B-002's place.

## Options considered

1. **The rule as first written** (seeded draw over B-001, B-002, B-003). Rejected: it holds out B-002, which is
   already used as a work job.
2. **This decision** (clause 2b, then the rule).
3. **Wait for a fifth job.** Rejected: Florin wants the split now, and 4 is what the firm gave.

## Consequences

- The work side has one job with measured quantities (B-002). B-004 has totals only, so it is for the BIM model
  route and totals checks, not line scores. Tuning on the second firm rests on one measured job.
- B-003 is large (276 drawing files, 8 storeys). A holdout milestone on it is a big run.
- AGENTS.md "Scoring" lists the B split (ids only).
- Notes with any firm text, the id map and the scripts stay in S3 at `takeoff/bt-cloud/profile-w1.169/`.
- Seen by accident: the first page of B-001's private audit note (S3) was read before digits were masked, so a few
  B-001 quote quantities were seen. Nothing from it was used for the split or written down; it is logged in the S3
  notes. No B-001 value goes into any method.
- This session read the B job folders under `jobs/` read only, with Florin's yes in its chat (18 Dec). ADR 0051 point
  4 asks for a record before a copy under `takeoff/`; no copy was made. Only the notes went to `takeoff/`.
