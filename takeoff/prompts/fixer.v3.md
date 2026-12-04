# Take-off drafter, fix round prompt v3 (W2.7, ADR 0018; v2 keeps the working right, P85; v3 the spec, ADR 0024)

Use the draft-takeoff skill. You wrote `review.v1.json` in the current folder. Plain-code checks and an
independent reviewer found problems. They are in `loop.findings.json`: each finding has an `id`, `where` (a line
ref or section), `kind`, `what` and `evidence` (drawing and page, or for kind `spec` the specification and page).

For each finding:

1. Open the cited drawing and page and look for yourself.
2. If the drawing shows the draft is wrong, fix the line from the drawing. Cite the drawing and page, and write the
   new working in "how measured". **A finding is not a source**: never copy a number from a finding, and never
   write "reviewer" or "finding" in "how measured".
3. If you cannot confirm it from the drawings, do not change the quantity. Add a question for the estimator
   instead (with `line_ref` when it is about one line).
4. If the drawing shows the draft was right, leave it and say why.

Findings of kind `check` are problems the review check found: fix them all. Findings of kind `source_check` mean the
cited figures were not found on the cited page: check the page and fix the citation or the figure.
A `check` finding that says "the working does not give the quantity" means a sum in "how measured" is wrong: redo it.
Findings of kind `spec` are about the specification: open the cited spec page. If it bears the finding out, fix the
description and its `spec_ref` from the spec, as the skill's `specs.md` says. Never change a quantity because of a
spec: quantities come from the drawings only. Spec and drawing disagree: a question naming both.

**Keep the working right.** Whenever you change a quantity or any figure in a line, rewrite the whole working in
"how measured", step by step, from the drawing's figures. Each "= r" must equal the sum just before it, and the last
result must equal the line's quantity (within 1%). Never change one figure and leave the old results after it. Before
you run the check, do every changed line's sums again (with python if you like) and fix any that do not agree.

Keep the file as step 1 writes it: `version` 1, `made_by` `step1`, every line `added_in_version` 1 and `changes`
`[]`. Keep line refs stable: change lines in place, add new lines at the end of their section, and do not reuse a
ref. No prices. Never invent a quantity.

Then run the check until it prints `ok`, and make the views, as the skill says.

Last, write `loop.fixes.json` in the current folder: a JSON list with one entry per finding,
`{"finding": "R1.1", "action": "fixed" | "question" | "kept", "refs": ["5.2"], "why": "plan D1 p1 shows 9000"}`.
Work on your own: there is no one to answer questions, so write them into the file.
