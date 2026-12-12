# 0051: A second firm consents to its 4 past jobs for evals (B-001 to B-004)

Date: 12 Dec 2026. Status: accepted (Florin, 12 Dec 2026: "Yes, they gave us the yes. I can vouch for that." and
"I gave you consent on [the second firm]. ADR, cheap test, I agree."). Amends the consent part of ADR 0001 for this firm and this
purpose only, like ADR 0043 did for the first firm. Does not decide a split or any golden set.

## Context

All golden jobs so far come from one firm and one kind of work (new-build houses). Florin fears we fit that firm and
that building type. A second firm, a drylining and fit-out subcontractor working mostly on refurbishment, gave its
4 past jobs: priced trade quotes (quantity, unit, rate per wall and ceiling type) and the drawing packs. The files
are already in S3 under `jobs/`. An investigation (12 Dec, laptop note) found that 3 of the 4 carry quantities
measured by the firm with drawings behind them; the 4th carries totals only.

ADR 0001 says firm files come into our environment only with written consent for a named purpose. ADR 0034 says a
second firm's numbers need their own record before they go in git.

```mermaid
flowchart LR
    firm["second firm<br/>written consent"] -->|"vouched by Florin"| s3[("S3 jobs/ prefix<br/>quotes + drawing packs")]
    s3 --> laptop[("laptop, outside git<br/>B-00x to folder map")]
    laptop --> evals["evals only<br/>(gate test, later a set)"]
    evals -->|"ids and verdicts only,<br/>after a new ADR 0034 record"| git[("git")]
    s3 -.->|"on request"| del["removal"]
```

## Decision

1. **Consent.** The firm gave written consent; Florin vouches for it. Its 4 past jobs may be used in our environment.
2. **Purpose: evals only.** Testing and scoring our take-off drafts. Not for pricing, rate cards, marketing or any
   other use.
3. **Ids.** The jobs are B-001, B-002, B-003 and B-004. The map from id to S3 folder lives on the laptop only
   (`~/bt-ideal/second-firm/ids.txt`), never in git. The `B-` prefix keeps them apart from the first firm's F-0xx jobs.
4. **Where files live.** S3 `builders-estimate-jobs-090536882862/jobs/` (as now) and the laptop, outside git. A copy
   under `takeoff/` for cloud sessions (ADR 0042) needs its own line in this record first.
5. **Names dropped.** Any importer of these quotes drops the client's, the main contractor's and people's names
   (they appear in quote headers and attendance sheets). The firm's name is not written in git either.
6. **Numbers stay off git.** No B-00x quantity, verdict or price goes into git until a record under ADR 0034 says
   otherwise. Reports in git may say that a B-00x test ran and what it decided, without its numbers.
7. **Removal.** The firm may ask for its files to be removed: a delete of its four `jobs/` folders, the laptop
   copies and any run folders, logged.

## Consequences

- A cheap go/stop test on one job can run now (laptop, numbers on the laptop).
- No split, set or ledger columns yet. Which B jobs tune and which are held out is a later decision, after Florin
  sees the test.
- The first firm's split (seed 20261203) and its holdout are untouched.
