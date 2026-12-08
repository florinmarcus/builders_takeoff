# 0041: Firm content and logs may be stored in AWS, in the existing estimate bucket

Date: 8 Dec 2026. Status: accepted for storage (Florin, 8 Dec 2026: "Yes, firm content. Can go on AWS, yes. You use
the existing bucket. There is already a bucket there where we put customers."). Not decided: running the model steps
in the cloud (see Open below). Amends the storage part of ADR 0001 and rule 10 of AGENTS.md for this bucket only.

## Context

Florin wants the work to run in the cloud and to keep the files in S3, not on the laptop. Logs and investigation files
that do not belong in git (tracing included) go to S3 as well. AGENTS.md rule 1 keeps firm drawings, take-offs and prices
out of git. Rule 10 keeps the firm's environment apart from ours and needs a decision record for anything that crosses.

The bucket is `builders-estimate-jobs-090536882862` (AWS account 090536882862, region as set on the bucket). It already
holds the estimate's `jobs/` and `overnight/` folders. Versioning is on and server-side encryption is set on the bucket.

## Decision

1. Firm content may be stored in the bucket above, under the prefix `takeoff/`: drawings, take-offs, the golden and ideal
   sets, run outputs, and the night-run state folder.
2. Logs and investigation files (tracing included) that are not in git go to the same bucket, under `takeoff/logs/`.
3. Git keeps ids, numbers and hashes only (rule 1, ADR 0034). Nothing in git points to a firm name.
4. Access is by the AWS profile on the laptop only. No public access, no sharing links.

```mermaid
flowchart LR
    laptop["laptop: runs, logs"] -- "sync (no firm text in git)" --> s3[("builders-estimate-jobs<br/>takeoff/ and takeoff/logs/")]
    laptop -- "ids and numbers" --> git[("git: this repo")]
```

## Open

- **Model steps in the cloud.** AGENTS.md rule 5 says no model on our server, and Claude reads the firm's plans. Florin
  wants everything in the cloud. This needs its own decision before any drafting run moves. Until then the model
  steps stay where they are now.
- **Shared bucket.** The bucket already holds other data (`jobs/`, `overnight/`). The takeoff prefix keeps firm content
  apart by folder, not by bucket. A separate bucket would need a new decision.

## Consequences

- The night plan's S3 item (requirements/night-2026-12-08.md) moves from blocked to: storage done here, model steps open.
