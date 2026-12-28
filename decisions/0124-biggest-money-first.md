# 0124. Biggest money first

Date: 2026-12-28. Status: **accepted** by Florin on 28 Dec 2026: "Do it", to the words of principle 9 as proposed to him, less the last part (below).
Brief: [W4.10](../requirements/briefs/W4.10.md). Design: [principle 9](../architecture/ARCHITECTURE.md#principles),
[the questions](../architecture/design/questions.md#biggest-money-first).

## Context

Florin answered the questions of the first known house. The code asks first what touches most lines, so he was asked about skirting and about two readings
0.01 m2 apart. His words: "think about how much you lose ... where is the biggest risk?"; "if it's 20% more out of 200 pounds, it's absolutely irrelevant."
He asked that every session know the rule.

## Decision

1. Work, questions and faults are ranked by what a mistake costs on the whole job, not by lines touched or by per cent.
2. Small things get a sensible default, marked as assumed, and no question is put to a person.
3. It is a principle, so every session sees it at its start and every brief can name it. The detail is in one place, on the questions page.
4. Added by the manager, so that it does not break principle 4: a default is for a choice, never for a number that was not read.

## Consequences

- Refines [ADR 0122](0122-no-limit-on-the-number-of-questions.md), point 4: "changes most" is now money. Its other points stay: the number of questions is not limited.
- Changes [ADR 0113](0113-big-picture-first.md), point 1: at most nine principles, not eight. None of the eight says what comes first, and Florin asked for this one
  beside them.
- No code changes here. The order of the questions and the defaults are a piece of their own (P340).
- We hold no prices. Kinds of work are big, medium or small, a guess until Florin corrects it.
