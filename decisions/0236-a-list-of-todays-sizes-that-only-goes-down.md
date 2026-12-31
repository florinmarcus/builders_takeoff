# 0236. A list of today's sizes that only goes down

Date: 2026-12-31. Status: **proposed**; accepted when its pull request is merged. Brief: [W1.499](../requirements/briefs/W1.499.md). Design: [size](../architecture/design/code-guidelines.md#7-size).

## Context

On `main` at 5b81f681, 16 functions are over 60 lines, 74 have over 25 branches, 908 lines are over 160 characters, and four design pages, besides the rules register, are over 10,000 words, the longest 45,300. Nothing stopped them from growing.

## Decision

A test holds what is over a limit today, a line for each file. A part may get better, never worse; a new one may not be over; a better one takes its number down in the same change.

## Not chosen

- **A rule of the linter or a gate**: it refuses all the old code at once, or none of it.
- **One total for all files**: every pull request would change the same number.
- **A rewrite of the long parts now**: they are cut step by step (#335, #452).

## Consequences

- A change to a listed file may have to cut something first.
- The list can still be raised by hand; the review of the diff sees that.
