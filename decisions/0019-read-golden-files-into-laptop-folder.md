# 0019. Reading the firm's golden files into the golden folder on Florin's laptop

Date: 2026-12-03. Status: **accepted** 2026-12-03 by Florin: "all accepted, proceed." Drafted after discovery day, when the pilot firm's estimator agreed the golden
set in a grill session. Needs ADR 0017 accepted first. Builds on ADR 0015 decision 5 ("reading content needs a new
ADR"), ADR 0016 decision 5 (reading is a separate tool) and ADR 0007 (golden set, holdout). Closes parking lot P51
once built.

## Context

Discovery (ADR 0015) listed the firm's Dropbox by name only. With the estimator we picked 16 golden cases from 15
jobs and marked 1,399 files in the registry on Florin's laptop, each with a role:

| Role | Files | What it is |
|---|---|---|
| reference | 16 | the firm's take-off, or its priced schedule, bill, budget or quote: the expected output |
| input | 1,349 | the drawings and specs the take-off was made from |
| markup | 34 | the estimator's own measured mark-ups, one PDF per section: part of the answer |

The estimator's rule for what may be opened: take-offs, pricing, drawings and specifications only. Personal and
invoicing files stay out.

No file has been opened yet. `dropbox_read.py` reads only our mock folder (P51). The eval runner (W1.16) expects a
golden folder with one `F-nnn` folder per job, PDFs as input and `takeoff.csv` or `takeoff.xlsx` as the answer.

## Decision

```mermaid
flowchart LR
    consent["firm's written consent<br/>(purpose, files, place, deletion)"] --> key
    key["fresh key, same app<br/>+ files.content.read<br/>(typed at the prompt, memory only)"] --> build["golden builder<br/>reads only files<br/>marked golden"]
    reg[("registry.sqlite<br/>golden marks + manifest")] --> build
    dbx[("firm's Dropbox")] -->|"download marked files only"| build
    build --> gf
    subgraph laptop["Florin's laptop, outside the repo"]
        gf[("golden folder<br/>F-001/drawings/ (input)<br/>F-001/takeoff.xlsx (reference)<br/>F-001/answer/ (markups, original reference)")]
        map[("id-map.csv<br/>F-001 to real job")]
    end
    gf --> run["eval runner<br/>(ADR 0017)"] --> rep["report: ids and numbers only"] --> git[("git")]
```

1. **Consent first.** Before any file is read, the firm signs a short note: the purpose (testing our take-off
   drafts), which kinds of files (the four kinds above, for the agreed jobs), where they are kept (Florin's laptop
   only), for how long (until the pilot ends), and that they are deleted on request. Florin confirms it is signed.
2. **Only marked files.** The builder reads a file only if it is marked golden in the registry, and only with a role
   from the manifest. Anything else is refused before a request is made. A test checks it.
3. **A fresh key with content read.** The discovery key has `files.metadata.read` only, so Dropbox refuses to send
   file contents with it (and it lasts about 4 hours). In the same Dropbox app, the firm's admin ticks
   `files.content.read` as well and generates a new short-lived key. It is typed at the prompt and kept in memory, as
   in ADR 0015. `dropbox_map.py` stays metadata-only in code, whatever the key allows. Afterwards the admin unticks
   `files.content.read` again.
4. **Into the golden folder only.** Files go straight to the golden folder on Florin's laptop, outside the repo
   (ADR 0017 decision 1). Never into our repo, our cloud sessions or our private store.
5. **Layout that keeps the answer away from the drafter.**
   - `F-nnn/drawings/`: input files only (the runner copies only these to the drafter). PDFs only; CAD files are
     listed but not used.
   - `F-nnn/takeoff.xlsx` or `takeoff.csv`: the reference, as the importer reads it.
   - `F-nnn/answer/`: the mark-ups and the reference in its original format (for example a PDF quote). Never copied
     to the run folder.
   - `id-map.csv` (id to real job and case) stays next to the golden folder on the laptop.
6. **Checked as copied.** Each file's Dropbox content hash is checked after download. `golden.v1` lists every file's
   hash and role; only that list's own hash goes in git (ADR 0007 item 2). A change is `golden.v2`, never an edit.
7. **Nothing else leaves the laptop.** As ADR 0017 decision 4: reports hold ids and numbers only. Drafting runs
   headless on the laptop with no connectors and no web tools (evals design).
8. **Deletion.** One command deletes the golden folder and the id map. Run it at the end of the pilot, or the same
   day the firm asks.

## Options considered

1. **Copy into our private store and run evals in the cloud.** Rejected: firm files in our environment (ADR 0001,
   ADR 0017).
2. **Read from the synced Dropbox folder on the laptop.** Possible if the firm's Dropbox is synced there. Rejected as
   the main path: online-only files download unpredictably, and no content hash is checked (ADR 0015 option 2). Kept
   as a fallback for one job.
3. **Read everything in a job folder.** Rejected: brings in personal and invoicing files the estimator excluded.

## Consequences

- A work item (next free: W2.8) extends `dropbox_read.py`, or adds a small golden builder, for firm mode: consent
  check, read key prompt, golden-only fence, layout, hash check, delete command. Tested on the mock Dropbox first.
- References that are not a spreadsheet (one PDF quote) or that hold section totals only (up to three cases) cannot
  be scored line by line until the importer handles them. They are still copied; the report counts them apart.
- The estimator's mark-ups give a second check later (where each quantity was measured). Not scored yet.
- P51 closes when the firm mode is built and used once.
