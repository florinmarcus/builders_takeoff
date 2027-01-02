# Windows, outside doors and roof lights (the drawing reader, a whole job)

**What this page is for:** how windows and outside doors are found, which sheets print the sizes, and roof lights.

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → [drawing reader](bim-reader.md) → [a whole job](bim-reader-job.md) → **this page**.

<a id="outside-openings"></a>
### Windows and outside doors, as built (W1.318, W1.325)

**The one rule: an opening is one place in an outside wall, on one storey's plan.** It is counted by where it is, never by its tag and never by a schedule row
([ADR 0141](../../decisions/0141-an-outside-opening-is-a-place-in-a-wall.md)). Three earlier tries counted tags; an opening with no tag, or with no row, fell out in silence.

This shows the two lists, places and tags, that must explain each other. What one list has and the other has not is a question.

```mermaid
flowchart LR
    held["outside walls held"] --> k{{"places K: from jamb to jamb.<br/>A jamb is a line across half the<br/>wall's thickness or more, or the wall's end"}}
    lines["the plan's lines"] --> k
    text["the plan's words"] --> t{{"tags T: letters and a number,<br/>on one line or one over the other;<br/>a word is part of one tag only"}}
    k --> ai["the AI, by id.<br/>K: window, outside door, garage door,<br/>curtain wall, open way, inside door,<br/>wall, wall and opening, cannot tell.<br/>T: names a window or outside door,<br/>an inside door, a roof light,<br/>something else, cannot tell"]
    t --> ai
    ai --> cut{"code: is a strip under 0.25 m<br/>a pier? Yes when each part<br/>has a tag of its own"} --> m{"code: which tag stands<br/>at which place, or straight<br/>out from it?"}
    m -- "one and one" --> size["the size the schedule<br/>prints for the tag, by<br/>the words beside it"]
    m -- "a place with no tag" --> q["question"]
    m -- "a tag with no place" --> found["listed as found,<br/>in no wall"] --> q
    size --> add["add_opening:<br/>BIM model validator"]
    size -- "any doubt" --> q
    q -- "the place is known" --> add
    rows["the schedule's rows"] --> size
    rows -- "a row on none of the<br/>plans read" --> job["one question of the job,<br/>every row by name"]
```

- **The place** (`openings.py`). Lines within 30 degrees of square across the wall, and within 60 mm of each other along it, are taken together; when they cover half its thickness or more they are a jamb. A line that runs on past both faces is a grid or
  dimension line, and none. Each stretch between two jambs, 0.25 m or longer, is a place K, the solid ones too: the AI says which are wall. Two openings are parted by wall: places of one kind with less than 0.25 m between them are taken together, for such a sliver is no place and nobody says what it is. Two walls that lie over each other give one place, not two.
- **A thin pier, or a door's leaves?** (W1.325, `apart`.) The tags tell: when every part between two slivers has a tag of its own beside it, the slivers are piers and each part is an opening, also when the tags are the same (a type). Three windows with 150 mm piers are three;
  a door whose leaves stand 180 mm apart has one tag and is one. Fewer tags than parts, or a tag at the pier: they stay together, and two tags at one place are a question. An opening made across a sliver over 60 mm is asked about ("one, or two beside each other?"), unless a sure printed width fits the whole of it.
- **A bay** has one window a face: each face is a wall of its own, or a place of its own in one wall. Its tag goes to the face it stands beside; when it fits none, it is a question, and the faces are held with theirs.
- **The tag** (`opening_tags.py`). No schedule is needed to see one, and no list of letters: every printed code of letters and a number is a T, and the AI says what it names. A figure printed right before the letters belongs to the tag ("1 Q-07" is not "Q-07"): the longest reading of a line wins, and each word is used once.
  Signs do not part two tags (Q07 is Q-07).
