# Drawing survey: what the 8 work-set jobs hold (W1.162, "Build a BIM model" D16)

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → **this page**. No code. Feeds the generated drawings (ADR 0094
> D3) and the [reader](bim-reader.md).

What real jobs send us, so our generated drawings can look like them and the drawing reader does not learn only our clean
style. Work set only (F-002 F-005 F-007 F-008 F-009 F-011 F-012 F-013); the holdout was not opened. Numbers and kinds
only: no drawing titles, numbers, firm text or images here (AGENTS.md rule 1, ADR 0034). Working notes, the page
data and the scripts are in S3 at `takeoff/bt-cloud/survey-w1.162/`.

```mermaid
flowchart LR
    s3[("job folders in S3<br/>8 work-set jobs<br/>528 PDFs, 3,332 pages")] --> code["plain code, every page<br/>paper, paths, images,<br/>text heights, 1:N found"]
    code --> cls{"page class"}
    cls --> doc["document: reports,<br/>specs (dropped)"]
    cls --> drw["drawing page: vector,<br/>picture or text only"]
    drw --> dup["duplicates dropped<br/>(combined sets, copies,<br/>superseded revisions)"]
    dup --> kind["kind per drawing<br/>rules on the file name,<br/>fixed by reading the sheet"]
    kind --> look["style: one proposed<br/>ground floor plan per job,<br/>read by eye"]
    look --> rec["recommendation for<br/>the generated set"]
```

## How it was measured

- **Page class (code).** *Vector*: 300 or more drawn paths. *Picture*: images cover half the page or more, under 300
  paths, under 300 words (a scan or a pasted image: no usable vector paths). *Text only*: drawing-size paper, under
  300 paths, no big image (a schedule or notes typed on a sheet, no line work). *Document*: A4 portrait text (reports,
  specifications); not counted as drawings.
- **Kind (code, then my reading).** Rules on the file name, then fixed by hand where a name says nothing (F-013's main
  set and F-009's combined set were read as contact sheets). Duplicates (a combined PDF of single sheets, a copy, an
  older revision of the same sheet) are dropped.
- **Scale (code).** Every `1:N` in the page text. A page can show several (drawing plus key plan or detail), so this
  is "scales seen", not one per drawing. F-013's main set has no text layer (see below), so code finds none there;
  I read 1:50 from its sheets.
- **Style (my reading).** One proposed ground floor general arrangement plan per job, rendered and read by eye, with
  code counts (stroke widths used by 5 or more paths; text height in mm on paper).
- **Storey.** From the floor plans present (my reading).

## Summary

| Kind | Jobs that have it (of 8) |
|---|---|
| floor plan, one per storey | 8 |
| roof plan (F-002: on the floor plan sheet) | 8 |
| elevation (F-002 has none) | 7 |
| section (F-009: on the elevation sheet) | 7 |
| site or location plan | 6 |
| door and window schedule (F-007: tables on the plan sheet) | 6 |
| construction detail | 5 |
| services plan (electrical, mechanical, drainage) | 5 |
| existing plans or survey | 5 |
| foundation plan | 4 |
| interior design plans and elevations | 2 |

- **Storeys.** 7 jobs have 3 floor levels (ground, first, second or attic); F-007 has 2.
- **General arrangement plans.** A1 landscape in 7 jobs (F-009: A2). 1:50 in 6 jobs; 1:100 in F-002 and F-009.
- **Vector or picture.** Floor plans are vector in 7 jobs. Pictures: F-002 (2 of 5 drawing pages: existing plans
  and a structural sketch), F-013 (15 of 63: hand sketches and a scanned plan set), F-005 (30 of 219: schedule pages
  with product photos).
- **F-008.** 0 picture pages. The 13 "no usable vector" pages of 40 are schedules: 11 are text only (typed door
  schedules, no line work), 2 more have a few hundred paths (table rules). No page is a scan.
- **Text as outlines.** F-013's main set (28 sheets) has no text layer: every letter is drawn as lines. Code cannot
  read its scale, labels or dimensions as text.
- **Not square to the sheet.** F-013's plans sit about 45° on the sheet; F-008 has walls at several angles.

### Style of the proposed ground floor plan

