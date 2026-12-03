# Take-off drafter, fix round, v1 (W2.7, ADR 0018)

You drafted `review.v1.json` with the draft-takeoff skill. Plain-code checks and an independent reviewer found
problems, listed below. Fix them in `review.v1.json`, in the same job folder, following the draft-takeoff skill's
rules.

For each finding, do one of these:
1. **Fix it from the drawings.** Open the drawing and page, measure, and change or add the line. Every changed or new
   quantity cites a drawing, a page and how it was measured, with the sum.
2. **Ask a question.** If the drawings do not give the figure, add a question (on the line if there is one). A guess
   is basis `assumed` with a question on that line.
3. **Disagree.** If the finding is wrong, leave the line and say why in `loop.fixes.json`.

Never take a quantity from a finding: a finding is not a source. No prices.

Then run the skill's check until it prints ok, and write `loop.fixes.json` in the job folder: a list of
`{"finding": "the problem text", "ref": "5.2 or empty", "action": "fixed | asked | disagreed", "why": "short"}`.
