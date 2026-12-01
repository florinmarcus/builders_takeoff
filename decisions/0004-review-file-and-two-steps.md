# 0004. Draft take-off: two steps, a fixed review file, versions

Date: 2026-12-01. Status: **proposed**. Agreed with Florin (product owner, not a builder) in a grill session.
To be reviewed with the pilot estimator: [estimator review](../requirements/estimator-review.md).

## Context

A take-off must be consistent: every run gives the same shape of result, so builders can trust it and we can
measure it. Some drawings are clear; some are not. The builder's time should go only where drawings are unclear.
Research: [public samples](../research/takeoff-samples.md) (small builders group by build stage; full NRM bills are
for larger jobs).

## Decision

```mermaid
flowchart LR
    b["Builder in the Claude app:<br/>'review this job'"] --> s1["Step 1, on its own:<br/>read drawings, measure,<br/>rate confidence"]
    s1 --> v1[("review.v1.json<br/>frozen")]
    v1 --> s2["Step 2, with the builder:<br/>fast where clear,<br/>question by question where not"]
    s2 --> v2[("review.v2.json, v3 ...<br/>builder's changes added")]
    v2 --> x["spreadsheet<br/>rates blank"]
    v1 & v2 --> reg[("register file<br/>one row per take-off")]
    v1 -.->|"difference = how we improve<br/>(only with the firm's consent)"| loop["outer loop"]
    v2 -.-> loop
```

1. **Two steps.** Step 1 runs alone: it reads every drawing, measures, and rates confidence. Step 2 goes through the
   result with the builder.
2. **Step 1 measures.** Every line already has a quantity, unit, source and how it was measured. Step 2 checks and
   corrects.
3. **One file format.** JSON is the source of truth, checked by plain code against a schema. A Markdown view is made
   from it by code, for reading.
4. **Fixed sections, always present, in build order:** preliminaries; demolition and openings; groundworks and
   drainage; ground floor; external walls; frame and upper floors; roof; windows and doors; internal walls and
   stairs; insulation; services; finishes; fittings; external works; provisional sums, exclusions and assumptions.
   A section that does not apply says "not applicable" and why. Nothing is silently missing.
5. **NRM 1 element code** on each line (optional, hidden from the builder's view), so lines can be checked against NRM.
6. **Confidence per section, on four dimensions**, each good / partial / missing with a short reason:
   - drawings: are the right drawings there (for a roof: roof plan and a section)?
   - dimensions: written on the drawing, scaled from it, or absent?
   - specification: is the material or build-up stated, or assumed?
   - consistency: do plans, elevations and sections agree?
   The weakest dimension sets the pace of step 2 for that section. Each line still keeps its own source and method.
   No percentage scores.
7. **Versions, never overwritten.** Step 1 writes `v1`. Each step 2 session saves a new version. The builder's
   changes are added beside step 1's values (was, now, why), never on top. A plain-code check confirms every new
   version keeps all earlier values unchanged. We do not rely on the storage's own history.
8. **The firm's files stay with the firm.** Review files live in the job's folder in the firm's storage. In our
   tests they live in our private store. We see a firm's files only with its consent (ADR 0001).
9. **Register:** a simple file in the firm's storage, one row per take-off: job, folder link, latest version,
   status (step 1 done, with the builder, ready to price), open questions. A simple screen on top later. Monday.com
   or other tools later, optional per firm.
10. **The builder starts it** in the Claude app, pointing at a folder or a planning reference. It runs on the firm's
    own Claude plan. Nothing runs on our servers.
11. **Output for pricing:** a spreadsheet made by code from the latest version, rate column blank.

## Options considered

1. Step 1 reviews only, no measuring. Rejected: the builder's time would go on clear lines too.
2. Group by NRM 1 elements. Rejected for now: builders price by build stage. The code is kept on each line.
3. One confidence label per line. Rejected: it hides why something is unclear.
4. Monday.com as the register now. Rejected for now: set-up time for the pilot, and other firms may not have it.
5. Rely on Dropbox version history. Rejected as the main record: it expires and can be deleted.

## Consequences

- Needs a JSON schema, a version check and a Markdown and spreadsheet maker: plain code with tests.
- Everything here may change after the estimator review.
