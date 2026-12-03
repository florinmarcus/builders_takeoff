# 0028. Read every page, then build one house

Date: 2026-12-03. Status: **accepted** 2026-12-03 by Florin: "the drafter needs more structure. 1 run and collect
every image and note it down in a scrapbook. Loop through each image and generate outputs per image with metadata.
Deterministically validate the each image ref matching one extraction. Aggregate." and "Whatever we read per image
must add up to a real house." and "lets do it and see where this takes us." Replaces the drafter and reviewer loop
of ADR 0018 for drafting (Florin: "Lets drop the loop"). Builds on ADR 0027 (the judge).

## Context

On 7 work jobs the loop covered 22% of the firm's lines (judged, strict), a plain one-line prompt 42%. Review rounds
added 9 lines and changed 1 quantity in total: the loop scored as its first draft. The drafter wrote 46 to 112
lines, dropped items it could not measure and noted sheets it never read. Quantities: 31% within tolerance for
both. Research (laptop notes, `research_notes/LLM extraction from technical drawings/`): one call over many pages
loses recall; a whole A1 sheet as one image loses its dimension text; models read printed text well but count and
measure badly; cross-view checks and render-and-compare catch misreads; BIM tools keep one model and print every
view from it.

## Decision

```mermaid
flowchart LR
    pdf[("job PDFs")] --> inv["code: page list<br/>every page, sha256, size,<br/>text layer, vector lines"]
    inv --> sb["scrapbook<br/>one entry per page"]
    sb --> tr["per drawing page:<br/>overview + tiles + text layer<br/>-> transcription (md + JSON)"]
    tr --> v{"code: one transcription<br/>per page ref, schema,<br/>chains, text-layer recall"}
    v -- "fails" --> tr
    v --> house["one house model<br/>(IFC-shaped JSON,<br/>every value cites readings)"]
    house --> chk{"code: predict each reading<br/>from the house; proportions"}
    chk -- "disagrees" --> tr
    house --> q["take-off computed in code"]
```

1. **Page list (code).** Every page of every PDF, so none is missed: ref `P001`.., file, page, sha256, sheet size,
   text-layer words, vector line count.
2. **Scrapbook (one entry per page).** Kind, title, drawing number, revision, scale, what it shows. Code checks one
   entry per page ref.
3. **Per drawing page: transcribe, do not measure.** Rendered by us (overview plus tiles that never zoom out), with
   the page's text layer. Output: markdown with fixed headings and one JSON block (dimensions as chains, tags,
   counts, room outlines roughly, unreadable). Every value says where it came from.
4. **Deterministic validation.** Exactly one transcription per page ref; schema; chains add up; recall against the
   text layer where one exists. A failure triggers a re-read of that page or region.
5. **One house.** The readings merge into one model of the house: storeys, walls with build-ups, openings in walls,
   rooms, slabs, roof, beams. Every value cites its readings. Shaped like IFC so it can be exported later.
6. **Checks from the house.** Predict each reading from the model: same element same size on every sheet; plan width
   equals elevation width; schedule counts equal plan tags; room proportions on the picture agree with the read
   dimensions (no scale needed). A disagreement triggers a re-read; a re-read may change a value only when the page
   supports it; a conflict that stays becomes a question.
7. **Take-off computed in code from the house**, with our measurement rules in code.
8. **PDF libraries are allowed** (Florin: "We can use a pdf libraries"): pypdfium2 (Apache/BSD) to render and read
   text, pdfplumber (MIT) for vector lines. Not PyMuPDF (AGPL). The take-off core (`takeoff/`) stays standard library
   only; the pipeline lives in its own package (`extract/`) with its own dependencies.

## Consequences

- Built and tried step by step on one work job first (F-012: 14 A1 vector sheets with text layers, 338 A4 pages).
  We expect to learn and change the design as we go.
- More calls per job (one per drawing page, plus re-reads). Cost is measured on the first job.
- The reviewer loop (`takeoff/loop.py`, `loop_w27.py`) stays until the new route beats it, then goes.
- The plugin keeps its current route until the pipeline is proven headless.
