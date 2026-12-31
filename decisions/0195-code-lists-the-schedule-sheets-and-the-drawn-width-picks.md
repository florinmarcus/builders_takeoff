# 0195. Code lists the schedule sheets, and the drawn width picks between two sizes

Date: 2026-12-30. Status: **proposed** (the manager's yes, Florin to be told). Briefs: [W1.415](../requirements/briefs/W1.415.md), [W1.434](../requirements/briefs/W1.434.md), [W1.446](../requirements/briefs/W1.446.md). Design: [which sheets print the sizes](../architecture/design/bim-reader-job.md#which-sheets-print-the-sizes).

## Context

A person listed the schedule sheets of each job by hand. On two of three known houses held to have none, one is printed on another sheet: 40 rows on a floor plan sheet, 62 on an elevations sheet. On a third house, 14 tags have
different sizes on different sheets; one tag names an outside door on one and an inside door on another.

## Decision

1. Every page of the job goes through the table readers we have. A page that prints a size for a tag on one of the job's plans is a schedule sheet.
2. Where two sheets print different sizes for one tag, the width drawn on the plan picks, within the 15% a printed width is allowed today. One left is used and the source says so; none or several left is a question naming the sheets.
3. A title (inside or outside doors) only breaks a tie. A date, a revision letter or "superseded" decides nothing.
4. A frame or a leaf on one sheet and a structural opening on another are one size when the first goes into the second; else they differ.
5. Any doubt on any sheet that prints the tag goes with the size, also when another sheet's size is used. One function says it for windows, outside doors and inside doors. Where nothing picks between two sizes, neither is held. For a window or an outside door, two columns of one row are picked between as two sheets are; a tag printed twice on one sheet with two sizes, and two columns that differ for an inside door, are always asked.
6. A page that prints prices is named and left out, by itself. So is one that calls itself a quotation and prints an amount. A whole file is left out only where its first page has "quotation" for its title. A label "quote", or a note that names one, does nothing on a page with no amount. (Changed 31 Dec 2026, manager, architect and product owner: any such heading shut the whole file, and that hid true schedules on a known house.) A page left out that prints a size for a tag of ours is named with it, and a person can have it read.
7. A table that says it is of rooms, finishes, revisions and such, and has no word of a window or a door, is not taken; the run names it when it prints a size for a tag of ours.
8. Points 2 to 5 hold where the finder's list is given. A list by hand alone gives what it gave before, line by line.

## Not chosen

- **The title first:** a heading can be wrong or missing, and a row carries its own proof, its width.
- **The latest issue wins:** letters and dates are often wrong on joined sets, and a mistake would be silent.
- **The nearest width when none fits:** a guess.

## Consequences

- The finder needs every plan of the job. With one missing, a schedule may be left aside; it is named.
- A size that is sure today can become a question when another sheet prints a different one that fits as well.
- Seen on known houses before the rule was written, so no proof for new ones.
