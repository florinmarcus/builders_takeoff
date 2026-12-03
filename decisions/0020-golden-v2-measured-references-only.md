# 0020. golden.v2: score only jobs with a measured reference; leave the rest out

Date: 2026-12-03. Status: **accepted** 2026-12-03 by Florin, with the estimator: "yes, that's the BoQ";
"dont count it"; "Keep, leave out". Builds on ADR 0019 (golden folder) and ADR 0017 (evals runner). ADR 0019's
consequence "the report counts them apart" is replaced, for the jobs below, by "left out".

## Context

golden.v1 has 16 cases. The scorer compares lines with measured quantities (unit, section, quantity). Two cases
have a reference with no measured lines:

| Case | golden.v1 reference | Measured lines? |
|---|---|---|
| F-012 | the client's collection sheet: one £ sum per work section | no; the estimator has a BoQ behind it |
| F-016 | a PDF quote: one £ sum per heading | no; nothing measured behind it |

The runner treats a job with no `takeoff.xlsx` as a failed import, so F-016 would show as "1 job failed".

## Decision

```mermaid
flowchart LR
    v1[("golden.v1<br/>16 cases")] --> v2[("golden.v2")]
    v2 --> s["15 scored cases<br/>F-012 reference = the BoQ"]
    v2 --> lo["left_out: F-016<br/>files kept, never run"]
    s --> run["evals/run.py"] --> rep["report: scores<br/>+ 'left out: 1 job'"]
    lo -.->|"skipped"| run
```

1. **F-012: the BoQ becomes the reference.** The estimator's internal tender breakdown (the BoQ) replaces the
   collection sheet as `takeoff.xlsx`. The collection sheet moves to `answer/`.
2. **F-016: left out.** Its files stay in the golden folder. It is not split, not run, not scored and not counted.
3. **The golden list says what is left out.** The newest `golden.vN.json` has `"left_out": [{"id": "F-016",
   "why": "no measured reference"}]`. The runner reads it; the report gives only how many jobs were left out.
4. **A change is a new version.** golden.v2 is written with the BoQ copied and hashed (ADR 0019 decisions 3 and 6),
   and only its hash goes in git.

## Options considered

1. **Count F-016 apart in the report** (ADR 0019's first plan). Rejected by Florin: it is noise in every report.
2. **Delete F-016's files.** Rejected: kept for checking by eye later.
3. **Score section coverage from the £ headings.** Rejected for now: a weak score, and hand work per job.

## Consequences

- The runner change and its tests are in `evals/run.py` (`left_out`).
- Copying the BoQ needs a fresh Dropbox key with `files.content.read` (ADR 0019 decision 3).
- Two other cases may hold prices rather than quantities. They were not discussed and stay as they are until
  their files are checked (parking lot P60).
