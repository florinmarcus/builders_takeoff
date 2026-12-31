# 0231. Half of each new batch of jobs is for practice, half is shut; and who says yes to what in S3

Date: 2026-12-31. Status: **proposed**; accepted when its pull request is merged.
Design: [which jobs may we tune on](../architecture/design/evals.md#which-jobs-may-we-tune-on), [data map](../architecture/design/data-map.md).

```mermaid
flowchart LR
    b["a new batch of<br/>public jobs, unopened"] --> d["a draw by a fixed seed,<br/>by kind of job"] --> p["practice: joins<br/>the regression at once"]
    d --> s["shut: one blind test"] --> p2["then joins<br/>the regression"]
```

## Context

Florin wants more and more jobs in the regression, and refurbishments and parts of a job among them. Each job that we open to build on is lost as a fresh test.

## Decision (Florin, 31 Dec 2026)

1. Of each new batch, half is for practice and half is kept shut. The draw is by a fixed seed, by kind of job, and stands on the ticket before anybody opens a job.
2. A shut job is used once, in a blind test. Then it is known, and joins the regression.
3. The locked holdout of the firms' jobs stays as it is, for the last test before shipping.
4. The five work jobs that were in no regression yet (B-002, B-004, F-002, F-008, F-013) join it: their drawings may be read by the session that runs known houses.
5. A session apart, which writes no code, may open our own measures of the known houses, only to score. It gives out sums by house, and the id, floor and size of each lost room. A room's name stays with that session, outside the repo: never in git, an issue, a pull request or a message.
6. **S3**: the architect says yes to a new folder that is worth keeping. Deleting, moving and overwriting still need Florin's own words.

## Not chosen

- All new jobs for practice: then nothing can tell whether we fit the tool to the jobs we know.
- A shut job used twice: after the first look at its result, rules are made on it.

## Consequences

- A firm's own take-off, the answer sets, the holdout and P-027 to P-029 stay as shut as before.
- A result says how many of its jobs are practice and how many were fresh.
