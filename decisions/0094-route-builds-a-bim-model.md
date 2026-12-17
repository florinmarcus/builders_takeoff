# 0094. The route builds a BIM model, saved as an IFC file

Date: 2026-12-16. Status: **proposed** (Florin's direction, 16 Dec 2026; manager's brief W1.151). Florin, 16 Dec, on
the test plan: the generated-drawing test is the main measure; the real-PDF test scores only a list of elements that
the BIM model and the drawings agree on, fixed before any score ("Okay, fine. Go for it."). Florin, 17 Dec (brief
W1.158): code first at every level, a top-down flow, an always-valid BIM model (decisions 1, 5, 8, 9). Research and fail-early checks only;
nothing built. Touches ADR 0090 (parts in SQLite) and
ADR 0091 (pieces), both removed by [ADR 0095](0095-clean-slate-for-the-bim-model-route.md) (in git history, b46baac^). Evidence: S3 `takeoff/bt-cloud/ifc-target/` (PROGRESS.md, B1.md,
B3.md, B4.md, partA.md, scripts/), and W1.145 `ifc-check/`, W1.146 `room-shapes/`.

```mermaid
flowchart TB
    pdf["PDF drawings of one job"] --> job["1. Job<br/>code reads the title blocks;<br/>the AI only for unclear or picture pages"]
    job --> page["2. Page<br/>code finds the drawing boxes<br/>and their scales"]
    page --> drawing["3. Drawing<br/>code pulls candidate shapes, each with an id;<br/>the AI labels them, one crop at a time"]
    drawing --> add["4. BIM model<br/>code measures each labelled candidate<br/>and adds it through a checked API"]
    add --> check{"every add checked<br/>plain code"}
    check -- "refused, with a reason" --> drawing
    check -- "accepted" --> bim[("BIM model, always valid<br/>saved as an IFC file")]
    bim --> qty["quantities<br/>plain code under our<br/>NRM-based measuring rules"]
    qty --> rules["layer on top<br/>NRM rule per line, implied items,<br/>line words, questions"]
    rules --> draft["draft take-off"]
    draft -. "optional" .-> review["the AI as reviewer<br/>reads the draft and the drawings,<br/>raises questions, changes no number"]
    bim -. "page, mark, crop<br/>per element" .-> db[("SQLite evidence<br/>ADR 0090")]
```

Words (Florin, 16 Dec; [domain model](../architecture/design/domain-model.md) glossary): **BIM model** = the thing
we build, objects that know what they are; **IFC file** = only the file format it is saved in; **CAD drawing (DWG)**
= lines and layers, no objects; **the AI** = Claude reading drawings (never "model" alone). The checks below were
written before this rule and keep their wording.

## Fail-early checks: pass marks (written before any run, commit 32155cd)

| Check | What runs | Pass mark | Stop rule |
|---|---|---|---|
| B1 | IfcOpenShell cuts B-004 storeys 00 and 03 to SVG plans | each SVG has wall, door and window geometry and space names | fail: the full-circle loop needs another exporter; stop and report |
| B2 | find public IFC houses with an open licence | at least 3, each with storeys, spaces, walls, openings (counts listed) | fewer than 3: stage 1 of the full-circle test has too few inputs; say so |
| B3 | plain code computes B-004 storey 00 quantities from the IFC: wall length and area, room areas, door and window counts | each within 1% of the IFC's own quantity sets, where present | fail: stop and report |
| B4 | W1.146 room-shapes code run twice on the same B-004 page | identical output (hash) | not identical: plain code has noise too; name the cause |
| B5 | list what a take-off needs that an IFC does not hold | a table by kind, NRM section numbers only | none |

## Results (16 Dec)

