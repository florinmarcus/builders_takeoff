# 0122. No limit on the number of questions to the estimator

Date: 2026-12-27. Status: **accepted** by Florin on 27 Dec 2026 (it came through the manager).
Brief: [W1.281](../requirements/briefs/W1.281.md). Design: [the list](../architecture/design/quantities.md#questions-put-to-the-estimator).

## Context

The first whole list ([W1.272](../requirements/briefs/W1.272.md)) asked "at most about 10" questions. That number was the manager's guess. We do not know
how many a small or a large job needs, and a limit would hide it.

## Decision

1. We ask what the job needs. The number is measured, not limited.
2. One at a time, because an answer can settle others.
3. Never the same thing twice: one cause in several places is one question that shows them all.
4. The one that changes most comes first.

What stays: only what the drawings cannot answer is asked, and the work never waits for an answer
([ADR 0121](0121-a-first-whole-list-on-a-known-house-before-heights.md), point 3).

## Consequences

- No code dropped or hid a question to keep to a number, so no code changes and F-007 asks the same five.
- What fewer questions would cost can be worked out later, from what each answer changed.