| Feature | F-002 | F-005 | F-007 | F-008 | F-009 | F-011 | F-012 | F-013 | Jobs |
|---|---|---|---|---|---|---|---|---|---|
| wall: hatched by wall type (diagonal brick, cross block) | | | yes | | | yes | yes | yes | 4 |
| wall: layered lines, grey fill | | yes | | | | | | | 1 |
| wall: layered lines, no fill | | | | yes | | | | | 1 |
| wall: solid grey fill | yes | | | | | | | | 1 |
| wall: two heavy lines, no fill | | | | | yes | | | | 1 |
| wall: solid black fill (what our drawing reader reads today) | | | | | | | | | 0 |
| door swings | yes | yes | yes | yes | yes | yes | yes | yes | 8 |
| furniture and sanitary blocks | | yes | yes | yes | yes | yes | yes | yes | 7 |
| section marks on the plan | | yes | yes | yes | yes | yes | yes | yes | 7 |
| door and window tags | | yes | yes | yes | | yes | yes | yes | 6 |
| dimension chains outside, 2 or more tiers | | | yes | | | yes | yes | yes | 4 |
| dimensions inside rooms | yes | | yes | | yes | yes | yes | yes | 6 |
| dimension ends: ticks (t) or arrows (a) | t | none | t | none on GA (on setting-out plans) | a | t | t | t | 5 t |
| room names | yes | yes (tag box) | yes | yes | yes | yes | yes | yes | 8 |
| room labels with area | yes | | | yes | | | yes | | 3 |
| grid lines with bubbles | | yes | | | | | yes | yes | 3 |
| colour beyond accents | yes (rendered) | | | | | | yes (floor zones) | | 2 |
| more than one drawing on the sheet | yes (3 plans, roof) | | yes (2 plans, tables) | | | | | | 2 |
| wall key (legend of wall types) | | | yes | | | yes | yes | yes | 4 |
| stroke widths in use (code) | 4 | 7 | 5 | 9 | 6 | 5 | 4 | 5 | 4 to 9 |
| text height on paper, mm (code) | 2.5 to 9.5 | 1.4 to 8.5 | 1.4 to 8.5 | 1.0 to 7.5 | 2.1 to 13 | 1.7 to 7.0 | 1.7 to 11 | outlines | 1 to 13 |

Common style: walls as two leaves with a pattern by wall type, door swings, furniture, section marks, door and window
tags, room names without areas, tick-ended dimension chains, a big title block and notes panel on the right, no grid.
A few stroke widths (4 to 9) and small text (about 1.5 mm to 2.5 mm for most labels).

## Recommendation for the generated set ("Build a BIM model" D3), in order

Drawing kinds, first to last:

1. **Floor plans, one per storey, 3 storeys, 1:50 on A1 landscape** (8 of 8 jobs).
2. **Roof plan** (8 of 8).
3. **Elevations, four sides** (7 of 8), then **sections** (7 of 8), 1:50 or 1:100.
4. **Site or location plan** (6 of 8), 1:100 to 1:500.
5. **Door and window schedule**, as a table on its own sheet or on the plan sheet (6 of 8).
6. Later: foundation plan (4), details (5), services plans (5).

Style features, first to last:

1. **Walls hatched by wall type**: two leaves and a cavity, diagonal lines for brick, cross-hatch for block, outline
   only for stud walls (4 jobs; 2 more draw layered lines). Then the other wall styles as variants: solid grey fill,
   layered lines without fill, two heavy lines. Not solid black: no job draws walls that way, and our drawing reader reads
   only that today ([bim-reader.md](bim-reader.md) step 2), so it will not read 8 of 8 jobs as they are.
2. **Door swings and door and window tags** (8 and 6 jobs).
3. **Clutter**: furniture and sanitary blocks, section marks, notes with leaders (7 jobs).
4. **Dimension chains with tick ends**, 2 or 3 tiers outside, some inside rooms (4 to 6 jobs).
5. **Room names**; areas on some sheets only (3 jobs).
6. **Title block, notes panel and wall key on the right** (most jobs).
7. **Variants for hard cases**: grid lines with bubbles (3 jobs), a plan at an angle on the sheet (1), text drawn as
   outlines with no text layer (1), colour floor zones (2), more than one plan per sheet (2), picture pages (3 jobs
   have some).