| Check | Result | Numbers |
|---|---|---|
| B1 | **pass** | IfcConvert 0.8.4, cut at storey + 1.2 m. 00: spaces 44/44 (names 44/44), walls 340/370, doors 42/42, windows 9/18. 03: spaces 51/51 (names 51/51), walls 335/342, doors 47/47, windows 19/19. Misses: windows with sills 0.77-3.09 m and walls that start above or stop below the cut. Same SVG hash twice (public Duplex). |
| B2 | **pass** | Duplex Apartment (buildingSMART, CC BY 4.0): 4 storeys, 21 spaces, 57 walls, 50 openings. xBIM SampleHouse4 (CDDL): 2, 4, 5, 7. xBIM House (CDDL): 3, 13, 46, 45. Not counted: FZK-Haus (in the IfcOpenShell repo, no licence of its own), Molio (no licence found), bSI Simple-Scene (no openings). |
| B3 | **fail as written** (stopped and reported) | The quantity sets stored in an IFC file are one tool's rule, not a neutral key. FZK-Haus wall length: axis rule 0/13, joined-centreline rule 13/13 exact. Room area: footprint = GrossFloorArea 7/7 exact; NetFloorArea 1/7 (a national rule: 3% off for finishes, low headroom cut, 107.2 vs 74.5 m2). xBIM House stores room areas x1e6 (unit bug in the file). B-004 stores quantities on slabs only, none on walls or spaces. Code is exact when it applies a named rule. **Dropped as a research gate** (Florin, 16 Dec): stored quantity sets are no usable key; BIM model to quantities is plain code from geometry under our NRM-based rules, covered by ordinary unit tests when built. |
| B4 | **pass** | P001 and P003, run 1 = run 2: 12/12 files byte-identical; equal to W1.146's stored outputs from another session 4/4. Rooms 43, 50; walls found 339.4 m, 341.6 m. Plain-code geometry has no run-to-run noise; today's noise (up to 50%) is in the model steps. |
| B5 | done | Table below. |

## Context

- **Noise.** Two runs on the same inputs give different answers (F-012 flashing 89 m vs 55 m, answer 98 m). The AI
  joins loose facts in its head, differently each time (ADR 0091).
- **A homemade house model.** Today's house is our own JSON shape. No other tool reads it or checks it, and no
  standard says what a wall, a room or an opening in a wall is.
- **What W1.145 and W1.146 showed on B-004.** From labels and schedules the scan gets rooms 94/94, doors 80/89 paired,
  windows 30/35. From PDF vector lines, plain code gets room shapes (area within 10%: 74/93) and walls as the gaps
  between rooms (internal walls 98-99% within 300 mm; openings in the right wall 107/109).
- **IFC** (ISO 16739) is the open file format for BIM models. IfcOpenShell (LGPL-3.0, a library we call, not copy)
  reads it, writes it, measures it and draws it.

## Decision (proposed)

1. **The route's target is a BIM model** per job run, built from the PDFs and saved as an IFC file. The AI (Claude
   reading drawings) only says what each thing is, its type and where it is (a mark, a tag, a page position), and
   only where code cannot (decision 8). Plain code builds the geometry from the PDF vectors where it can (W1.146),
   and computes every quantity from the BIM model.
2. **Pieces are BIM objects, saved as IFC entities** (ADR 0091). Space = `IfcSpace`. Elements = `IfcWall`, `IfcDoor`, `IfcWindow`, `IfcSlab`,
   `IfcRoof`, `IfcStair`, `IfcCovering`, `IfcBuildingElementProxy` for the rest. Links: storey and building by
   `IfcRelAggregates`; contains by `IfcRelContainedInSpatialStructure`; bounds by `IfcRelSpaceBoundary`; fills by
   `IfcRelVoidsElement` (wall to opening) plus `IfcRelFillsElement` (opening to door or window). Types by
   `IfcRelDefinesByType`; build-ups by `IfcMaterialLayerSet`.
3. **SQLite keeps the evidence** (ADR 0090). Each BIM object's `GlobalId` has rows for its sources: page, mark,
   crop, the printed text, how it was measured. The BIM model holds the building; SQLite holds why we believe it. The
   estimator sees both. `.ifc` files hold firm data: never in git, like `.sqlite`.
4. **Quantities are ours, not the IFC file's.** Code measures from geometry under a named rule per quantity (B3: the
   quantity sets stored in an IFC file differ by tool and country). Each rule is our wording, citing an NRM 1 section number.
