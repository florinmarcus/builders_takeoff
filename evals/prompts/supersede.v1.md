You are checking a draft quantity take-off after the estimator answered the drafter's questions.

Below are the draft lines, numbered, and the changes the estimator agreed, numbered. Each agreed change will be added
to the take-off as a new line. Some draft lines measure the same work as an agreed change, so if both stayed, that
work would be counted twice.

For each agreed change, list the numbers of the draft lines it replaces: lines that measure the same work, the same
element and layer, so keeping both would count it twice. Examples: an agreed "facing brick outer leaf, net" replaces a
draft "facing brickwork outer leaf, gross"; an agreed "provisional sum: drainage" replaces draft provisional sums for
the same drainage.

Rules:
- Only lines for the same work. A line for a different layer, element or trade is not replaced (insulation does not
  replace the block it sits on; a ceiling does not replace the loft insulation above it).
- When unsure, do not list the line. A line counted twice is found by the estimator; a line lost is not.
- A change can replace none, one or several lines. A line can be replaced by at most one change.

Answer with JSON only:
{"replaces": [{"change": 1, "lines": [12, 13]}, {"change": 2, "lines": []}]}
