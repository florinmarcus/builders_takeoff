# The second firm's split: 2 work, 2 holdout (W1.169)

> Where am I: [architecture](../ARCHITECTURE.md) → [evals](evals.md) → **this page**. No code in git. The decision
> and its why: ADR 0101.

The second firm's 4 past jobs (B-001 to B-004, consent ADR 0051) are split once: 2 for work, 2 held out. The rule
below was written and committed **before** it was applied, and before anyone looked at a result. Numbers and kinds
only here: no file names, titles or firm text (AGENTS.md rule 1, ADR 0034). The working notes, the id map and the
scripts are in S3 at `takeoff/bt-cloud/profile-w1.169/`.

```mermaid
flowchart LR
    jobs["B-001 .. B-004"] --> r1{"rule 1: measured quantities<br/>with drawings behind them?"}
    r1 -->|no: totals only| work["work"]
    r1 -->|yes| r2{"rule 2: BIM model, or already<br/>used as a work job?"}
    r2 -->|yes| work
    r2 -->|no| pool["eligible for holdout"]
    pool --> r3{"rule 3: more eligible<br/>than holdout places?"}
    r3 -->|yes: seeded draw| hold["holdout (2)"]
    r3 -->|no: all of them| hold
    hold --> r4{"rule 4: balance check"}
    r4 -->|"holdout unlike work"| swap["swap by the stated rule"]
```

## The rule

Proposed by the manager, agreed by Florin (brief W1.169). Rule 2 gains one clause (2b), for the reason given under it.

1. **Both holdout jobs must be scoreable**: the firm's take-off has measured quantities with drawings behind them.
2. **Some jobs go to work:**
   - a. A job with totals only goes to work. A job with a BIM model goes to work (it is truth to learn from).
   - b. *(added by W1.169)* A job already used as a work job goes to work: its lines tagged or rewritten into an
     expected set (ADR 0060, 0073: the holdout is never tagged), or its files uploaded to a market product (ADR 0093:
     the holdout is never uploaded). Why: a held-out job must be untouched by method work. Holding out a job that a
     method has already been tried on breaks the reason for a holdout. This was found by the profile, so the rule as
     first written could not hold its own purpose.
3. **Fill the rest by the golden set's seed.** Take the eligible jobs in id order, shuffle them with
   `random.Random(20261203).shuffle` (as `evals/run.py` `split()` does for the F jobs), and take the first jobs
   needed for the holdout. The rest go to work. If exactly 2 jobs are eligible, both are held out and no draw runs.
   If fewer than 2 are eligible, stop and ask Florin.
4. **Balance check.** If the 2 holdout jobs are very unlike the work side (all picture pages, or a kind of work the
   work side lacks entirely), swap the holdout job that differs most with the eligible work job that is closest to
   it, by id order on a tie, and record why. A swap may not break rule 1 or 2.

The split is then fixed: never redrawn, never tuned on, never uploaded to a market product (as for F-003, F-006,
F-010; ADR 0093).

## The profile

Filled after the rule above was committed (commit `b7f81b2`). Plain code on every PDF page of each job's `input/`
folder (the W1.162 survey code: paths, images, words, `1:N` in the text), all revisions in the pack. Kinds from file
names and page text. "Measured" counts quote rows with a number in the quantity column; no value was read.

| | B-001 | B-002 | B-003 | B-004 |
|---|---|---|---|---|
| kind of work | refurbishment (private house) | refurbishment, office fit-out (healthcare) | fit-out (healthcare, listed building) | new build (flats, office workspace) |
| storeys in the drawings | 5 | 3 (part floors) | 8 and roof | 7 and roof |
| PDF files / pages | 19 / 19 | 13 / 17 | 294 / 829 | 1,183 / 2,359 |
| drawing pages: vector / picture / text only | 19 / 0 / 0 | 11 / 1 / 0 | 269 / 24 / 41 | 1,687 / 129 / 124 |
| document pages (A4 text) | 0 | 5 | 495 | 419 |
| paper, most drawing pages | A1 | A3 | A0, A1 | A1, A3 |
| scales seen most (pages) | none printed as 1:N | 1:100, 1:50 | 1:50, 1:100, 1:25 | 1:100, 1:50, 1:10, 1:20 |
| CAD files (DWG) | 0 | 0 | 18 | 279 |
| the firm's take-off | measured (582 rows with a quantity) | measured (88) | measured (127) | totals only (0 rows with a quantity) |
| BIM model (IFC) | no | no | no | yes, about 7 months newer than its PDFs (ADR 0094) |
| already used as a work job | no | yes: expected set; uploaded to a market product (17 Dec) | no | yes: IFC target (ADR 0094) |

## Applied

| Job | Rule | Set |
|---|---|---|
| B-004 | 2a: totals only; BIM model | work |
| B-002 | 2b: expected set built; uploaded to a market product | work |
| B-001 | 1: measured; 3: one of exactly 2 eligible, no draw | holdout |
| B-003 | 1: measured; 3: one of exactly 2 eligible, no draw | holdout |

Since 2 Jan 2027: the two held out are measured by us and run now, by sessions apart, for one blind score; once it is told they are open jobs, and the firm's own take-offs of them stay shut ([ADR 0279](../../decisions/0279-b-001-and-b-003-are-measured-and-run-now-then-open.md)). Once our measure and run are sealed, and never before, B-001 goes to one market product too, one run; B-003 does not ([ADR 0278](../../decisions/0278-b-001-goes-to-a-market-product-after-our-blind-run.md)).

Rule 4: no swap. The holdout is mostly vector (B-001 all vector), and the work side has refurbishment and fit-out
(B-002) and housing (B-004). Without 2b the seeded draw over B-001, B-002, B-003 would have held out B-002 and B-003.

Limits: the work side has one job with measured quantities (B-002). B-001's sheets print no `1:N` scale in their
text. Storeys for B-001 were read from its plan titles; the others from the level field of the drawing numbers.
