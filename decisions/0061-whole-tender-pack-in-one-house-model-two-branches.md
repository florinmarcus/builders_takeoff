# 0061. The whole tender pack goes into one house model; take-off and estimate branch from it

Date: 2026-12-13. Status: **proposed, parked** by Florin: "this is an ADR, I want to get this further, I don't want
to throw this in now". Nothing here is built before the 60% goal (work set, drawings-only headline, ADR 0060). Builds
on [ADR 0001](0001-scope-and-two-environments.md) (two environments), [ADR 0024](0024-specification-is-an-input-at-every-step.md)
(the specification is an input at every step), [ADR 0028](0028-read-every-page-into-one-house.md) (one house) and
[ADR 0057](0057-data-dictionary-built-from-takeoffs-key-set-before-house.md) (key set before house).

## Context

- A check on 13 Dec (read-only, counts only) found that the golden inputs were picked by `golden_mark.py`: every PDF
  or CAD file in the tender folders named per case. Specs and schedules inside those folders went in. Specs and
  schedules in other folders of the job were never looked at, and Word, Excel and CSV files were left out by
  extension. Work jobs: F-002, F-007 and F-009 have no spec or schedule anywhere in the job; F-008, F-011 and F-012
  have many, most of them likely issued after the bid (construction stage), so the firm did not have them either.
- What a firm gets at bid stage varies: some packs are drawings only; some add a spec, schedules, CAD files, or
  files from other design software.
- builders_estimate reads our house through the public house API. The take-off and the estimate are two views of
  the same building.

## Decision

```mermaid
flowchart LR
    pack[("tender pack, as received<br/>PDF drawings, CAD (DWG/DXF),<br/>specs, schedules, Word, Excel,<br/>other design-software files")] --> intake["intake<br/>register every file, dedupe PDF and CAD<br/>of the same sheet, flag stale or clashing"]
    intake -. "which wins?" .-> talk["short conversation<br/>with the estimator"]
    talk --> intake
    intake --> house["house model<br/>(one module, common)"]
    house --> to["take-off<br/>NRM 1 draft"]
    house --> est["estimate<br/>(builders_estimate, via the house API)"]
```

1. **Input is the whole tender pack, as received.** Every file the firm was sent: PDF drawings, CAD, specs,
   schedules, Word, Excel, and files from other design software (formats to confirm). Use what is there. What is
   missing is a question for the estimator, never a guess (rule 4). A pack of drawings only is a normal pack.
2. **Intake is plain code.** It registers every file (id, type, revision, date, hash), pairs a PDF and a CAD file of
   the same sheet, and flags a file that is older than another of the same sheet or that disagrees with it.
3. **A short conversation settles clashes.** When files overwrite or contradict each other, the estimator is asked
   once, at the start: "these two disagree / this one looks stale: which do you want?" (the grill, ADR 0038).
4. **The house model is one module, common to both branches.** Everything up to the house is shared. After it come
   two branches: the take-off (ours, NRM 1) and the estimate (builders_estimate, through the public house API).
5. **The golden set follows the same rule.** A case's input is the pack as the firm held it on the day of its
   take-off: every file dated on or before that day, every type. It would be a new golden record (v4); v3 stays.
   Only cases whose pack grows are re-run.

## Consequences

- The route reads more than PDFs: Word and Excel specs and schedules (tables by plain code), CAD where given.
- A new intake step with its own tech golden cases (a PDF and a DWG of the same sheet; a stale revision).
- Golden v4 changes inputs for some cases. Their scores before and after are not comparable without saying so.
- Parked until the 60% goal is met; parking lot P147.
