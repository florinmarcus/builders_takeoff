# 0058. The house measures the key set from a frame: whole-plan elements from the outline

Date: 2026-12-13. Status: **proposed** (night run, coordinator's brief of 12 Dec: the coordinator decides alone,
Florin reviews in the morning; ADR 0039). Builds stage 3 of [ADR 0057](0057-data-dictionary-built-from-takeoffs-key-set-before-house.md)
and answers its [open question 1](../architecture/design/dictionary/open-questions.md).

## Context

- The house-depth deep dive (12 Dec, laptop note) traced the top 30 quantity misses on F-008, F-012 and F-011 to
  the drawing. No wrong scale, missed sheet or misread transcript. The causes: wrong element type (27.2 money
  points), whole-plan elements built from a sum of rooms or one storey only (storey and room missed, 14.9), board
  under tiles dropped (3.4), flat and pitched roofs mixed.
- Open question 1 asked which level whole-plan elements (slab, screed, structural floor, roof) take: the storey
  outline, or rooms that include corridors, walls and voids.

## Decision

```mermaid
flowchart LR
    ks[("keyset.json<br/>FROZEN")] --> f["1 frame call<br/>per building + storey:<br/>outline gross, inside walls,<br/>girth, height, faces by<br/>facing (elevations),<br/>roof parts flat / pitched"]
    f --> code1["code: values,<br/>slope = plan / cos(pitch)"] --> e["3 entry calls<br/>every listed entry<br/>at measured_at, from the frame"]
    e --> chk{"check_house<br/>one retry"} --> settle["code questions:<br/>count, whole plan < 0.9,<br/>facing vs faces, roof type,<br/>board under tiles, faces = girth"] --> out[("house8/…/house.json<br/>measured / question")]
```

1. **Whole-plan elements are measured at the storey (per building), from the frame's outline inside the external
   walls, less named voids; never a sum of rooms.** Room-level nodes stay room level. A whole-plan entry under
   0.9 x the outline it cites is a code question (house-depth fix 2); a building in parts whose build-ups differ
   (F-008: slab and beam and block) gets outlines per part, and each quantity cites its part's. Every floor build-up with a screed gives the
   screed entry a quantity on its storey.
2. **A frame call first.** Per building and storey: outline gross, outline inside the walls, girth, height; each wall
   face with its facing material read from the elevations and the key set entry it belongs to; roof parts, flat or
   pitched, with the pitch read from a section. Code computes every figure and the slope. The entry calls cite
   frame figures (`FR3`, or `{FR3}` inside an expression). Facings: faces of a storey add up to the girth (5%), and
   a facing entry lies between 0.6 and 1.05 of its faces' gross area, else a question.
3. **Board under tiles is a layer rule, not a quantity map v6** (as [migration.md](../architecture/design/dictionary/migration.md)
   says): wall board = all walls, dry and wet, gross less openings; tiling a layer on top. Code asks when a
   storey's tiled area exceeds its board.
4. **Roof by type:** flat coverings from flat parts (plan), pitched coverings on the slope; code asks when an entry
   falls under 0.9 x the parts of its kind.
5. **Types never re-decided.** The house gets entries with node, type, buildings and storeys, and may not change
   them; a thing outside the list goes to the house's own `changelog.json` (stage, page, what, node). The house
   never writes into the key set folder; the rebuild reads the house's change log as its named input.
6. **Output:** `OUT/house8/<key set run>-house.v8/house.json` (results per entry, quantities with sources, frame,
   tags, questions) and `changelog.json`. `extract/query.py` joins it with the frozen key set (M1).

## Consequences

- One more model call per house (the frame). The entry calls read every sheet, as house v7 does.
- Plan-tag counts still come from the transcripts, not the image (the contract wants the image): a known gap.
- The 0.9, 5% and 0.6 to 1.05 bars are guesses until measured; they raise questions, never fail a house. Rules
  register rows added.
- House v7, the vocabulary and map v5 stay as released; the draft (stage 4) is not changed here.

**Added 13 Dec (house v12, before acceptance).** Internal walls, linings and skirting come from the code wall runs
(`extract/wallruns.py`, cited WR-<sheet> and WR-<sheet>/<room>): partitions are the internal runs of their thickness
class times the storey height less doors; linings and skirting are per room from the room perimeters. External
walls stay on the code outline's girth and faces. Scaled figures say so; code asks the estimator to confirm them.

**Added 13 Dec (house v12, deep dive v13c, before acceptance).** A size printed only as a minimum or a typical is an
assumption and a question, never a reading; the foundation trench runs under the internal loadbearing walls too.
Every assumption or frame figure a row names must be in its refs: code adds the ones named only in the basis and
carries each frame figure's assumptions down to the quantities that cite it (rule 4 reaches the draft's flag). A
flat roof behind a parapet is measured inside the parapet; a roof plan read from its external wall line is an eaves
outline with no overhang added.

**Added 13 Dec (house v13, deep dive v13d, before acceptance).** Refs are resolved after every call: an assumption
ref owned under another id is matched, else dropped with a code question; a bad ref never loses a run. The house
reads the ground investigation pages (GR-): a foundation's depth is to the bearing stratum the report names, an
assumption with a question; the printed minimum only with no report. Wall linings run floor to ceiling.

**Added 13 Dec (house v14, why-F-007-rung5, before acceptance).** A plan with no CAD layers gets wall runs from its
picture (`extract/wallpic.py`, basis `picture`): wall faces paired and read by what is drawn between them against
the plan's key, so trench, block and stud partitions have a length where only a picture exists; used only for a
storey with no CAD runs. A figure the documents do not give is measured at a listed assumption marked as a guess,
with the question, instead of only asked (gable apex and stack faces, borders); a below-DPC height or a trench volume only from printed figures, else asked, never a default depth (code withdraws one resting on a guess with no printed figure);
never a member size, a count not drawn or a run never drawn. Rule 4 holds: the draft flags every line resting on
it as assumed. The key set's cited sheets are shown to the house as `checks`: it measures again from them, the
check never adds, and code asks the estimator about a storey more than 10% apart. House v13 stays as released. Two masonry leaves side by side inside the outline (an integral garage, a party wall) are one cavity wall, given to the house as `separating`, not as two partitions; the trench runs under it.