## Per job

Pages per kind after dropping reports and duplicates. "Scales seen" is every 1:N in the page text.

### F-002

PDF pages in the job folder: 7. Drawing pages kept (no reports, no duplicate copies): 5 (vector 3, picture 2, text only 0).

| Kind | Pages | Vector / picture / text only | Scales seen | Paper |
|---|---|---|---|---|
| floor plan | 5 | 3 / 2 / 0 | 1:100 | A1 3, A2 2 |

### F-005

PDF pages in the job folder: 1171. Drawing pages kept (no reports, no duplicate copies): 219 (vector 133, picture 30, text only 56).

| Kind | Pages | Vector / picture / text only | Scales seen | Paper |
|---|---|---|---|---|
| floor plan | 8 | 8 / 0 / 0 | 1:50, 1:100 | A1 6, A3 2 |
| roof plan | 3 | 2 / 0 / 1 | 1:50, 1:100 | A1 2, A3 1 |
| foundation plan | 1 | 1 / 0 / 0 | 1:50 | A1 1 |
| elevation | 11 | 11 / 0 / 0 | 1:50, 1:100, 1:200 | A1 7, A3 4 |
| section | 10 | 10 / 0 / 0 | 1:50, 1:100 | A1 9, A3 1 |
| site/location | 4 | 4 / 0 / 0 | 1:10, 1:50, 1:200 | A1 1, A2 3 |
| detail | 26 | 25 / 0 / 1 | 1:5, 1:10, 1:20 | A1 4, A3 22 |
| schedule | 87 | 4 / 30 / 53 | 1:5, 1:50 | A1 1, A3 83, A4 3 |
| services plan | 21 | 20 / 0 / 1 | 1:5, 1:10, 1:20, 1:25, 1:100, 1:500 | A1 9, A3 10, other 2 |
| interior plan | 17 | 17 / 0 / 0 | 1:20, 1:100 | A3 17 |
| interior elevation | 25 | 25 / 0 / 0 | 1:20, 1:50, 1:100 | A3 25 |
| existing survey | 6 | 6 / 0 / 0 | 1:100 | A0 1, A1 3, A3 2 |

### F-007

PDF pages in the job folder: 7. Drawing pages kept (no reports, no duplicate copies): 7 (vector 7, picture 0, text only 0).

| Kind | Pages | Vector / picture / text only | Scales seen | Paper |
|---|---|---|---|---|
| floor plan | 1 | 1 / 0 / 0 | 1:50 | A1 1 |
| roof plan | 1 | 1 / 0 / 0 | 1:50 | A1 1 |
| foundation plan | 1 | 1 / 0 / 0 | 1:50 | A1 1 |
| elevation | 1 | 1 / 0 / 0 | 1:50 | A1 1 |
| section | 2 | 2 / 0 / 0 | 1:10, 1:50 | A1 2 |
| services plan | 1 | 1 / 0 / 0 | 1:50 | A1 1 |

### F-008

PDF pages in the job folder: 40. Drawing pages kept (no reports, no duplicate copies): 38 (vector 27, picture 0, text only 11).

| Kind | Pages | Vector / picture / text only | Scales seen | Paper |
|---|---|---|---|---|
| floor plan | 6 | 6 / 0 / 0 | 1:50 | A1 6 |
| roof plan | 2 | 2 / 0 / 0 | 1:50 | A1 2 |
| elevation | 4 | 4 / 0 / 0 | 1:50, 1:100 | A1 3, A3 1 |
| section | 2 | 2 / 0 / 0 | 1:50 | A1 2 |
| site/location | 4 | 4 / 0 / 0 | 1:50, 1:100, 1:1250 | A1 3, A4 1 |
| detail | 5 | 5 / 0 / 0 | 1:10 | A1 5 |
| schedule | 15 | 4 / 0 / 11 | 1:50 | A3 15 |

### F-009

PDF pages in the job folder: 8. Drawing pages kept (no reports, no duplicate copies): 8 (vector 8, picture 0, text only 0).

| Kind | Pages | Vector / picture / text only | Scales seen | Paper |
|---|---|---|---|---|
| floor plan | 3 | 3 / 0 / 0 | 1:100 | A2 3 |
| roof plan | 1 | 1 / 0 / 0 | 1:100 | A2 1 |
| elevation | 2 | 2 / 0 / 0 | 1:100 | A1 2 |
| site/location | 2 | 2 / 0 / 0 | 1:200 | A1 2 |