5. **The BIM model is always valid** (Florin, 17 Dec). Code adds every object through one API, and every add is
   checked; an add that fails is refused with a reason, and the BIM model stays as it was. IFC itself guards none of
   this: an IFC file can hold a door in no wall or a room that does not close. Our BIM model must. Plain code, one
   validator per state (ADR 0067). Examples:
   - a door or window sits in one wall and is narrower than that wall;
   - wall ends join: every wall end meets another wall or is marked free;
   - rooms close: every space outline is a closed polygon, no overlaps between spaces, and its area matches the area
     printed on the drawing, where one is printed;
   - a storey's room areas sum to its floor area, within a set tolerance;
   - storey heights agree (elevation steps, wall heights, stair rise);
   - counts match the schedules and legends (doors, windows, sanitary, lights; ADR 0087).
   A refusal is not a dead end: its reason goes back to the drawing step (a candidate to look at again) or becomes a
   question for the estimator (rule 4). Tolerances are set in the validator's own design doc, before it is built.
6. **The full-circle test** (Florin, 16 Dec):
   - **Stage 1, the main measure: generated drawings.** BIM model (IFC file) → SVG plans (IfcConvert) → our reader → our BIM model →
     compare object by object with the source BIM model, plus an overlay picture. No revision gap, so every miss is the
     reader's. Inputs: the public houses of B2 and the B-004 BIM model's own plans. Plans need cuts at about 0.6, 1.2 and
     2.0 m (B1: one cut misses high windows and low walls), else those count as our misses.
   - **Stage 2: real PDFs, on an agreed list only.** B-004's BIM model is about 7 months newer than its PDFs. Before any
     score, plain code pairs the BIM model and the drawings and a list is frozen (hash, date): storey 03 only (rooms, doors and
     windows matched both ways in W1.145); storey 00 is out (8 doors and 3 windows do not pair: an office fit-out
     after the drawings). Only listed elements are scored; the rest is logged "not scored: revision gap", never our
     miss. The list is not changed after results are seen. New jobs: ask the firm for the BIM model (IFC file) saved
     on the same day as the PDFs.
7. **Fail early: the working rule for every step on this route** (Florin, 16 Dec). Work is cut into small steps.
   Each step has its pass mark written before it runs, and reports within about one hour. On the first fail the
   worker stops and reports; it does not carry on for hours. Nobody finds out after 6 to 8 hours that a step brought
   nothing. (This replaces a set of kill dates and percentages an earlier draft proposed; Florin did not ask for them.)

8. **Code first at every level** (Florin, 17 Dec): job, page, drawing, BIM model. The AI is the fallback.
   - **Code measures:** geometry, scale, lengths, joins, registration (placing one drawing on another), sums, checks.
   - **The AI understands:** what a thing is (a wall or a lining, a door or a window, a stair), legends, notes, tags,
     odd joins.
   - **Hand-off:** code proposes candidates, each with an id; the AI labels them by id; code measures and checks.
     The AI never makes a number: a quantity always comes from code (rule 4: every quantity has a source).
   - **Switch rule:** when a code rule needs a third special case, that judgement goes to the AI instead. Two special
     cases stay in code.
9. **Top-down flow** (Florin, 17 Dec; diagram above). Each level hands the next a smaller, surer input:
   - **Job:** code reads each page's title block (drawing number, title, scale, revision). The AI only for a page
     whose title block code cannot read, or a picture page.
   - **Page:** code finds the drawing boxes on the page (a plan, a section, an elevation) and each one's scale.
   - **Drawing:** code pulls candidate shapes from the vectors, each with an id; the AI labels them, one crop at a
     time.
   - **BIM model:** code measures each labelled candidate and adds it through the checked API (decision 5).
   - **Review:** an optional AI reviewer at the end reads the draft against the drawings and raises questions. It
     changes no number.
   Picture PDFs (scans, pages with no vectors) need their own way to find candidates: on F-008, 13 of 40 pages are
   pictures. Not decided here; parking lot P219.

