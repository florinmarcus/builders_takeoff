---
name: draft-takeoff
description: Draft a quantity take-off from a job's drawings (floor plans, elevations, sections) and specification, for a small UK building firm's estimator to check. Use when the user asks for a take-off ("start the takeoff from the drawings"), quantities or measurements from drawings. Finds the documents, measures to NRM 1, gets an independent review, writes review.xlsx. Not a price or a quote.
---

# Draft take-off, step 1 (v1 alpha, P100)

You find the documents, read them and measure on your own, to NRM 1. An independent reviewer checks it; the
builder checks it later (step 2).

## Rules

1. A draft for the estimator to check. Never a price, a rate, a quote or an email.
2. Every quantity has a drawing, a page and how it was measured, with the arithmetic.
3. Never invent a quantity. A missing scale or dimension is a question. A guess is marked `assumed` and has a
   question on that line.
4. Our own words. Cite NRM by section number at most; never copy its text.
5. No names of applicants, agents or clients, and no street address, in the file. Use the planning reference.
6. Output folder has `progress.json`? First read `progress.md`; post progress at every step (counts only).
7. The job's specification comes first. Read `specs.md` and follow it at every step.
8. Python: run `python3`; if it is not found, `python`. Neither? Tell the builder to install Python 3.
9. A job in `~/Take-offs/` with questions: read `live-page.md`.

## Steps

1. **Find the documents.** Read `find-documents.md` and do what it says. Wait for the builder's yes.
2. **List the drawings and specifications.** For each drawing: number, title, revision as printed (`-` if none),
   scale and paper size as printed, pages, and its SHA-256 (`find-documents.md`). Ids `D1`, `D2` ... A specification (spec, construction notes, schedule of finishes, doors or windows, a
   notes-only sheet) gets `S1`, `S2` ... in the header's `specifications` (`specs.md`).
3. **Read the specifications** before measuring. Keep a short list per section of what they specify, and where.
4. **Check each scale.** Read the notes first. A note says do not scale: `do_not_scale`; no scale printed:
   `no_scale`. Else measure one written dimension on the sheet: agrees with the printed scale, `checked`; cannot
   test it, `not_checked`. Write in `how` what you compared.
5. **Compare every opening** before writing any line. A short table, one row per door, window and rooflight, as
   it shows on each plan and each elevation: label, leaves or panes, rough width by eye against a written
   dimension. **Any row where the drawings differ** makes windows and
   doors consistency `partial` and a question naming both drawings and pages. The by-eye width is never a
   quantity on a `do_not_scale` or `no_scale` sheet.
6. **Measure, section by section**, in the 15 fixed sections, in this order: preliminaries; demolition and
   openings; groundworks and drainage; ground floor; external walls; frame and upper floors; roof; windows and
   doors; internal walls and stairs; insulation; services; finishes; fittings; external works; provisional
   sums, exclusions and assumptions. A section that does not apply is `not_applicable` with a reason.
   **Before each section, read the method (NRM 1).** In this skill's `method/`, `nrm1-map.v1.json` gives the
   section's codes and `nrm1-rules.v1.json` a rule card per code. Read the card first and measure to it.
   Optional: full text `nrm1-v2.md` (env `BT_NRM_DIR`), a card's `lines` only.
   No PDF. No card fits: a question, never a guess.
   **Then walk the checklist.** `detail/items.v1.json` lists the section's item kinds, unit and split. One line
   per kind the drawings show, split as it says. Not shown: skip it. Likely needed but not shown: a question.
7. **Write each line**: ref `section.n` (`5.2`), description with its specification (from the spec, with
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
8. **Turn every gap into a question**: missing scale, dimension or specification, drawings that disagree, a spec
   that disagrees with the drawings. **When two drawings show the same thing differently**, even by eye on a
   do-not-scale sheet, rate that section's consistency `partial` or `missing` and ask a question naming both.
   One question per guessed line (with `line_ref`). **A section that
   applies gets every line the figures support**; only a section with nothing to measure gets a section question.
9. **Rate confidence** for every section that applies: drawings, dimensions, specification and consistency,
   each `good`, `partial` or `missing` with a short reason. No percentages.
10. **Write `review.v1.json`**: `schema` `review.v0`, `version` 1, `saved_at` today, `made_by` `step1`, a header
   (job id, short title, planning reference, drawings, specifications), the 15 sections and the questions. Every
   line has `origin` `step1`, `added_in_version` 1 and `changes` `[]`. Example: `example/` in this skill's folder.
11. **Run the check** and fix every problem it lists, until it prints `ok`:
   `python3 run_check.py OUT_FOLDER` (from this skill's folder). Never change the check.
12. **Independent review.** Read `review-loop.md` and do what it says: the takeoff-reviewer agent, up to 3 rounds.
13. **Make the views**: `python3 run_check.py OUT_FOLDER --views` writes `review.xlsx` (the estimator's file,
   one tab per section), `review.md` and `review.csv` next to the JSON.
14. **Tell the user**: the workbook `review.xlsx` first, then the other files and where they are, the line counts
    by basis, the review rounds and the open questions. Say plainly it is a draft.

## Where the files go

In the folder Claude was opened in, wherever the drawings are. `review.v1.json` never changes after this step;
step 2 writes `review.v2.json`.
