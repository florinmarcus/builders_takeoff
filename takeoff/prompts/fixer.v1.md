# Take-off drafter, fix round prompt v1 (W2.7, ADR 0018)

Use the draft-takeoff skill. You wrote `review.v1.json` in the current folder. Plain-code checks and an
independent reviewer found problems. They are in `loop.findings.json`: each finding has an `id`, `where` (a line
ref or section), `kind`, `what` and `evidence` (drawing and page).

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

Keep the file as step 1 writes it: `version` 1, `made_by` `step1`, every line `added_in_version` 1 and `changes`
`[]`. Keep line refs stable: change lines in place, add new lines at the end of their section, and do not reuse a
ref. No prices. Never invent a quantity.

Then run the check until it prints `ok`, and make the views, as the skill says.

Last, write `loop.fixes.json` in the current folder: a JSON list with one entry per finding,
`{"finding": "R1.1", "action": "fixed" | "question" | "kept", "refs": ["5.2"], "why": "plan D1 p1 shows 9000"}`.
Work on your own: there is no one to answer questions, so write them into the file.
