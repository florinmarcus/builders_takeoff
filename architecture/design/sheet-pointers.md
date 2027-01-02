# Notes that point to another sheet

> Where am I: [architecture](../ARCHITECTURE.md) → [discovery](discovery.md) → **this page**. **Designed, not built.** Ticket [#642](https://github.com/florinmarcus/builders_takeoff/issues/642). Why: [ADR 0280](../../decisions/0280-a-note-that-points-to-another-sheet-is-followed-to-its-end.md).

**Purpose.** A drawing says "refer to drawing 210 for wall types", or has a circle with "5 / 301" in it. On a large job most sizes, types and heights stand behind such a pointer. The tool has to go where it points, take what it promises, and say so where it cannot.

**The one rule: every pointer on a sheet we use comes to an end, and its end is told.** None is dropped, none is chosen in silence.

```mermaid
flowchart LR
    f[("the job's folder")] --> r["1. REGISTER<br/>each sheet: number, title,<br/>revision, what it shows"]
    r --> p["2. POINTERS<br/>found on every sheet"]
    p --> t["3. TARGETS<br/>each pointer tied<br/>to a sheet"]
    t --> g["4. REACH<br/>from the plans we measure,<br/>pointer by pointer"]
    g --> s1{"first stop:<br/>is this the set?<br/>these are missing"}
    s1 --> a["5. ANCHOR<br/>which wall, room or door<br/>the pointer is about"]
    a --> w["6. FOLLOW<br/>the reader for that subject<br/>reads the target"]
    w --> b[("BIM model:<br/>each fact with the way<br/>it came")]
    b --> d["draft: each pointer's end"]
```

## Words

| Word | Means |
|---|---|
| **Register** | every sheet of the folder that is current: number, title, revision, kind, storey, its drawings with their boxes |
| **Pointer** | a mark on a sheet that sends the reader somewhere else |
| **Target** | the sheet, drawing, table or paper it points to |
| **Subject** | what it promises there: a wall type, a height, a door's size ... a closed list |
| **Anchor** | what it is about here: a wall, a door, a room, a floor, or the whole sheet |

## The register

One line a page of the folder, whatever it is. It is a record that the later steps read, and it decides nothing about quantities.

| Field | How it is known | When it is not |
|---|---|---|
| file, page | the folder | - |
| number | the title block, by its label; with no label only where the file's name and the sheet agree, and it says so | "no number" |
| title | the title block, or the one line that code can tell is the title | "no title" |
| revision | the title block; in order with the others of that number | "none printed", or "not read": never the same word for both |
| kind, storey | the words of the title, from closed lists; else the AI, by the page's id | "not known" |
| its drawings, each with its box and name | title lines under drawings | the whole page is one |
| same sheet as | the same number and what is drawn: an older one, or a copy | - |
| how each was known | code, the AI, or the person | - |

**How a title block is read.** Code reads the one that has labels, where its shape is proved whole. **Any other it does not read by its shape**: a long title cut short, or the list on a cover sheet, looked right to every rule we tried. There code lists the texts of the page with their ids, and the AI says by id which is the number, the title and the revision, or "none", in two looks that do not see each other.

**Three words, the same for code and for the AI.** Reading it well is not enough: a small table of another drawing on the page reads as well as the page's own.

| The number, or the revision | Word |
|---|---|
| read, and the file's name or another sheet bears it out | "known" |
| read, by code from a labelled block or by two looks that agree, and nothing beside it | "read, nothing beside it" |
| not found, or the two looks differ | "not read" |

A title is never more than "read".

**The AI looks only where it is needed**: a folder may have 2,000 pages. First at the pages that the run uses, many in one question. Then, where a pointer finds no sheet and some pages are still "not read", at those, **before anything is called missing**. A page that cannot be opened costs its own line, and never the register.

**What it never does:** drop a page; pick one of two sheets with one number in silence; take a date for a revision; take a file's name alone for a number; guess a storey. An older sheet stays in it, with the one that took its place. A page with no words is in it as "not known". The same folder gives the same register, in any order of files.

## The forms a pointer takes

| Form | Looks like | What it gives |
|---|---|---|
| Note with a number | "refer to dwg A-210", "see 1234-AR-210 rev C for wall types" | number, perhaps a revision, a subject |
| Note with a title | "see door schedule", "as per section B-B" | a kind of sheet, or the name of a drawing |
| Detail mark | a circle or box, a number over a sheet number, often with a leader | drawing and sheet |
| Section or elevation mark | an arrow on a cut line, a letter, a sheet number | drawing and sheet, and where the cut lies |
| Tag | WT3, D07, C2 beside a wall, a door, a ceiling | a row in a key or a schedule |
| Continuation | "continues on 103", a match line | the next piece of the same floor |
| Note number | "see note 5" | a line in a list of notes, here or on the sheet of general notes |
| Paper | "see specification K10", "to engineer's details" | a document, or somebody else's |

Each form is **one finder in one file, in one list**; its words are data. A new firm's way of writing is a word in the data; a new form is a new file. A finder gives ids and places, and never says what it means for a quantity.

"This drawing is to be read with all relevant drawings" points nowhere. It is a form of its own, counted, and never asked about.

## Who does what

| Step | Code | The AI, by id | The person |
|---|---|---|---|
| Register | labels of the title block, the words of the title, revisions in order, copies | a sheet that code cannot name: kind and storey from closed lists | says yes at the first stop, or puts a sheet right |
| Pointers | the words and marks, each with its place | of a piece of text that code is not sure of: is it a pointer, of which form, on which subject | - |
| Targets | the number against the register | where the words fit no number: picks one row of the register, or "none" | picks where two fit |
| Anchor | the end of a leader, the nearest wall, the room round it | - | - |
| Follow | the row of a table by its tag, the length, the printed height | ties words of a key to a mark | settles what two sheets say differently |

The AI gives no number, no place and no sheet that is not in the register ([principle 3](../ARCHITECTURE.md#principles)).

## Tying a pointer to its target

The number on the note and the one in the title block are seldom written alike. So they are compared in this order, and the first rule that fits **exactly one** sheet holds:

1. The same, part by part: how the parts are joined, and capitals, do not count.
2. The note has only the last **parts** of the number, and one sheet of the register ends in just those. A part ends at a dash, a space, a stroke or where letters turn to digits: "210" is "1234-AR-210" and "A-210", and never "A-1210".
3. The same, among the sheets of the kind the note names ("structural drawing 210").
4. By its title: one sheet, drawing or table of that name, on this sheet before any other.

| What comes out | Then |
|---|---|
| one sheet | the target |
| two or more | never chosen: both are shown, and the person picks |
| none, and the folder has a numbered set | **missing** |
| none, and the sheets print no number we can read | "not told", with the note's words |
| the note names revision C, the folder has D | D is used, and it is said |
| the note names C, the folder has only B | B is used, in doubt: an older one than the note asks for |

A file's name is a witness beside the title block, and never stands alone against it.

**What bears out a number that was only read**: the file's name; a list of drawings on another sheet that gives this number with this title; or a mark that prints the title of the drawing it points to, and that title stands on the target. **A drawing with the same mark alone does not**: nearly every sheet of details has a 5, so "5 over 301" would fit a sheet misread as 301. Without one of the three the tie is made, keeps the words "read, nothing beside it", and every line that stands on it says so, in doubt.

## Reach: which pointers matter

A large set has hundreds. They are followed **from the plans that are measured**, outward, as a person would leaf through it.

```mermaid
flowchart TD
    plan["the floor plan<br/>we measure"] -->|"wall types"| key["key of wall types"]
    plan -->|"D07"| sch["door schedule"]
    plan -->|"section A"| sec["section"]
    sec -->|"5 / 301"| det["detail"]
    key -->|"see general notes"| notes["general notes"]
    plan -->|"drawing 215"| miss["NOT IN THE FOLDER"]
    site["drainage plan"] -.->|"40 pointers,<br/>none of them ours"| far["counted, not asked"]
    classDef m stroke-dasharray: 5 5
    class miss,far m
```

- Each pair of place and subject is visited once, so a circle of sheets that point at each other comes to an end.
- What the person said is not their work is not followed. It is counted.
- Pointers that are not reached are counted by sheet on the register, and nothing more is asked.

## The life of a pointer

```mermaid
stateDiagram-v2
    [*] --> found
    found --> general: points nowhere
    found --> notReached: on a sheet we do not use
    found --> tied: one target
    found --> several: two fit
    found --> missing: not in the folder
    found --> notTold: cannot be tied
    found --> elsewhere: a paper, or another firm's
    several --> tied: a person picks
    missing --> tied: the sheet is given
    tied --> used: a fact came from it
    tied --> agrees: it says what we had
    tied --> differs: it says something else
    tied --> empty: nothing on that subject there
    tied --> noReader: we do not read that subject yet
```

`found` = the sum of all the ends. A test holds that for any folder, in any order and with any file names.

## Following

**One list: a subject, and the reader that knows it.** To add a subject is one line here and one file.

| Subject | Reader | Built |
|---|---|---|
| size of an inside door | `door_schedule.py` | yes |
| size of a window or an outside door | `schedule_sheets.py`, `opening_schedule.py` | yes |
| height of a ceiling, level of a floor | `heights/` | yes, and no run calls it by itself |
| which walls are new | the key of colours, #603 | being built |
| type and make-up of an inside wall | #635 | no |
| how high an inside wall goes | #635 | no |
| ceiling by its code | #587 | no |
| make-up of a floor | #326 | no |
| a detail | none | no: told as "not read by the tool", with its sheet |

Each has the same shape: given the target's box, the tag and the scale, it returns facts, or nothing and why. It does not know who sent it. So the same reader serves a pointer and a sheet that a person named.

**What a fact carries.** The way it came: "wall type 3, by the key on 210, as the note on 101 says". `Source` in the BIM model gets a field for the sheets on the way. The validator refuses a fact whose way names a sheet that is not in the register.

**Where two sheets disagree**, no fixed rule picks one: the tool works out which is right, and why, and asks what the drawings cannot tell: [two sheets that disagree](two-sheets.md).

## What the person sees

| The person says | For what they spoke of | For all the rest |
|---|---|---|
| nothing | each pointer ends as code left it; what is missing stays missing, in doubt | the same |
| "these sheets are right" | the register stands | pointers are followed as told |
| "215 is this file" | tied, and followed | as it was |
| "215: I do not have it" | told on the first sheet, with what hangs on it; not asked again | as it was |
| "not my work" | not followed, counted | as it was |
| picks one of two | that one | the other is told beside it |

An answer never takes a number away that "I do not know" would have kept.

- **First stop**: the set in one table, a sheet a line: what it is, and whether it is used. Then **one** question for all that is missing, the dearest first: "Your plans point to 4 drawings that are not here. 215, wall types, from 3 places on the ground floor."
- **Second stop**: on the floor's picture a mark where a pointer could not be followed.
- **Draft**: a sheet "Where your drawings point" with each pointer reached: from where, its words, to what, its end, and the lines that stand on it. The first sheet has the counts, and what is missing grouped by the sheet pointed to, the dearest first, never note by note. A pointer that cannot be tied never stops a job.
- **A line that waits for a missing sheet is in doubt**, and says which sheet.

The words of a note stay in the job's own folder. The status file and the log get ids and counts only: a note may hold a name.

## Where the code goes

| Part | Place | From |
|---|---|---|
| Register | `bim/reader/sheets/` | `title_block.py`, `titles.py`, `revisions.py`, `drawing_list.py` on `claude/saved-bim-w1.287-folder` |
| Finders, one file a form; their words | `bim/reader/pointers/` | new |
| Tying, reach, anchor | the same, a file each, pure functions | new |
| The list of subjects and readers | `bim/reader/pointers/follow.py` | the readers stay where they are |
| First stop, the draft's sheet | `bim/run/`, `bim/draft/` | `left_pages.py` ("Pages not used") goes into it |

`bim/reader` knows nothing of the run. The register is one record that all steps read: today the first stop, the title rules of the heights and the search for schedules each name sheets in their own way, and those three go into it.

**What the saved branch taught**, on ten practice jobs of 7 to 2,306 pages: nothing of 17,635 files, pages and drawings was lost without an end; 14 to 15 of 20 known floors came on the sheet a person had picked, and no wrong sheet went by unasked. But most floors still needed a yes, and the code never passed its review. It is brought over part by part and read anew, not merged.

## How it is proved

| Mark | How | A miss |
|---|---|---|
| Every pointer has one end | drawn folders at random: any order, any names, circles, copies, revisions | stops |
| Pointers found | on the plans of each open job somebody who did not write it lists them first, sealed; then net and gross, by form | told, by form |
| Tied to a wrong sheet with no word | the same list; drawn: "210" asked for, only "1210" there: missing | stops, at one |
| Called missing and it is there | the same list | told; each is looked at |
| Facts that came by a pointer | against our own measure: wall types, heights and door sizes, net and gross by house, before and after | the gross of all goes up: stops |
| With a folder that has no pointer | every known house | 0 different |
| Time | the largest practice folder | told |

Jobs of more than one architect, and the large one among them: how a note is written is habit, and one office's habit proves nothing for the next.

## The order of building

Each step is whole by itself and stays; none is a stand-in for a later one.

1. **The register**, and the first stop shows it (#325).
2. **Pointers found, tied, reached and told** (#642).
3. **Following, with the readers that are there**: doors, windows, heights.
4. **Anchors**, so that a fact goes to its wall and not to its floor.
5. **[Two sheets that disagree](two-sheets.md)**: needs the anchors, as only what is said of one thing can disagree.
6. **New readers**: wall types and wall heights (#635), ceiling codes (#587).

## Limits we know

- A scanned sheet has no words that code can read: said at the register, and its pointers are not found.
- Lettering that is drawn as lines: the same.
- A detail is opened for the person, and not measured.
- A paper, as a specification, is named as the target and not read.
