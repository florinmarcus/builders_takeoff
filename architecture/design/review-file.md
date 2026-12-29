# Review file v0: the take-off line format

> Where am I: [architecture](../ARCHITECTURE.md) → **this page**.

```mermaid
flowchart LR
    d["draft take-off<br/>(BIM route, bim/draft/:<br/>does not fit yet)"] -.-> v[("review.vN.json")]
    v --> chk{"takeoff.review.validate<br/>schema + rules + versions"}
    chk -- ok --> sc["scorer (evals/)"]
    chk -- not ok --> err["list of problems,<br/>plain English"]
```

The file a draft take-off lives in (W1.7, [ADR 0004](../../decisions/0004-review-file-and-two-steps.md)). JSON is the
source of truth; plain code checks it, standard library only (ADR 0006). Code: `takeoff/` (`review.py` the rules,
`schema.py` the schema reader, `files.py` versions in a folder, `review.schema.v0.json` the contract).

Today its one user is the scorer: `evals/importer.py`, `match.py`, `score.py` and `run.py` read take-off lines through
it ([evals](evals.md)). The BIM route's draft take-off is to be written in it ([ADR 0094](../../decisions/0094-route-builds-a-bim-model.md)); it does not fit yet, [below](#does-the-draft-fit).
Until then the draft is [a workbook](draft.md).
The old plugin, its views (md, csv, xlsx) and step 2 were removed by ADR 0095.

- No third-party packages. `takeoff/schema.py` knows only the schema keywords we use; a new keyword is refused.
- A table of bad cases in `tests/test_review_stdlib.py` says which ones the schema rejects; the plain code must agree.

## What is in the file

```mermaid
flowchart TB
    f["review.vN.json"] --> h["header: job, drawings<br/>(file, sha256, pages, number,<br/>revision, scale, scale checked)"]
    f --> sp["header: specifications, optional<br/>(id S1.., file, title, revision,<br/>pages, sha256)"]
    f --> s["15 sections, fixed, in build order"]
    f --> q["questions, with answers"]
    s --> st["status: applies, or not applicable + reason"]
    s --> c["confidence: drawings, dimensions,<br/>specification, consistency<br/>(good / partial / missing + reason)"]
    s --> l["lines: ref, description, quantity, unit,<br/>source (drawing, page, how measured, basis,<br/>also: other drawings and pages),<br/>NRM 1 code (optional),<br/>spec_ref: spec, page, clause (optional)"]
    l --> ch["builder changes:<br/>version, field, was, now, why"]
```

- Schema: [takeoff/review.schema.v0.json](../../takeoff/review.schema.v0.json). Code: [takeoff/](../../takeoff/).
- Example (a made-up rear extension): [tests/fixtures/rear-extension/](../../tests/fixtures/rear-extension/).

## Rules the code checks, beyond the schema

1. The 15 sections are all there, in build order, each once.
2. "Not applicable" has a reason and no lines. "Applies" has confidence on all four dimensions.
3. A section that applies but has no lines must have a question.
4. Line refs are unique. Every line points to a drawing in the header, with a page that the drawing has.
   A line whose figures come from more than one drawing lists the others in `also` (drawing and page), each
   checked the same way (W1.19). The main drawing is the one measured from; `also` needs a main drawing.
   Each drawing names its `file`, its `sha256` and its number of `pages`, so anyone can find the same sheet and
   know it is the same file (source tracing, [ADR 0005](../../decisions/0005-team-and-review-loop.md) section 5).
5. **Basis** says how a quantity was found: `dimensioned` (written on the drawing), `scaled`, `counted`,
   `assumed` (a guess), `provisional` (a provisional sum), `builder` (said by the builder in step 2). Provisional
   and builder lines need no drawing.
6. A guess (`assumed`) must have a question on that line. So does a quantity scaled from a drawing whose scale was
   not checked. Nothing may be `scaled` from a drawing marked `no_scale`: that is an error even with a question. Use
   `assumed`, with a question. **`do_not_scale` is no bar** ([ADR 0134](../../decisions/0134-a-do-not-scale-note-does-not-stop-us-measuring.md)):
   such a sheet is measured like any other. Not built: the code still refuses it, as `no_scale` (P375).
7. Step 1 writes version 1. Builder lines, changes, notes and answers belong to version 2 or later.
   A builder may change a line's description, quantity, unit, how measured, basis, or remove it. Nothing else
   changes in v0 (parking lot P6).
8. Each change's "was" equals the value before it. Values after changes keep their type (quantity a number, unit
   from the list).
9. Specifications (ADR 0024) are optional, so older files stay valid. Each has an id `S1`, `S2` ..., unique. A line's
   optional `spec_ref` (`{"spec": "S1", "page": 3, "clause": "F10/120"}`) must name a specification in the header,
   with a page that it has. It says where the description's specification comes from; it is never a quantity's
   source.

## Does the draft fit?

No (W1.317, P320). What [the draft](draft.md) says and v0 has no place for:

| The draft has | v0 of this file |
|---|---|
| things not measured, with why and where to look | every line needs a quantity; only a section with no lines may say so, by a question |
| numbers calculated, from a schedule, read by eye, or said by the estimator | `basis` knows none of these. `builder` is close to "said", and is refused in version 1 |
| NRM 2 work sections, and "section not settled" | our own 15 sections, and an optional NRM 1 code |
| totals beside the lines they add up | no mark for a total: whoever adds up counts it twice |
| the ids of the elements a line was read from | no field, and extra fields are refused |
| a line listed apart, in no total | no field |
| doubts that change no number, or wait for an answer | a question is on a line or not; it does not say what it can change |
| lengths off a sheet marked "do not scale" | refused (P375) |

And v0 wants what the draft does not have: each drawing's sha256, page count, revision and scale check, and four marks of confidence for each section that applies.

## Versions

```mermaid
flowchart LR
    a[("vN")] --> cmp{"vN+1 compared to vN"}
    b[("vN+1")] --> cmp
    cmp --> r1["every earlier value unchanged"]
    cmp --> r2["lists only grow at the end:<br/>lines, changes, notes, questions, answers"]
    cmp --> r3["new items carry version N+1"]
    cmp --> r4["version = N + 1, same job"]
```

Only `version`, `saved_at` and `made_by` may differ at the top. Files are named `review.v1.json`, `review.v2.json`.
The check runs on the whole folder: versions 1..N, no gaps.
