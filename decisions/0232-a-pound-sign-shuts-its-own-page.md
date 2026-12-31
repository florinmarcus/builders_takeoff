# 0232. A pound sign shuts its own page, and no word does

Date: 2026-12-31. Status: **proposed**; accepted when its pull request is merged. Changes point 6 of [ADR 0195](0195-code-lists-the-schedule-sheets-and-the-drawn-width-picks.md); the rest of it stands. Brief: [W1.446](../requirements/briefs/W1.446.md).
Design: [which sheets print the sizes](../architecture/design/bim-reader-job.md#which-sheets-print-the-sizes).

## Context

By ADR 0195 the word "quotation" in a heading on any page shut the whole file. On a known house (F-005) that lost two true schedules: a note "Refer to X Quote", broken over the lines of a narrow cell, read as such a heading.
On the 2,404 pages of the 21 known jobs, 17 pages print money. All 17 have a pound sign, and none is a drawing or a schedule.

## Decision

1. A page with a pound sign ("£" or "GBP") is not read, and is named, with our lettered tags on it, not its plain door numbers, as one may be an amount. Its sizes stay a question. It never shuts its file.
2. A word such as "quote", "quotation" or "price" shuts nothing.

## Not chosen

- **Telling a quotation by its title, and an amount by the words or columns beside it.** Built on 31 Dec 2026 and taken out: some 250 lines, for a case that no known page shows.
- **Reading a table of windows or outside doors that goes on overleaf with no headings.** Built and taken out the same day (#462, P1282). The page is named, and its sizes are asked for. The doors' reader goes on overleaf as before.

## Consequences

- A quotation with no pound sign on a page is looked at like any other page. Its sizes may then be taken for a schedule's. So is a page with euros only, as before.
- The first question of a run, what the job is, uses the same rule: the other pages of a quotation are offered to it now.
- A doubt that wraps over the page puts no doubt on the row before it, as before; the page is named.
