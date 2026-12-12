# Stage 2: schedule rows and tags, by code

Part of the [data dictionary contract](../README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026; no code yet.
Read with: [2-keyset.md](2-keyset.md), [2-keyset-schema.md](2-keyset-schema.md), [levels.md](../levels.md) (axes).

Changed 12 Dec after deep dive 2 (N2, N8): **code builds every schedule row** from the transcripts; Claude only sets
each schedule's `kind` and each row's `used_by` (or a reason). A row Claude leaves out is caught by code.

```mermaid
flowchart LR
    tr[("transcripts/&lt;ref&gt;.md")] --> blk["1 structured tables<br/>(json block: tables, columns, rows)"]
    tr --> md["2 markdown tables<br/>(## Schedules)"]
    blk --> join["join continuation pages<br/>map column names to axes"]
    md --> join
    join --> rows[("schedule rows<br/>id, page, tag, storey, axes, count")]
    rows --> claude["Claude: kind per schedule,<br/>used_by per row"]
    claude --> chk{"code: every take-off row<br/>assigned once?"}
```

## How code reads the rows

1. **Structured tables first** (the transcript's json block `tables[]`: `title`, `columns`, `rows`), then markdown
   tables under `## Schedules` for pages with no structured table. A row read twice (both forms) counts once.
2. **Continuation pages.** A table with no title, or with headers that are not words (`1`, `C1`), on the page after
   a schedule page of the same drawing series, continues that schedule: it takes the first page's title and
   column names. The row ids carry their own page.
3. **The table's heading is not trusted for its kind.** Claude sets the kind from the rows (a window table headed
   "Door No." is a window schedule).
4. **Column names to axes** (case and spaces ignored): location = Location, Room, Position, Area; fire = Fire
   Rating, Fire rated, FR, Fire; material = Material, Frame, Finish; count = Qty, No. off, Number, Count; level =
   Level, Floor, Storey. A column with no match keeps its printed name and is no axis.
5. **Count per row**: the count column when there is one, else 1.
6. **Row storey**: the level column; else a storey prefix on the tag (`1W 05`: ff; `D0-`, `D1-`, `D2-`); else the
   sheet's storey.
7. **Revisions**: the later revision wins; with no revision printed, the later issue date; else a question, and the
   house still counts.

## Tags (N8: floor prefix)

- **Normalise** a tag: upper case, spaces and hyphens dropped, a leading storey prefix (`1`, `2`, `0-`, `1-` ...)
  stripped and kept as the tag's storey.
- **Match within a storey only**: a plan tag's storey is its sheet; a row's storey is rule 6. So `W-05` on a
  first-floor plan matches the row `1W 05`, never the ground-floor row `W 05`.
- Plan tags with no row in their storey are listed and counted by the house from the image (transcripts miss tags).

## Checks

| | Rule | Check | State |
|---|---|---|---|
| Must | build every row from the transcripts, both table forms, continuation pages joined | `schedule_rows(out)`; `test_n_rows_in_n_rows_out` (a transcript with N rows gives N rows, with a continuation page and a mis-headed table) | to build |
| Must | Claude assigns every take-off row once, or gives a `not_takeoff` reason | `check_keyset`: an unassigned row, a row used twice, or a `not_takeoff` schedule with no reason fails | to build |
| Never | let Claude add, drop or edit a row | `check_keyset`: a row id not from `schedule_rows` fails | to build |
| Must | match tags within a storey after normalising | `test_tags_match_within_storey` (`W-05` on ff = `1W 05`) | to build |