- **Whose tag it is.** A tag stands at the nearest place it lies beside, within 1.5 m of the wall. A place with no tag so takes one printed straight out from it, up to 8 m, when that tag stands at no place: some sheets print it on the dimension line only. That one is always a question, and its size `assumed`: it may be the tag of an opening across the house, in a wall not held. A tag about as near to two openings (0.2 m) is given to neither: a question on both.
  A second print of a tag is the same opening only when it stands in line with its place, on the same side of the wall as the first, and no more than 8 m out; the run lists each (`second_prints`). The same tag at another place is another opening: some sheets tag types. Anywhere else, so also far across
  the building in line with its place, it is a question. Two tags at one place: a question, and no tag.
- **What the sheet says of it** (`opening_words.json`). "Existing", "removed" and such, printed by the tag, in its row or in its card, make the opening a question; a card that says so and prints no size counts too. Words that stand together are read together, also over the end of a line: "blocked up", "bricked up". One tag on the plans of two storeys: a question on each.
- **The size** (`opening_schedule.py`). A size belongs to the tags that stand in one frame with it: a row of a ruled table, or a card (a line "Reference: ..." and the lines under it at the same left edge, down to the foot of its ruled box, or to a gap of 15 mm where no box is drawn; a card, and a row, may name many tags and ranges). A row or a card that names a tag and prints no size we can read is kept, so its tag can be asked about. What it is of is said by the words beside it: the column's heading or the card's line, by the words of [the door schedule](reader-doors.md#inside-doors) and those of `opening_words.json` (`plain`: "window", "overall").
  **A size is sure only when we know every word that says what it is of (W1.325).** No list of the things it may be instead decides this: "sill", "head", "reveal" and "trimmer" are simply words we do not know there.

  | What the frame prints | What is held |
  |---|---|
  | one size whose words name the hole in the wall, every one of them known | that, `schedule`; other sizes there name other things |
  | no such size, but one other (frame, leaf, or no words); or a width by height with a word we do not know | that, `assumed`, with its words as the question |
  | a width or a height alone, in a column whose heading holds a word we do not know ("Sill height", "Head height") | never taken. When the opening's own is not printed: a question, and the side that is printed is `assumed` with it; the same for a frame's or a leaf's side. When it is: nothing |
  | a height alone under a heading of size words only ("Height"), right beside the hole's width | the hole's height; so for a width |
  | two sizes for the hole, or two others and none for the hole; one tag with two rows that differ | no printed size: the drawn width, `scaled`; the height `missing`; a question |
  | words of doubt ("TBC", "omitted", "approx", "≈") beside the size, or on a line of its card, or in another cell of its row, that speaks of a size or an opening | `assumed`, with those words as the question; "colour TBC" is not about the size |
  | any line under the tag's row with no tag of its own: a pair, one side, a note, whatever its shape (W1.325) | `assumed`, with the line as the question: it may be more of that row. The same heading printed again is no such line, but where the tags' column has no printed heading it is asked about once too |
  | the tag in no schedule | the drawn width, `scaled`; height `missing` |

  **Known limit, decided (W1.325, P415): what stands beside the tag, in its own row, under a heading we do not know is not asked about when the opening's own size is sure.** A panel's size in a note, or a sill's height, is not the opening's. Asking about every such cell that
  prints a size took the five known houses from 10 asked to 13 of 156, the 3 more on F-012; asking about every cell not used took them to 88, for most rows have a room or a note. A line under the row is asked about because nothing says whose it is; a cell in the row has a heading that is not the opening's size. A doubt about the size there ("Size TBC") still counts. A card's other lines are treated the same.

  A printed width more than 15% off what is drawn is a question. What is drawn is a range (`widths`): from the narrow face of a splayed jamb to the slivers under 0.25 m on each side, which may be a closer or part of the frame.
- **One cause, one question.** No size on any sheet, no tag on the whole plan, sills not read: one question for the storey, not one an opening.
- **A schedule row on no plan** (W1.325). Each storey's run lists the rows it does not see (`rows_seen_on_no_plan_here`) and the marks it does (`marks_seen`); most are another storey's. Once every storey is read, `--storeys` asks one question of the job that names every row on none of them (`job_questions`). It must be run for a job of one storey too.
- **A code the AI cannot tell** (W1.325). At an opening it is its tag, with a question, and its size is `assumed`. At no opening, all such codes are one question for the storey, by name, and are counted as nothing.
- **Beside the plan.** Tags outside the plan's box that stand straight out from no opening (a schedule or a note on the same sheet) are one question for the storey, and are counted as nothing.
- **No wall held there:** the opening is listed with its tag and storey, and asked about. It comes off no wall. A tag printed at several such places is listed once, with every place (`prints`); `again` says one of that name is held too.
- **Roof lights** are counted by their tags, each tag once. An open way (an arch of a porch) goes in as kind `opening`. A curtain wall is one question and is not held.
- **Known limits.** An opening in a wall we do not hold and with no tag is not found, and nothing says so. A bay's own slanted walls are often not held: its tag is then a question. A table that goes on overleaf without its headings is not read; where the finder looked, the page is named ([which sheets](#which-sheets-print-the-sizes)). Roof lights with no tag are not counted. The least and the most a place may be wide can differ by half a metre, so a wrong printed width that near passes. Picture pages: no lines, so no places.

Run by `proto/w1232/openings.py`, after `build.py`; prompt `bim/reader/floor/prompts/openings.v1.md`, with the pictures and their grid from `bim/reader/floor/pictures.py`; tests in `tests/test_outside_openings.py`. [What it found on the known houses](../results/outside-and-openings.md#windows-and-outside-doors-by-place-w1318).

<a id="which-sheets-print-the-sizes"></a>
### Which sheets print the sizes (built, W1.415, W1.434, W1.446)

**Code lists the schedule sheets of a job; nobody has to.** (The [single run](run.md) still takes its list from a person at gate 1: P1146.) Two known houses "with no schedule" print one, on a floor plan sheet and on an elevations sheet ([ADR 0195](../../decisions/0195-code-lists-the-schedule-sheets-and-the-drawn-width-picks.md); what shuts a page: [ADR 0232](../../decisions/0232-a-pound-sign-shuts-its-own-page.md)).
This shows how a page becomes a schedule sheet, and how one of two printed sizes is picked. No AI call in it.

```mermaid
flowchart TD
    pages["every page of the job:<br/>its words and rules"] --> w{"any words?"}
    w -- no --> none["counted and named:<br/>not read"]
    w -- yes --> price{"is a pound sign on it?"}
    price -- yes --> out["left out, not read; named, with<br/>the tags of ours it prints a size for:<br/>their sizes stay a question"]
    price -- no --> apart{"does a table say it is of rooms,<br/>finishes, revisions and such?"}
    apart -- "yes: that table" --> elsewhere["left out; named, when it prints<br/>sizes for tags of ours"]
    apart -- "no: the rest of the page" --> t{"a table or a card<br/>of tags and sizes?"}
    t -- "only a doubt, for<br/>a tag of ours" --> doubted["listed apart: the doubt<br/>goes with that tag's size"]
    t -- "a table that may go on from<br/>a page before, or rows of our tags<br/>or numbers under no headings" --> headless["the page alone is named:<br/>not read"]
    t -- "a door schedule numbered with no<br/>letter, under 'Door no', 'Ref' and<br/>such, one of them on a plan read" --> plain["its file goes to the inside doors;<br/>named, with its numbers"]
    t -- "the same, but under<br/>a bare 'No'" --> bare["not taken; the run asks<br/>if they are doors' numbers"]
    t -- no --> no["no schedule"]
    t -- yes --> ours{"is one of its tags<br/>on a plan read?"}
    ours -- no --> named["named: is a plan missing?"]
    ours -- yes --> copy{"the same tags and<br/>sizes as another sheet?"}
    copy -- yes --> one["one sheet, two places"]
    copy -- no --> sheet["a schedule sheet"]
    one --> sheet
    sheet --> size{"for one opening's tag:<br/>do the sheets print<br/>different sizes?"}
    size -- no --> use["that size"]
    size -- yes --> fit{"which widths agree with<br/>the opening as drawn?"}
    fit -- "one size" --> use
    fit -- "none" --> q["question: names the sheets"]
    fit -- "two or more" --> title{"does a title say inside<br/>doors, and the other outside?"}
    title -- yes --> use
    title -- no --> q
```

- **A page counts by what it prints, never by its name.** The table readers are the two we had: [`read_rows`](#outside-openings) and [`read_pages`](reader-doors.md#inside-doors). A page is a schedule sheet when they read a size on it for a tag that stands on a plan of this job. So every plan must be in the finder's config; a table whose tags are on none of them is named (it may be of steel, or of a floor not read).
- **A table of something else is not taken** (W1.446), though its tags stand on the plan and it prints sizes: rooms, finishes, revisions, radiators. It says so itself, in its title, in the heading of its tags, or in the heading of every size it prints
  (`opening_words.json`, `something_else`), and no word in it or above it is a window's or a door's (`ours`). A word of rooms or finishes alone is not enough: a window schedule may have both columns. The run names each such table that prints a size for a tag of ours. One with no title and no such heading ("Ref, Finish, Size") cannot be told from a window schedule, and is taken.
- **A door number with no letter ("101") counts only by its schedule** (W1.446). A plan is full of plain numbers, so one is never a tag by itself: the finder gets the plans' plain numbers apart from their tags, and holds them only against rows that the [doors' reader](reader-doors.md#inside-doors) read.
  Where that reader takes the table for a door schedule, the heading of the numbers is more than a bare "No", "Number" or "ID" ("Door no", "Ref"), and one of them stands on a plan, the file is listed for the inside doors, and the run names the page and its numbers, whether their sizes are read yet or not. Under a bare "No" the page is not taken, and the run asks whether these are the doors' numbers; one whose numbers are on no plan is named too. A table of levels, areas or prices is no door schedule, whatever numbers it holds. A window numbered with no letter is not seen (P1233).
- **A page that prints no size we can read and a doubt for a tag of ours** ("Q-01: to be confirmed", one side under words not known, or "existing"; `unsure` says what is a doubt) is no schedule sheet, and is not lost: it is listed apart (`doubted`), the run names it, and what it says goes with that tag's size.
- **A sheet is a page.** The same page again inside a joined set, with the same title, sizes, doubts and status words for the same tags, is one sheet. A file of door schedules is left out as a repeat only when its rows are the same word for word: the AI may still say what a heading means, and two files may differ under it.
- **A price** is a pound sign or "GBP" anywhere on the page, in a heading too (`opening_words.json`, `price`; `left_out`). It shuts its own page, never its file. A word such as "quote" or "price" shuts nothing: "Refer to the supplier's quote" stands on architects' schedules. On the 2,404 pages of the known jobs, 17 print money, all with a pound sign, and none of them is a drawing or a schedule.
- **A page left out is not read, and its sizes stay a question.** It is named, by file and page, never with an amount. The tags that it prints a size for, or that stand in a door schedule there, are named where they have a letter and stand on a plan; door numbers with no letter are not, as one may be an amount.
  A door or a window whose size stands on such a page alone has no printed size: the steps after it say so and ask, and put nothing in its place. A person cannot have such a page read yet: P1240.
- **A table that goes on overleaf with no headings of its own is not read here** (P1282). Reading it was built and taken out the same day ([ADR 0232](../../decisions/0232-a-pound-sign-shuts-its-own-page.md)). The page is named, by file and page alone, with no tag, size or word of it, and the run asks for its sizes. That is any of these:
  - a page whose first table starts with rows under no heading of a size, on the same uprights as a table of sizes on the page before, or some pages before with nothing but such pages between;
  - one with a tag of ours beside a size or a word of doubt, under no headings we can read;
  - one with a plain door number beside a size, one side of it or a word of doubt, under no headings we can read, after a door schedule with such numbers in the same file.

  A doubt that wraps over the page ("TBC") puts no doubt on the last row before it, as before: the page is told of, and the rest is #462. The [doors' reader](reader-doors.md#inside-doors) goes on overleaf as it did before; a page left out between two pages ends its table.
- **A file nobody may open** stands by name in `never_open.txt` in its own folder. Capital letters make no difference. It is skipped before it is opened, by the finder and by the two steps after it, from a list by hand and among the other plans too, and the run names it. A name there with no such file is said too. A file that cannot be read (damaged, or behind a password) is named, and the search goes on. Whether it is locked is asked first, and then only the PDF library's own errors count as "damaged": a bug of ours is no damaged file (W1.574).
- **The drawing picks between two sizes** (`pick`). The printed width must be within 15% of the opening as drawn (`OFF`, the limit [a single size](#outside-openings) is held against).
- **One rule over all:** any doubt on any sheet that prints the tag goes with the size, whether that sheet's size is used or not, and names its sheet: [when a printed size is unsure](#when-a-printed-size-is-unsure). A sheet that prints no size and no doubt says nothing; its status words ("existing") still count. Where the sheets differ and no size is held, the question on the sizes says which of them is in doubt, and why.
- **Every way the sheets can agree or not,** the same for two sizes on one sheet as for two sheets. "Held" is sure; "held, asked" keeps the size with its question; "asked" holds no printed size. Each row is a drawn case in `tests/test_sheets_that_agree.py`; one more test tries nine kinds of sheet three at a time.

  | The sheets print for one tag | The width drawn | Result |
  |---|---|---|
  | one size, once or on every sheet that prints one | fits, or not known | held |
  | the same, and some sheet has a doubt ("TBC", a word not known, a cell not read) | fits, or not known | held, asked |
  | one size, and it does not fit | fits not | held, asked: [a doubt on a size](#outside-openings), not a choice |
  | one sheet the width, another the height | fits | held, both together |
  | two or more sizes | fits one | held; the source says which sheet, and names every other size with its sheet |
  | the same, and any of those sheets has a doubt | fits one | held, asked |
  | two or more sizes | fits two or more, and the titles say inside and outside doors | held; the source says "by its title" |
  | two or more sizes | fits two or more with no such titles, none, or not known | asked: every size with its sheet, never the nearest |
  | the tag twice on one sheet, with two sizes | any | asked, whatever the other sheets print |
  | no size on any sheet | any | asked |

- **A structural opening wins over a frame or a leaf,** on one sheet or two, when that frame goes into it: no more than 10 mm larger and no more than 0.2 m smaller, each way. One on another sheet that does not is another size, and the drawing picks. The two limits are a guess. What is held says which size it is: the structural opening for the hole in the wall, and the frame beside it as the window's own (`size_of`, `frame`).
- **A title only breaks a tie:** one sheet's heading says it is a schedule of inside doors, the other's of outside ones, and both widths fit. The source says so. A finishes schedule, or "see the internal door schedule", is no such heading.
- **Inside doors** take their sizes from door schedules only, by the same rule (`pick_door`). Where nothing picks, no size of either file is held, and no rooms or fire mark they differ in. Where the drawing picks a leaf that both files print and they differ in the hole beside it, that side of the hole is not held, and the question gives both numbers; one that a single file prints is held, asked. A door schedule that prints no size for the tag still says its rooms and its fire mark. The order of the files decides nothing. A card, or another table, that prints a size for the same tag is held against it (`other_sizes`), hole with hole, leaf with leaf, a leaf or a frame with the hole it goes into: one that fits the door as drawn and is not the same is a question naming both, and the door schedule's stays, `assumed`; one that does not fit is another opening's. A doubt on a card that fits, or whose size is not read, goes with the door too.
- **No sheet wins by its date, its revision letter or "superseded".** Two issues that differ and both fit are a question.
- **A list by hand still works** (`schedules` in the sheets file). **Alone, it gives what it gave before there was a search, line by line** (W1.446): the pages are read as one sheet, by the readers' own rules, and nothing on this page of picking and doubts holds. With the finder's list (`found`) beside it or in its place, all of it holds.
- **A doubt is asked once.** An inside door's schedule page is read twice, by the doors' reader and by the reader of cards. The doors' reader says where on each page the rows it read stand, reading a file's pages in order (`read_doors`): a second page may not say "door", or have no headings, and read alone it is no door schedule. The reader of cards then reads the page without those rows (`rest_of`), so a card beside the table keeps its own doubt. The same page issued alone in another file counts as that page. A file is told by its whole path: two folders may each have a "schedule.pdf".
- **Known limits.** A page of a quotation with no pound sign on it is looked at like any other. Pages that are pictures are counted and named, not read. A new layout of table is not seen: "no schedule found" says how many pages were looked at. Where a schedule's heading names a leaf and words we do not know, the [doors' own question on headings](reader-doors.md#inside-doors) is asked for a found sheet as for a listed one.

The words files are read as [UTF-8 on every machine](code-guidelines.md#4a-text-files) (W1.487): read another way, a pound sign is not known and shuts nothing. Run by `proto/w1232/schedules.py`, once a job (what a plan prints: `plan_words.py`), before `doors.py` and `openings.py`; tests in `tests/test_schedule_sheets.py`, `tests/test_sheets_that_agree.py`, `tests/test_every_unsure_size.py`.

#### When a printed size is unsure

**One function says it for all three, `unsure` in `opening_schedule.py`** (W1.446), wherever the finder's list is given. It takes every sheet that prints the tag, from either reader, and gives every reason, with the sheet's name when there is more than one. A window and an outside door are one path in the code, so one column.

| Beside the size the sheet prints | Window, outside door | Inside door, its door schedule | Inside door, a card or another table |
|---|---|---|---|
| words we know, that name the hole | sure | sure | gives no size: held against the schedule's |
| words we know, that name the frame or the leaf, or nothing | asked: taken for the hole; on another sheet than the hole's, nothing when it goes in, else another size | the leaf: sure. A frame, or nothing said: gives no size, asked | as above |
| a word of doubt ("TBC") | asked | asked | asked |
| a word not known, beside the number or in the heading | asked | asked. A heading that names a leaf or a hole goes to the AI first, and is asked about also then | asked |
| what is not read ("1110 by site") | asked | asked | asked |
| a line under its row with no tag | asked | asked | asked |
| one side alone, under words not known that name the opening ("S.O. width, site") | asked | asked | asked |
| one side of something else ("Sill height") | nothing, unless that side of the opening is printed nowhere: then asked | asked: every cell of a door schedule must be read (W1.259) | nothing |
| the tag twice, with two sizes | asked, none held | asked, none held | asked; the schedule's stays |
| two columns that differ for one thing | two sizes: the drawing picks | asked, none held | two sizes: each is held against the schedule's |
| a word of status ("existing") | a question on the opening, not on its size | nothing: whether a door is new is asked of every one already | the same |

- **Where the doubt stands makes no difference:** on the sheet used, on one that agrees, on one not used, on one with no size.
  Two sets of exceptions, each because the sheet itself says it is of something else: on a sheet that names the hole in words we know, the words of its other sizes do not count (the [limit decided in W1.325](#outside-openings)); and a card whose size does not fit the inside door as drawn is another opening's by the same tag, with its doubts.
- **What the drawing says makes no difference to a doubt,** only to which size is held. A size held that does not fit the drawing is asked about by itself.
- **Cannot happen:** an inside door with nothing drawn: it is found by its swing or by the break in its wall, and both have a width.
- **The test goes through the whole table,** `tests/test_every_unsure_size.py`: every kind of sheet in every state, alone and beside every other, with a drawing that fits, one that does not, and none (26,775 cases). What is expected is worked out there from what was printed. Three sheets at a time are nine kinds in `tests/test_sheets_that_agree.py`.

### Roof lights (W1.419, element built, reader designed)

A roof light is a hole in the ceiling of the room it is drawn in. It cuts no floor. The BIM model can hold one now; no reading offers one yet and nobody is asked, so that ceiling is too large: 27.6 m2 on three of five known houses.

```mermaid
flowchart LR
    plan["the lines and words<br/>inside a held room"] --> box["code: the boxes drawn there<br/>(the one finder, W1.420)"]
    box --> c{"a candidate?"}
    c -- "a cross in it" --> id["ids K1 ..., a picture of each"]
    c -- "no cross, and a roof light's<br/>word or tag in it" --> id
    c -- "neither" --> drop["dropped, counted in the report"]
    id --> ai["the AI says by id: roof light,<br/>hole in the floor, a machine or furniture,<br/>something else, cannot tell"]
    ai -- "roof light" --> m["code measures the box"] --> add{"BIM model:<br/>may it be held?"}
    ai -- "cannot tell" --> q["one question,<br/>nothing comes off"]
    ai -- "anything else" --> no["not ours"]
    add -- Accepted --> hole["a hole in that room's ceiling"]
    add -- Refused --> q
```

**The three ways it is drawn** on the known sheets:

| How | Where seen | Candidate by |
|---|---|---|
| a box with both diagonals, mostly dashed | F-005 (6), F-009 (4) | the cross |
| a plain box, dashed or whole, with a word or tag in it | F-012 (3 large, 4 under 1 m2), P-003 (4) | the word; every box round it, each with an id: the AI says which |
| an oval with a cross in it | F-009 (1) | not found: the last step (P1130). Until then its cross, drawn whole, is a candidate with no box: a question |

- **The words only help to find a box; they never decide.** They are data in one list: roof light, rooflight, skylight, RL, RFL, with a number or none. A word with no box round it is a question: "a roof light is printed here and we found no outline".
- **What the AI is asked:** one picture a candidate, with the room round it, and its id. It gives a word of the closed list and no size. A machine with a cross on it, 0.6 x 0.6 m, is a candidate too; that is what the question is for.
- **What is measured:** the four corners of the box, on the plan. Least size offered: 0.3 m2. The smallest seen is 0.41.
- **The box is the glass, the kerb or the opening?** The plan does not say. We take the box as drawn, `scaled`, and the line says so.
- **Seen from two floors: start from the ceiling.** A light comes off the ceiling of the room it lies in, on the plan where that ceiling is the roof. The attic's plan may draw the light of the landing below again, and the
  landing's plan may draw one that is seen through the opening of the stair. So:
  - an **upper** light in a room with a ceiling always comes off that room; no doubt about a lower one keeps it on;
  - the **lower** one is the one in doubt. Where the two storeys are [laid over each other](quantities.md#by-place): clear of the floor above, it lies in a lower roof and comes off; under the floor above it never does;
  - under the floor above with none drawn at that place there, or partly under it: asked. Where the storeys are not laid: nothing comes off below, and one question gives its size and how many like it are drawn above.
- **In a space read as having no ceiling** (a stair, a void) nothing comes off, so it is asked about: the space may be read wrong. One F-005 light of 0.9 m2 is in a room in one reading and in such a space in the other.
- **When it is offered:** in `held.hold`, once every storey is held: only then is it known which ceilings are a roof. The add is refused on a closed storey today; the reader's commit opens it for ceiling holes alone.

**In the BIM model** (built, [the element](bim-model-inside.md#a-hole-in-a-ceiling), `CeilingHoleIn`):

- It belongs to a **room**, not to a ceiling element. So it does not wait for how a slope will be held: the BIM model holds no sloping ceiling yet (parked, P1060).
- Checked at the add: it lies in its room and over no other one. A box over a wall or in two rooms is refused, and that is a question. Over a stair or a void only what is ceiling comes off.
- `ceiling_area` takes it off as it takes a hole in the floor above, and every size comes off there. Which small ones stay in the list's line is [the standard's](measuring.md#holes): 1 m2 or less, inside, stays in.
- **In a sloping ceiling** the plan's size is less than the true one. It is held as drawn, `assumed`, with one question. No pitch is guessed. Once the slope is read, the true size follows from it.
- **Count and size stay available**, also under 1 m2: a roof light is work of its own. No line in the list yet, only a row (P1131).

**Tried on the known sheets**, with the finder alone and no AI (30 Dec 2026): all 10 crossed ones found on F-005 and F-009. F-012's three large ones are missed: the gaps between their
dashes are a little wider than the finder's 0.15 m. No wider number is chosen: the finder is to learn the gap from each line (W1.420, P1132).
The 10 found, and F-009's landing light drawn again on the attic, were offered to the BIM model by a trial script, in both readings: each lies in one held space and none is refused.

[ADR 0198](../../decisions/0198-a-roof-light-is-a-hole-in-its-own-room-s-ceiling.md), [brief](../../requirements/briefs/W1.419.md).
