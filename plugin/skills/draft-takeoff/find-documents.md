# Find and identify the documents (step 1, P100)

Do not assume the drawings are in the current folder. Find them, sort them, and get the builder's yes before you
measure anything.

```mermaid
flowchart LR
    a["look in the folder<br/>Claude was opened in"] --> b{"PDFs there?"}
    b -- no / unclear --> ask["ask the builder where<br/>(another folder, attached files)"]
    ask --> c
    b -- yes --> c["sort by title block<br/>and content"]
    c --> d["drawings D1..<br/>specifications S1..<br/>other papers (skipped)"]
    d --> e["flag old revisions,<br/>duplicates, missing kinds"]
    e --> f["show the list,<br/>wait for yes"]
```

## Where to look

1. The folder Claude was opened in, and its sub-folders one or two levels down (for example `drawings/`, `docs/`).
2. Files the builder attached to the chat.
3. Nothing there, or you cannot tell which files are this job's? **Ask the builder** where they are: another folder
   (they give the path) or files to attach. **Never search the whole disk**, the home folder or other jobs' folders.

## Sort every PDF

Open each one (text first: `pdftotext -layout FILE -`, or read the pages). Decide by the title block and the
content, not by the file name.

| Kind | How you know | Id |
|---|---|---|
| Drawing | a title block with a drawing number, a scale or "do not scale", plans, elevations, sections, site plan | `D1`, `D2` ... |
| Specification | a spec, construction notes, a schedule of finishes, doors or windows, a notes-only sheet (`specs.md`) | `S1`, `S2` ... |
| Other paper | a letter, a quote, an invoice, a planning decision notice, a design and access statement, a survey report | skipped, listed |

A sheet with a drawing and a long notes panel is a drawing; its notes are read as a specification too (`specs.md`).

## Flag

- **Old revisions.** The same drawing number twice with different revisions (`A`, `B`, `P2` ...): keep the latest
  and list the older one as skipped. Cannot tell which is latest: ask.
- **Duplicates.** Same SHA-256, or the same number and revision under two names: keep one.
- **Missing kinds.** No floor plan, no elevations, no section, no roof plan, or no specification: each becomes a
  question. Measure what the drawings support; never fill a gap by guessing.

SHA-256 of a file:
`python3 -c "import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())" FILE`

## Show the list and wait

Before measuring, show a short list and stop for the builder's answer. For example:

> I found 7 drawings (D1-D7: plans, elevations, section, site plan), 1 specification (S1, construction notes) and
> skipped 2 letters. D3 is revision B; I skipped revision A. There is no roof plan. Is that everything, and are
> these the latest revisions?

Only a yes (or their corrections) lets you go on. Corrections change the list; show it again if it changed a lot.

## Where the outputs go

`review.v1.json`, the views, `loop.log.json` and any working files go in **the folder Claude was opened in**, even
when the drawings are elsewhere. No folder open, or it is not writable: ask where to save. Never write into the
folder the drawings came from unless that is the folder Claude was opened in. In the other steps, `OUT_FOLDER` is
this folder. Its `progress.json` (if any) turns on the live page (`progress.md`).