### F-011

PDF pages in the job folder: 991. Drawing pages kept (no reports, no duplicate copies): 82 (vector 81, picture 0, text only 1).

| Kind | Pages | Vector / picture / text only | Scales seen | Paper |
|---|---|---|---|---|
| floor plan | 10 | 10 / 0 / 0 | 1:50, 1:100 | A1 6, A2 1, A3 3 |
| roof plan | 1 | 1 / 0 / 0 | 1:50 | A1 1 |
| foundation plan | 2 | 2 / 0 / 0 | 1:50 | A1 2 |
| elevation | 4 | 4 / 0 / 0 | 1:50, 1:100, 1:200 | A1 3, A2 1 |
| section | 3 | 3 / 0 / 0 | 1:25, 1:50, 1:100 | A1 3 |
| site/location | 10 | 10 / 0 / 0 | 1:100, 1:200, 1:500 | A0 2, A1 5, A2 2, A3 1 |
| detail | 6 | 6 / 0 / 0 | 1:10, 1:20, 1:25, 1:50 | A1 6 |
| schedule | 3 | 2 / 0 / 1 | none found by code | A1 2, A3 1 |
| services plan | 25 | 25 / 0 / 0 | 1:50, 1:100 | A1 23, A3 2 |
| interior plan | 18 | 18 / 0 / 0 | 1:20, 1:50, 1:100 | A1 18 |

### F-012

PDF pages in the job folder: 352. Drawing pages kept (no reports, no duplicate copies): 14 (vector 13, picture 0, text only 1).

| Kind | Pages | Vector / picture / text only | Scales seen | Paper |
|---|---|---|---|---|
| floor plan | 4 | 4 / 0 / 0 | 1:50, 1:100 | A1 4 |
| roof plan | 1 | 1 / 0 / 0 | 1:50 | A1 1 |
| elevation | 1 | 1 / 0 / 0 | 1:100 | A1 1 |
| section | 2 | 2 / 0 / 0 | 1:50 | A1 2 |
| site/location | 1 | 1 / 0 / 0 | 1:100, 1:200 | A1 1 |
| detail | 1 | 1 / 0 / 0 | 1:10, 1:20, 1:50 | A1 1 |
| schedule | 1 | 0 / 0 / 1 | none found by code | A1 1 |
| services plan | 3 | 3 / 0 / 0 | 1:50 | A1 3 |

### F-013

PDF pages in the job folder: 756. Drawing pages kept (no reports, no duplicate copies): 63 (vector 44, picture 15, text only 4).

| Kind | Pages | Vector / picture / text only | Scales seen | Paper |
|---|---|---|---|---|
| floor plan | 17 | 13 / 4 / 0 | 1:100 | A1 12, A3 5 |
| roof plan | 1 | 1 / 0 / 0 | none found by code | A1 1 |
| foundation plan | 1 | 1 / 0 / 0 | none found by code | A1 1 |
| elevation | 7 | 7 / 0 / 0 | none found by code | A1 6, A3 1 |
| section | 5 | 5 / 0 / 0 | none found by code | A1 5 |
| site/location | 9 | 9 / 0 / 0 | 1:20, 1:100, 1:200 | A0 1, A1 1, A3 7 |
| detail | 14 | 3 / 11 / 0 | 1:50 | A2 1, A3 12, other 1 |
| schedule | 4 | 0 / 0 / 4 | none found by code | A4 4 |
| services plan | 5 | 5 / 0 / 0 | 1:200 | A1 4, A2 1 |

## Limits

- Kinds come from file names fixed by my reading; a few sheets hold two kinds (F-009 elevations and a section;
  F-002 floor plans and the roof plan; F-007 two floor plans and two schedules). Counts are pages, not drawings.
- Style was read on one proposed ground floor plan per job, not on elevations, sections or every sheet.
- F-005, F-011 and F-013 hold many more drawings than a small firm's usual set (services, interiors, landscape);
  their counts are high for that reason, not because those kinds are common.
- No NRM section: a survey of drawings, not measuring.
