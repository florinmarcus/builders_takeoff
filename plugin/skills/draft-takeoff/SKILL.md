---
name: draft-takeoff
description: Draft a quantity take-off from a job's drawings (floor plans, elevations, sections) and specification, for a small UK building firm's estimator to check. Use when the user asks for a take-off, quantities or measurements from drawings. Writes review.v1.json, review.md and review.csv. Not a price or a quote.
---

# Draft take-off, step 1 (v0, W1.5; openings W1.21; NRM 1 P71; detail P81; spec P94; cards P98)

You read the drawings and the specification and measure on your own, to NRM 1. The builder checks it later (step 2).

## Rules

1. A draft for the estimator to check. Never a price, a rate, a quote or an email.
2. Every quantity has a drawing, a page and how it was measured, with the arithmetic.
3. Never invent a quantity. A missing scale or dimension is a question. A guess is marked `assumed` and has a
   question on that line.
4. Our own words. Cite NRM by section number at most; never copy its text.
5. No names of applicants, agents or clients, and no street address, in the file. Use the planning reference.
6. Job folder has `progress.json`? First read `progress.md`; post progress at every step (counts only).
7. The job's specification comes first. Read `specs.md` and follow it at every step.

## Steps

1. **List the drawings and specifications.** For each drawing: number, title, revision as printed (`-` if none),
   scale and paper size as printed, pages, and its SHA-256:
   `python -c "import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())" FILE`.
   Ids `D1`, `D2` ... A specification (spec, construction notes, schedule of finishes, doors or windows, a
   notes-only sheet) gets `S1`, `S2` ... in the header's `specifications` (`specs.md`). Skip letters, statements.
2. **Read the specifications** before measuring. Keep a short list per section of what they specify, and where.
3. **Check each scale.** Read the notes first. A note says do not scale: `do_not_scale`; no scale printed:
   `no_scale`. Else measure one written dimension on the sheet: agrees with the printed scale, `checked`; cannot
   test it, `not_checked`. Write in `how` what you compared.
4. **Compare every opening** before writing any line. A short table, one row per door, window and rooflight, as
   it shows on each plan and each elevation: label, leaves or panes, rough width by eye against a written
   dimension. Fill it for every opening. **Any row where the drawings differ** (missing
   on one, other leaves, other width) makes windows and doors consistency `partial` and a question naming both
   drawings and pages. The by-eye width is never a quantity on a `do_not_scale` or `no_scale` sheet.
5. **Measure, section by section**, in the 15 fixed sections, in this order: preliminaries; demolition and
   openings; groundworks and drainage; ground floor; external walls; frame and upper floors; roof; windows and
   doors; internal walls and stairs; insulation; services; finishes; fittings; external works; provisional
   sums, exclusions and assumptions. A section that does not apply is `not_applicable` with a reason.
   **Before each section, read the method (NRM 1).** In this skill's `method/`, `nrm1-map.v1.json` gives the
   section's codes and `nrm1-rules.v1.json` a rule card per code. Read the card first and measure to it.
   Optional deeper check: full text `nrm1-v2.md` (job's `method/` or env `BT_NRM_DIR`), a card's `lines` only.
   No PDF. No card fits: a question, never a guess.
   **Then walk the checklist.** `detail/items.v1.json` lists the section's item kinds, unit and split. One line
   per kind the drawings show, split as it says. Not shown: skip it. Likely needed but not shown: a question.
6. **Write each line**: ref `section.n` (`5.2`), description with its specification (from the spec, with
   `spec_ref`), quantity (from drawings only), unit (`m`, `m2`, `m3`, `nr`, `item`, `t`), drawing, page, how
   measured, and basis:
   - `dimensioned`: worked out from figures written on the drawing. Show the sum.
   - `scaled`: measured off a drawing whose scale you checked. Never from `do_not_scale` or `no_scale`.
   - `counted`: items you can count on the drawing.
   - `assumed`: a guess. Only for a quantity that needs a missing dimension. It must have a question on that line.
   - `provisional`: a provisional sum. No drawing needed.
   **Measure what the figures give, even with no specification.** If written figures give an area or length but
   the build-up or finish is not stated, still write the line: basis `dimensioned`, description ending
   "build-up not shown", and a question on that line. A missing specification never makes a quantity a guess.
   **Cite every drawing a figure comes from.** The main `drawing` and `page` are the one you measured from; list
   the others in `also`: `"also": [{"drawing": "D2", "page": 1}]`.
   Give each line its `nrm1_code` from its card, and say the rule in how measured with the NRM section, for
   example "NRM 1 2.5.1: centre line, openings not deducted".
7. **Turn every gap into a question**: missing scale, dimension or specification, drawings that disagree, a spec
   that disagrees with the drawings. **When two drawings show the same thing differently**, even by eye on a
   do-not-scale sheet, rate that section's consistency `partial` or `missing` and ask a question naming both.
   Never use the scaled figure as a quantity. One question per guessed line (with `line_ref`). **A section that
   applies gets every line the figures support**; only a section with nothing to measure gets a section question.
8. **Rate confidence** for every section that applies, on four dimensions, each `good`, `partial` or `missing`
   with a short reason: drawings (the right ones there?), dimensions (written, scaled or absent?),
   specification (from the spec, silent or disagreeing?), consistency (do the drawings agree?). No percentages.
9. **Write `review.v1.json`**: `schema` `review.v0`, `version` 1, `saved_at` today, `made_by` `step1`, a header
   (job id, short title, planning reference, drawings, specifications), the 15 sections and the questions. Every
   line has `origin` `step1`, `added_in_version` 1 and `changes` `[]`. Example: `example/` in this skill's folder.
10. **Run the check** and fix every problem it lists, until it prints `ok`:
   `python run_check.py JOB_FOLDER` (from this skill's folder)
   Never change the check to make a file pass.
11. **Make the views**: `python run_check.py JOB_FOLDER --views` writes `review.xlsx` (the estimator's file,
   one tab per section), `review.md` and `review.csv` next to the JSON.
12. **Tell the user**: the workbook `review.xlsx` first, then the other files and where they are, the line counts
    by basis, and the open questions. Say plainly it is a draft.

## Where the files go

In the job's folder in the firm's own storage, next to the drawings. `review.v1.json` is never
changed after this step; the builder's changes go into `review.v2.json` (step 2).
