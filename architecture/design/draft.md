# The draft take-off: the list by work section, as one workbook (W1.317, W1.322, W1.327, W1.334)

**Purpose:** the last step of the route. It takes [the list of a job](quantities.md) and gives an estimator lines grouped by NRM 2 work section, what is still asked, each question once, and what is not measured.

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → [the list](quantities.md) → **this page**. Code: `bim/draft/`. Which section, and why: [how we measure](measuring.md#what-we-measure).

```mermaid
flowchart LR
    l["the list<br/>bim/joblist/lines.py"] --> c{"takeoff.py: source,<br/>measure and basis?"}
    n["needs.py:<br/>not measured"] --> d
    q[("the job's doubts")] --> k["causes.py: each question<br/>once, with a number,<br/>and what hangs on it"]
    d -- "refs" --> k -- "Q1, Q2 .." --> d
    c -- "no" --> stop["refused: no draft"]
    c -- "would print as<br/>0.00 or less" --> d
    c -- yes --> s{"sections.py: does the<br/>item have one section?"}
    s -- yes --> d["draft: sections in order,<br/>then 'section not settled',<br/>then 'not measured'"]
    s -- "no, or we do<br/>not know it" --> d
    d --> w[("workbook.py:<br/>one xlsx")]
    k --> w
```

Principles 2, 4, 7 and 9. Decided in [ADR 0140](../../decisions/0140-the-draft-is-the-list-by-nrm-2-section.md) and [ADR 0149](../../decisions/0149-a-doubt-is-said-once-in-the-draft.md).

## What always holds

| Rule | How it is kept |
|---|---|
| No number of its own | a draft line holds the list's own `Line`; the draft works nothing out, totals included. What hangs on a question is added up, and is said to be no quantity |
| Every line of the list once | in a section, under "section not settled", or, if it would print as 0.00 or less, under "not measured" with its number and its doubts in the words |
| Every line has a source | no drawing and page, no measure in words, or no basis: `NoSource`, and there is no draft |
| No doubt is lost | every open doubt, of the job or of a line, has one question. A line, or the "not measured" entry it became, names it by number, and the question names the line by ref; one that stands on neither is still asked (W1.322, W1.334) |
| A cause is said in full once | its words stand on the sheet "Questions" and nowhere else; once answered, on "Your answers" |
| No answer is lost (W1.478) | each but "I don't know" stands once on the sheet "Your answers", with what we did with it, and is no open question; after "I don't know" the question is open as before. Of the questions of the list; an answer to one written by hand for the job is on its lines alone (P1206) |
| Nothing is cut off | a row never reaches the 409 points a workbook allows: longer words go on in a next row, "28.3 goes on", with no number in it |
| Never a 0 | what has no number is under "not measured", with why and where to look; so is one under half a hundredth, such as the speck a sum of floats leaves of a wall that is all door (W1.322) |

## Which section

`sections.ITEMS`, by number. It says what [measuring.md](measuring.md#what-we-measure) says and no more. Where that page leaves a choice that hangs on something nobody read, there is no section: the item
stands last, under "section not settled", with the choices. **Never forced.**

| Item | NRM 2 section | If not settled: what decides |
|---|---|---|
| Window | 23 | |
| Inside door, outside door | 24 | |
| Floor area | 28 | |
| Floor in the doorways | 28, right after the floor area: in no room's floor and in no total | |
| Room walls, less their doors. Of a room with an outside wall, where nobody looked for windows: "windows are not taken off, so it is too large", in doubt; where a door is still in it: "less 1 of its 2 doors", in doubt; a house total names each floor that is not in it (W1.518, W1.537, [how high the ceiling is](run-questions.md#how-high-the-ceiling-is-w1518)) | 28; paint on the same area is 29, and the line says so | |
| Ceiling area | not settled: 28, 20 or 30 | its finish, its boards, or a hung ceiling. One that slopes says that the slope adds to it, and "at least this much" where no other open question may make it smaller (W1.522) |
| A floor or a ceiling that gets [a new finish on what is there](old-work.md#where-each-line-goes), by a person's word: a name and a total of its own (W1.569) | 28; paint on the same area is 29 | |
| Inside walls: length, both areas. Where a person gave their type (W1.546): 20 if they said "framed", 14 if "brick or block" | not settled: 14 or 20 | brick or block, or a framed partition (P400) |
| Of them what a person says is a [glazed screen, or stands already](wall-types.md#a-wall-that-changes-kind-on-its-way): its length alone, on a line of its own (W1.572) | not settled: a screen is 20 or 23; what stands is no new work | how the screen is made |
| Outside walls: both lengths, of each floor by itself (W1.516: [in the draft](run.md#outside-walls-in-the-draft)) | not settled: 14 | whether they are brick or block |
| Wall shared with a neighbour: both lengths (W1.531: [by a person's word](run-questions.md#a-wall-shared-with-a-neighbour-w1531)) | not settled: 14 | whether it is brick or block; who pays for it is for the firm to say |
| Skirting | not settled: 22 or 28 | timber or not |
| [The new inside walls together](wall-types.md#the-new-walls-together): length and both areas, where a person gave types (W1.589) | none: it stands before the sections, as its lines lie in several | |

**What a line is not to be used for** stands first in its "how it was measured", on each total too, and once on the first sheet (`Place.says`). Today one item has it, the walls of the rooms (W1.538): "For finishes, such as skim, paint or tiles. By the standard (NRM 2, 20) the boards of a framed
inside wall go with that wall: do not count them here again." That area holds both faces of every inside wall, and nobody has read which walls are framed. Linings on a line of their own: not built (#532).

An item the table does not know goes there too, and says that the table has no section for it. The list and the BIM model never import this step; a test checks it.

Where our quantities differ from NRM 2 (small holes, doorways, splitting by height): [measuring.md](measuring.md#where-we-differ-from-nrm-2). The draft changes none of that.

## The order

- Sections by number. Inside one, items as in the table; inside an item, storeys as in the list, each total after its lines, the whole house last.
- "Not measured" goes by money, biggest first: `takeoff.MONEY`, from [where the money is](../results/money.md). What is missing in one room comes after whole kinds of work. The extras of dry lining (casings, beads, trims, free ends, junctions; NRM 2, 20) stand there once, as the draft measures plain walls alone (W1.592).

## What a line says

| Column | From |
|---|---|
| Ref | the section and a count: 24.1; X.1 where no section is settled. It lasts for one draft only |
| Description, storey | the item in our words, and the room, size or thickness. A total that lacks a floor, for whatever reason, is no whole house: "total of the floors measured, without First floor", and its storey is "Floors measured" (W1.579); the list keeps its own word, "Whole house" |
| Quantity, unit | the list's, unrounded in the cell, shown to two decimals |
| Under a length of walls, where the floor has an old plan (W1.529) | up to three rows "of it": stands already, new, not clear, each with its metres and the old plan's sheet. They have no ref and are in no total: the line above holds the number ([why](bim-model-old-walls.md#in-the-run-and-the-draft)) |
| How it was measured | the list's `how`, as one sentence. Where the list names a question written for the job by its own number, the draft says its own: Q7 |
| Sheet and page | each source once; one read by eye says what was seen |
| How far to trust it | below |
| What is in doubt | each question that may change the number, by number and in few words: "Q4: the ceiling is taken as flat."; then those that only name the line, marked so. Cases of one kind say their beginning once: "a door to check: two tags; no swing". On "Read me first" a number or a name in the middle of the few words is written out, and a size left out once for each place ("about 17.4 and 4.0 m2 between walls is in no room"), never as three dots (W1.519). A total says its own, and by number alone what reaches it from its lines. A line of inside walls may be in doubt by the question on the outside walls, which [names some of them](questions.md#walls-that-look-out) (W1.511) |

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

### What "In doubt" means to a person

**"The number is our best reading, and at least one open question may change it. Look at those questions before you use it."** It does not say that the number is wrong, nor by how much. A line whose number may be wrong
never says "No doubt found".

**Proposed, not built (P491): an assumption the whole house shares.** Two questions are of that kind: is each ceiling flat, and do the inside walls stop at the ceiling. (A wall with a height read on one side only is not of that kind: it is a case of its own, Q6.1, on its own lines, W1.364. Nor is a printed height with a drop or slope seen: each of its lines says the height, W1.366; nor a wall taken up to a taller door printed in it: one question a storey, with the doors in its words, W1.380; nor one beside two ceiling heights or a slope: its line says "at least this high", W1.399.) Nothing on the plan speaks against the number; one yes from the estimator
clears them all. Today such a line says "In doubt", like a door that may not be there.

| Lines of 40 houses drawn at random | |
|---|---|
| all | 2,731 |
| in doubt today | 1,640 |
| of them, for the flat ceiling alone | 583 |
| for the top of the inside walls alone | 79 |
| would stay in doubt | 978 |

The proposal: those 662 lines get a state of their own, "Rests on an assumption", in a colour of its own, and still name their question; the assumption stands at the top of the first page, with how many lines and how much rest on it.
They never say "No doubt found", and one more doubt on such a line makes it "In doubt" as before. Against it: a sixth state to learn, and a sloping ceiling in a loft is a real mistake, so on a top storey it should stay "In doubt".
Meanwhile the column "Of them, with nothing else in doubt" of the sheet "Questions" gives the same count for a real house. The manager and Florin decide.

## Questions

`causes.py`. One question is one kind of doubt, as in [questions.md](questions.md#one-cause-one-question). Two kinds may ask one question, in few words of their own: an open end is "a wall ends with nothing drawn to close it", or, where that wall is not found again, "a wall ends with nothing drawn at its end" (`end_lost`, W1.540). What the case adds (a door's fault, a wall we could not hold) has one place:

```mermaid
flowchart LR
    d["an open doubt"] --> k{"does the case add<br/>words to its kind?"}
    k -- no --> one["one question,<br/>in the doubt's own words"]
    k -- "yes, short, and of the line:<br/>EACH" --> each["one question a kind;<br/>each line says its case in full:<br/>'Q2: a door to check: two tags.'"]
    k -- "yes, and shared by lines:<br/>LISTED" --> many["one question a kind, its cases<br/>under it: Q6.1, Q6.2 ..;<br/>a line names them by number"]
```

- A space on no line (a stair, a void, a scrap, a refused room) is named under "not measured" with its floor, its m2 and why; the floor and ceiling totals say how many and how much, and are "In doubt" ([one rule](quantities.md#spaces-left-out), W1.461).
- Where a person said at gate 2 how much of such a space is floor (W1.470), that floor is a line, "By your answer", with the date, the time and the outline's m2; "none" stands under "not measured" as judged. What the answer leaves open has questions of its own: walls and skirting not measured, a ceiling nobody spoke of, a part whose place is not known ([the cases](quantities.md#floor-that-a-person-gave)).
- A floor that a person called [nearly right](run.md#nearly-right-w1593) (W1.593) puts one question on its rooms', walls' and doorways' lines and on their totals. The sheet "Questions" has the person's words, floor by floor where there are two; a line says only "the outline of this floor is only nearly right, by your answer".
- A door that a person said is there (W1.507) has a line of its own, "By your answer", which also says that its width was read off the drawing alone ([a door is there](questions.md#a-door-is-there)). Beside a door with no wall and the same width that is still in question, the two share a line, which stays in doubt.
- A stair taken off as assumed (W1.372) is of the first kind: each line says its own case, "2.70 m2 is taken as stair, assumed": a small one may be left in by the standard, and the line says so (W1.452).
- A space counted as a room though our reading took it for a stair, a void or a lift (W1.462, [which ones](quantities.md#walked-into)) is of the second kind: each of its lines says the label and the sign, "our reading took it for a stair, and it is counted as a room, as "Landing" is printed in it". It is no longer under "not measured".
- In the single run, a job that is not all new (an extension, a refurbishment, a mix) puts its open question "all new work or not" on every line and total, so none says "No doubt found" ([which doubts](run.md#which-doubts), W1.479), but for a floor or a ceiling of which [a person said what the work is](old-work.md) (W1.569), and for a length of walls that [the old plan](bim-model-old-walls.md#in-the-run-and-the-draft) parts with nothing unclear, on a floor that has a new wall.
- What only the second reading doubts goes with the first's question, and the line or the case says so. The two readings' numbers stay on their line, under "How it was measured".
- **The order: what hangs on it.** Of each item, the share of the whole house's amount that the question can change, added up; then how many lines. Not yet by money, as [principle 9](questions.md#biggest-money-first) wants (P340).
- A question says who can answer it, its storeys, how many lines it can change and which, how many of those have nothing else in doubt, how much they hold by unit, and where it is only named.
- **The amount** counts a total only where the question is the total's own, and then not its lines too. It adds floors, ceilings and walls together, and a wall with two area lines twice. So it shows what hangs on a question and is nothing to price from; the sheet says so.
- A door drawn with no wall held (W1.377) is a line of its own among the inside doors, always "In doubt". One drawn in front of an opening we hold is a question on that opening, and a screen's or a shower's door is under "not measured" ([the list](quantities.md)).
- A number, Q4 or 28.3, lasts for one draft only.

<a id="your-answers"></a>

### Your answers (W1.478)

```mermaid
flowchart LR
    d["a doubt with<br/>an answer"] --> s{"does it leave<br/>something open?"}
    s -- "no: it settled, or the<br/>list changed with it" --> r["'Your answers': the question,<br/>what you said, what we did"]
    s -- "yes: only<br/>written down" --> a["the same, and its lines stay<br/>'In doubt' and name it: A1"]
    s -- "I don't know" --> q["'Questions', as before:<br/>nobody has answered it"]
```

- **A1, A2 and on** (`Cause.answer`, `takeoff.Reply`): first those only written down, as lines name them ("A1: a door to check: two tags. You said: ..."), then those that closed their question. The same answer to the same question is one row.
- **The sheet is there only where there are answers.** With none the draft is, cell by cell, as it was.

## The workbook

Four sheets: read me first; the draft take-off; questions; not measured; where a person answered, [your answers](#your-answers); and where a person said that something is not in it, [not in this draft](part-of-a-job.md#the-sheet), whose lines are in no number of the draft and name no question; last, where a page of the folder was not used, [pages not used](#pages-not-used). No price. What a person must know of this one job, such as a scale nobody could check, stands on the first, with the five questions that most hangs on. Words off a drawing are written as words: a room called "=1+1" is no formula.

<a id="pages-not-used"></a>
**Pages not used** (W1.588, `bim/run/left_pages.py`): the first sheet has one line: how many pages of the folder no floor was read with. By name it gives only those with a title of a plan, a section or an elevation, 12 at most, as a person may miss one. The last sheet has them all, a row a page, those first. Which have such a title is kept, by file and page, from [the first stop's reading of every page](run.md#what-the-job-is-w1479); a run begun before that says only how many. A page left out there for a price is counted and listed, but its title is not kept, so it is not named.

**The edition** (W1.570): the first sheet says which making of the draft it is, and when: "Edition 3, 1 Jan 2027, 14:05." [The viewer's file](viewer.md) says the same, so a person sees whether the two belong together. Each question and answer keeps the doubts it is made of, so that the viewer can show where.

**The scale, where a sheet is a little off** (W1.502, [the rule](reader-scale.md#page-scale)): the first sheet says it once for a floor, in one sentence: the printed scale that was used, what is off it (the drawing's sizes, its bar, or sizes elsewhere on the sheet) and by how much, and how far the areas may be off. It says so where nothing in the drawing checks the scale, and names what else speaks against an answer. No line of the draft is in doubt for it.

<a id="on-the-picture"></a>

**Where a room is** (W1.587). Ten floors may all say "Room with no name read", so each line of a room has the number it has on [the second stop's picture](run.md#what-the-picture-of-gate-2-may-claim), and the picture lies beside the workbook.

```mermaid
flowchart LR
    s["the second stop:<br/>a number for each room,<br/>a letter for a space"] -- "by its place" --> r{"which room of the<br/>draft holds it?"}
    r -- "one" --> a["'room 3'"]
    r -- "a room that two<br/>became" --> b["'rooms 3 and 4'"]
    r -- "none" --> c["the cell is empty"]
    s -- "copied as it was seen" --> p["pictures/ground-floor.png"]
    a & b -. "a link" .-> p
```

- **One place gives the numbers**, `part.numbered`; here they are only looked up (`bim/run/on_picture.py`), never counted again. A space that a person gave as floor has its letter: "space A".
- **The column "On the picture"** stands beside the storey, on "Draft take-off" and "Not in this draft"; the last column of "Questions" has the rooms that a question is about. With no numbers there is no such column, and the workbook is as it was.
- **The pictures** are those a person saw and answered on, the one of the wall numbers too; of a floor that was read or answered again, those of the reading the draft stands on. A later answer may have changed an outline; the place of the number stays. The link is relative, so the two may be moved together; the first sheet names each file and says to keep the folder beside the workbook. A floor with no picture, or whose picture can not be copied, has no link, and the draft is written all the same ([faults](faults.md)).
- **Not built**: a number for a wall or a door; the rooms of "Not measured".

It holds the firm's job, so it is written outside git. `proto/w1272/house.py` writes it for a real job, beside the first list. `proto/w1317/drawn.py` writes one of a drawn house.

## Not built

- **The review file** of `takeoff/`: the lines do not fit it. What is missing: [review-file.md](review-file.md#does-the-draft-fit) (P320).
- What a wall, a ceiling or a skirting is made of is not read, so four kinds of work have no settled section (P400).

## Tests

`tests/test_draft.py`: the marks on 40 houses drawn at random (each line once, same number and unit, equal sums; in the workbook read back, doubts lost 0, from line to question and back, and no question in full twice), a third of them with a wall that is all door, whose area less its opening is 0 or a speck; the same marks on 20 more with [a wall said to be none](questions.md#a-wall-that-is-none), and on one drawn by hand; a line refused; no zero; the table against the list's items; the order; what hangs on a question, by hand; a house of 42 rooms with long names, read twice and apart: no row at the limit.

## Code map

| File | What |
|---|---|
| `bim/draft/sections.py` | the table: item to section, title and note |
| `bim/draft/causes.py` | each question once: its few words, its cases, its lines, its amount, the order |
| `bim/draft/takeoff.py` | the check, the groups, the words, the order of "not measured" |
| `bim/draft/workbook.py` | the xlsx (openpyxl) |
| `bim/draft/beside.py` | what stands beside the draft, as one record: the pictures and the unused pages |