## The layer on top (B5): what a take-off needs that a BIM model does not hold

Counted on dictionary v2 (1,007 nodes), implied rows v2 (18) and the 60 rule cards. Section numbers only.

| Kind | Why the BIM model lacks it | Size | Where it lives |
|---|---|---|---|
| Measuring rules: what a number means | a BIM model holds shapes; a "quantity" depends on the rule (joins, deductions, girths, net vs gross). B3 | 60 rule cards, every measured node | our rule cards (NRM 1 by section, e.g. 2.5, 2.7, 3.1-3.3); code applies them |
| Implied items (ADR 0079 IMPLIED) | nothing modelled: footings under drawn walls, trenches for buried pipes, window boards, build-ups over a slab | 18 rows (1.1.1, 1.1.3, 2.2.1, 2.6, 3.1, 3.3, 5.1, 5.4, 5.6, 5.9, 8.4.2, 8.7.1) | `implies.v2.json`, added after the IFC |
| Sums with no geometry | demolition, surveys, testing, builder's work, minor works | 218 nodes in `item` | inventory entries, not BIM objects |
| Extra-over items | a pricing idea, not a building part | 36 nodes | rule layer |
| Layers and finishes per face | a BIM model can hold a layer set, but not per room face or per line | 126 nodes not `whole` | BIM model layers where the drawing gives them; the rest by rule |
| Existing vs new, demolition, alterations | the IFC file format has no core "existing" flag; a phase property at best | 43 nodes in groups 0 and 7 | property on the element plus a rule |
| External works and drainage | house models rarely hold site, paths, drains | 169 nodes in group 8 | site pieces, mostly from drawings and rules |
| Services as symbols | a BIM model can hold terminals, but plans show symbols and legends | 303 nodes in group 5 | counts from legends and symbols (ADR 0087) |
| Line words | the take-off line's text is ours (node `what`); the BIM model's names are the designer's | every line | draft stage |
| Questions | rule 4: a missing scale or size is a question, never a guess; a BIM model has no "unknown" | per job | SQLite question rows, linked to the element |
| Sources | page, mark, crop per number | every number | SQLite (ADR 0090) |

## Part A: what we can borrow (desk read, 16 Dec; full notes partA.md on S3)

- No open project reads walls and rooms from vector PDFs; all rasterise first. Our W1.146 code already does better
  on Revit PDFs.
- **Borrow:** IfcOpenShell (LGPL) for quantities and for drawing our BIM model back over the PDF; the idea of scale from
  printed dimensions with tick marks, rewritten clean (seen in bidwright, AGPL: idea only); "the AI names, code
  measures" (OpenConstructionERP, AGPL: idea only); the nearest-wall rule for openings (OpenBIM-FloorPlan-AI, MIT).
- **Licence traps:** weights trained on CubiCasa5K are non-commercial (Floor-Plan-Detection, OpenBIM-FloorPlan-AI);
  OpenConstructionERP's Revit reader is a closed, non-commercial program it downloads; bidwright and
  OpenConstructionERP are AGPL. PyMuPDF, which we use in 18 files, is AGPL or paid: taken to Florin by the manager.

## Consequences

- Run 1 vs run 2 compares object by object on the BIM model (`GlobalId` from natural keys: mark, room number).
- Any IFC viewer shows our BIM model; the estimator can open the IFC file.
- The house JSON becomes an export from the BIM model; the house API (`takeoff.quantities`) is unchanged.
- New: an IFC file writer, the checked add API with its validator (decision 5), the measuring-rule code, the
  full-circle test harness. Dependency: IfcOpenShell.
- Risk: the reader still has to find walls on drawings without poche (PDFs printed from CAD drawings, scans); W1.146 tested one
  drawing style only.
- Risk: a big BIM model of a small house. Kept small: only the entities above, no MEP systems, no structural analysis.

## Before accepting

1. Stage 1 harness on one public house, two runs, before any reader work: one small step, its pass mark written
   first, reported within about an hour (decision 7).
