# 0232. A quotation is told by its title and an amount, and a page left out is not read

Date: 2026-12-31. Status: **proposed**; accepted when its pull request is merged. Changes point 6 of [ADR 0195](0195-code-lists-the-schedule-sheets-and-the-drawn-width-picks.md); the rest of it stands. Brief: [W1.446](../requirements/briefs/W1.446.md).
Design: [which sheets print the sizes](../architecture/design/bim-reader-job.md#which-sheets-print-the-sizes).

```mermaid
flowchart LR
    p["a page"] --> m{"a price written as money,<br/>or a quotation's title<br/>and an amount?"}
    m -- yes --> out["not read; named,<br/>its sizes a question"]
    m -- no --> r["looked at"]
```

## Context

By ADR 0195 the word "quotation" in a heading on any page shut the whole file. On a known house (F-005) that lost two true schedules: a note "Refer to X Quote", broken over the lines of a narrow cell, read as such a heading.

## Decision

1. A page that prints a price written as money is left out, by itself. So is one that calls itself a quotation and prints an amount: with two decimals or a comma for its thousands, whatever word stands by it; another whole number, by a word of money we know, or alone in a column of a table that has a heading of a size.
2. A whole file is left out only where its first page has "quotation" for its title. A label "quote", or a note that names one, does nothing on a page with no amount.
3. A quotation of several pages in a joined set goes out from its title to its first amount, and so does each page right after a quotation that prints an amount, and a page right after one left out whose table stands on the same uprights and has headings of sizes and none of the tags.
4. A page left out is not read at all. It is named with why, with our tags that have a letter; its sizes stay a question.
5. Nothing lets a page back in; in doubt it is left out and told.

## Not chosen

- **A person opens such a page and it is read without its amounts.** Built and taken out the same day: an amount came through in every round of review. It is a ticket of its own (P1240).
- **The word alone**, as before: it loses true schedules.
- **Exceptions for what looks like no money** (a unit behind the number, "Net area"). Built, and each let a price through.
- **Reading a table that goes on overleaf under the headings of the page before**, for windows and outside doors. Built and taken out the same day: a price came through in three ways that `main` does not have ("TBC 1,457/-" under "Price"; "Price" over "Supply" in two rows of headings; a first page that ends in a second table). Such a page is named, by file and page alone, and not read. The doors' reader goes on overleaf as before. A ticket of its own (P1282). Till then a doubt that wraps over the page puts no doubt on its row: the run names the page and asks.

## Consequences

- On a page that is no quotation and not next to one, a whole number with no money sign and no comma for its thousands ("457") shuts no page, not even under "Price".
- On a page that calls itself a quotation, "Supply and fit 4500" in no table of sizes shuts nothing by itself: we do not know the words.
- A true schedule right after a quotation may be left out for a column of numbers under a heading we do not know. The run says so.
- Counted on 21 known houses on commit 055dfa36, before the exceptions and the reading overleaf of "Not chosen" went out, so not yet of the final rules: no tag and no size lost; on F-005 8 -> 10 sheets, 59 -> 80 tags, 52 -> 73 with a size; 43 pages read that were left out before, none newly left out.
- On that same commit 12 of the 13 pages of F-005 still left out are left out wrongly, as before: a legend's note breaks over two lines, and the word for a quotation stands alone on the second (P1281).
- The rules were made on what one known house showed, so it proves nothing new.
