# 0133. A printed scale holds for the paper it is printed for

Date: 2026-12-29. Status: **proposed** (the manager set the rule; Florin has not been asked).
Brief: [W1.310](../requirements/briefs/W1.310.md). Design: [the rule](../architecture/design/bim-reader-job.md#page-scale).

## Context

A public plan prints "1:50 @ A1" and was saved as A3, so its page is at 1:100. The drawing reader took the printed words: every length was half, eight walls were refused as too
thin, and two rooms were found. Told 1:100, the same code found five and six rooms and refused no wall.
Of 25 sheets, 20 print a paper size and this one alone is not on it. Nothing in the code compared the two.

## Decision

1. A printed scale is used only on a page of the paper size printed with it, each side within 5%.
2. On another page the run stops before any AI call, with a question: both sizes, the printed scale, and the scale code worked out. Code does not go on by itself with what it worked out.
3. The user's setting lets it go on, when it gives that same scale. The list says so.
4. No paper size printed, or two: the printed scale, as before, and the run and the list say "paper size not checked".

## Consequences

- One more question on a sheet saved at another size: it costs one answer, where a silent half size costs the whole take-off (principles 4 and 9).
- A page shrunk by less than 5% still passes. Printed dimensions against drawn lines would see it: P368.
