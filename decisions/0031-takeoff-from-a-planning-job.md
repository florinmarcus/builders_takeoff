# 0031. Take-off from a planning job: planning connector in, Google Drive out, rough costs on request

Date: 2026-12-04. Status: proposed (Florin's ask, 4 Dec 2026, for a pilot demo).

## Context

The planning connector (planning-harvest) finds jobs and holds their drawings as page text and pictures. Florin
wants a button on a job ("Start take-off") that makes a draft take-off and keeps it in the builder's Google Drive,
and "Open take-off" once one exists. He also wants rough costs when the builder asks. AGENTS.md rule 3 says
never send a price or a quote.

## Decision

1. A new skill, `planning-takeoff`, separate from `draft-takeoff`. It reads the job through the planning
   connector (`council_planning_read_document`) and measures by the `draft-takeoff` steps 3-10, so the
   measurement rules stay in one place.
2. The card sends the message `Start a draft take-off for <council> <reference>`. The skill owns this text.
3. Output goes to the builder's Google Drive, through the Google Drive connector they add in the Claude app:
   `Take-offs/<council> <reference>/` (characters that break folder names become `-`). The review workbook (or CSV) becomes a
   Google Sheet; `review.v1.json` and `review.md` sit beside it. If the folder exists, the skill opens it and
   offers review or redo; a redo goes into a new folder. Nothing in Drive is deleted or overwritten. Florin's
   Drive for the demo.
4. The planning connector gives no file, so the review file's `sha256` for these drawings is a source key: the
   SHA-256 of `planning-connector|council|reference|document`, made by `job_files.py`. The file name is
   `planning:<council>/<reference>/<document>`. The schema is not changed.
5. A page picture has no true size, so nothing is `scaled` from it: only written figures and counts.
6. Rough costs only when the builder asks: rates only from the builder (chat or their own Drive sheet); Claude
   maps rates to lines; plain code (`job_files.py costs`) checks units and does the sums; a line with no rate
   stays blank and the total says it is incomplete; the file is marked DRAFT GUESS and is never sent. This is a
   draft for the firm's own use, not a price sent to a client, so rule 3 still holds.
7. The skill saves the Drive link back through the planned `council_planning_save_takeoff` (planning-harvest
   W3.62) when that tool exists, and skips the step when it does not.

## Options considered

- A mode inside `draft-takeoff`: one skill, but it would pass the two-page limit and mix firm folders with
  connector pages.
- Our own server writes to Drive: needs a server, keys and consent; ADR 0001 keeps the firm's files off our side.
- Change the schema to allow a missing hash: a schema change for a demo; a source key is enough for now (P110).
- Costs from a rates table of ours: we would be inventing rates. Refused.

## Consequences

- The firm's drawings and take-offs stay in the planning connector and the builder's Drive, never in git.
- The header hash for connector drawings does not prove which bytes were read (P110).
- Rough costs exist as a draft file the firm keeps; the wording "DRAFT GUESS. Not a price or a quote." is fixed
  in code and tested.
