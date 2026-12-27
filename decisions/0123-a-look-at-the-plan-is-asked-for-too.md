# 0123. A look at the plan is asked for too, not only what no sheet says

Date: 2026-12-27. Status: **the manager's decision**, confirmed 27 Dec, under Florin's "no artificial limit"
([ADR 0122](0122-no-limit-on-the-number-of-questions.md)). These are not his words, and he can change it.
Brief: [W1.284](../requirements/briefs/W1.284.md). Design: [questions.md](../architecture/design/questions.md).

## Context

Until now only what the drawings cannot answer was asked ([ADR 0122](0122-no-limit-on-the-number-of-questions.md)); what our own reading left open was
only printed. On the first house most of what was open was of that sort. A person who looks at the plan settles it in seconds.

## Decision

1. Each kind of doubt says who can answer it: the estimator; anyone who looks at the plan; or us, because we have not built it.
2. The second is asked as well, with a picture, when code cannot settle it. The third is never asked: it stands on "not measured".

## Consequences

- The number of questions goes up, and part of it measures our reader, not the job. The two are counted apart.
- An answer to a picture question is "said", never "measured": no score of the reader may count it.
