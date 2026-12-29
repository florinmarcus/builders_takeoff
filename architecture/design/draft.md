# The draft take-off: the list by work section, as one workbook (W1.317, W1.322, W1.327)

**Purpose:** the last step of the route. It takes [the list of a job](quantities.md) and gives an estimator lines grouped by NRM 2 work section, what is not measured, and what is still asked.

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → [the list](quantities.md) → **this page**. Code: `bim/draft/`. Which section, and why: [how we measure](measuring.md#what-we-measure).

```mermaid
flowchart LR
    l["the list<br/>bim/joblist/lines.py"] --> c{"takeoff.py: source,<br/>measure and basis?"}
    n["needs.py:<br/>not measured"] --> d
    q[("the job's doubts")] --> d
    c -- "no" --> stop["refused: no draft"]
    c -- "would print as<br/>0.00 or less" --> d
    c -- yes --> s{"sections.py: does the<br/>item have one section?"}
    s -- yes --> d["draft: sections in order,<br/>then 'section not settled',<br/>then 'not measured'"]
    s -- "no, or we do<br/>not know it" --> d
    d --> w[("workbook.py:<br/>one xlsx")]
```

Principles 2, 4, 7 and 9. Decided in [ADR 0140](../../decisions/0140-the-draft-is-the-list-by-nrm-2-section.md).

## What always holds

| Rule | How it is kept |
|---|---|
| No number of its own | a draft line holds the list's own `Line`; the draft works nothing out, totals included |
| Every line of the list once | in a section, under "section not settled", or, if it would print as 0.00 or less, under "not measured" with its number and its doubts in the words |
| Every line has a source | no drawing and page, no measure in words, or no basis: `NoSource`, and there is no draft |
| No doubt is lost | every open doubt, of the job or of a line, is on a line of the draft; or beside the "not measured" entry its line became; or, when it stands on neither, on "Asked of the job" (W1.322) |
| Never a 0 | what has no number is under "not measured", with why and where to look; so is one under half a hundredth, such as the speck a sum of floats leaves of a wall that is all door (W1.322) |

## Which section

`sections.ITEMS`, by number. It says what [measuring.md](measuring.md#what-we-measure) says and no more. Where that page leaves a choice that hangs on something nobody read, there is no section: the item
stands last, under "section not settled", with the choices. **Never forced.**

| Item | NRM 2 section | If not settled: what decides |
|---|---|---|
| Inside door, outside door | 24 | |
| Floor area | 28 | |
| Floor in the doorways | 28, right after the floor area: in no room's floor and in no total | |
| Room walls, less their doors | 28; paint on the same area is 29, and the line says so | |
| Ceiling area | not settled: 28, 20 or 30 | its finish, its boards, or a hung ceiling |
| Inside walls: length, both areas | not settled: 14 or 20 | brick or block, or a framed partition (P400) |
| Outside walls: both lengths | not settled: 14 | whether they are brick or block |
| Skirting | not settled: 22 or 28 | timber or not |

An item the table does not know goes there too, and says that the table has no section for it. The list and the BIM model never import this step; a test checks it.

Where our quantities differ from NRM 2 (small holes, doorways, splitting by height): [measuring.md](measuring.md#where-we-differ-from-nrm-2). The draft changes none of that.

## The order

- Sections by number. Inside one, items as in the table; inside an item, storeys as in the list, each total after its lines, the whole house last.
- "Not measured" goes by money, biggest first: `takeoff.MONEY`, from [where the money is](../results/money.md). What is missing in one room comes after whole kinds of work.

## What a line says

| Column | From |
|---|---|
| Ref | the section and a count: 24.1; X.1 where no section is settled. It lasts for one draft only |
| Description, storey | the item in our words, and the room, size or thickness |
| Quantity, unit | the list's, unrounded in the cell, shown to two decimals |
| How it was measured | the list's `how`, as one sentence |
| Sheet and page | each source once; one read by eye says what was seen |
| How far to trust it | below |
| What is in doubt | the questions that may change the number; then those that only name the line, marked so |

```mermaid
flowchart LR
    l["a line"] --> a{"does a doubt make its<br/>number a guess?"}
    a -- yes --> d["In doubt"]
    a -- no --> w{"does it wait for your<br/>answer to a question?"}
    w -- yes --> wa["Waits for an answer"]
    w -- no --> e{"how is it known?"}
    e -- "a look at a sheet" --> b["Read by eye"]
    e -- "an answer" --> s["By your answer"]
    e -- "measured or counted" --> n["No doubt found:<br/>not 'checked'"]
```

## The workbook

Four sheets: read me first; the draft take-off; not measured; asked of the job. No price. What a person must know of this one job, such as a scale nobody could check, stands on the first. Words off a drawing are written as words: a room called "=1+1" is no formula. A row is never higher than the 409 points a workbook allows: longer words are all in the cell, and not all on paper.
It holds the firm's job, so it is written outside git. `proto/w1272/house.py` writes it for a real job, beside the first list. `proto/w1317/drawn.py` writes one of a drawn house.

## Not built

- **The review file** of `takeoff/`: the lines do not fit it. What is missing: [review-file.md](review-file.md#does-the-draft-fit) (P320).
- What a wall, a ceiling or a skirting is made of is not read, so four kinds of work have no settled section (P400).

## Tests

`tests/test_draft.py`: the marks on 40 houses drawn at random (each line once, same number and unit, equal sums, doubts lost 0), a third of them with a wall that is all door, whose area less its opening is 0 or a speck; the same marks on 20 more with [a wall said to be none](questions.md#a-wall-that-is-none), and on one drawn by hand; a line refused; no zero; the table against the list's items; the order; the workbook read back.

## Code map

| File | What |
|---|---|
| `bim/draft/sections.py` | the table: item to section, title and note |
| `bim/draft/takeoff.py` | the check, the groups, the words, the order of "not measured" |
| `bim/draft/workbook.py` | the xlsx (openpyxl) |
