# Ceiling heights and storey levels, off the job's sheets (W1.332)

**Purpose:** each room's floor to ceiling height, and each storey's floor level and floor to floor height, from the numbers the sheets print. Wall areas and
wall finishes wait for them ([the list, wall areas](quantities.md#wall-areas)).

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → [drawing reader, a whole job](bim-reader-job.md#5-heights) → **this page**. Code:
> `bim/reader/job/heights/`; run by a Claude session: `proto/w1332/`. Built on [the level finders](bim-reader-job.md#level-finders-as-built-w1230).
> Why: [ADR 0147](../../decisions/0147-ceiling-heights-are-picked-by-id-in-two-blind-looks.md), [ADR 0161](../../decisions/0161-a-level-is-a-ceilings-only-where-words-say-so.md).

## The picture

```mermaid
flowchart TD
    pdfs["the job's PDFs"] --> sh["sheets.py: by printed title:<br/>sections, ceiling plans, and any sheet<br/>that prints a ceiling height"]
    sh -- "left out, with why" --> out1["listed"]
    sh --> pr["printed.py: every printed number that<br/>may be a height, with an id:<br/>L level, V upright dimension,<br/>T text, N thickness in a note"]
    plan["each storey's plan"] --> rm["room_names.py: the rooms, RM1 ..."]
    pr --> ai
    rm --> ai{"the AI, a storey at a time, twice, blind:<br/>which id, less which ids,<br/>for which rooms"}
    ai --> chk{"labels.py: only known ids,<br/>only words of the closed sets?"}
    chk -- "no: asked once more,<br/>then the run stops" --> ai
    chk -- yes --> su["sums.py: code reads the numbers,<br/>does the sum"]
    su --> st{"settle.py: both looks<br/>the same, 10 mm?"}
    st -- yes --> wh{"a sum: does its first<br/>number stand in this room,<br/>or name this storey? A level:<br/>do words say ceiling?"}
    wh -- "yes, or no sum" --> h["a height, with sheet, page,<br/>printed words and the sum"]
    st -- "no; or two sheets<br/>disagree; or not printed" --> q["no number: a question,<br/>one a cause for the house"]
    wh -- "no" --> as["assumed, and a question<br/>that names both rooms,<br/>or both levels"]
    st -- "both: sloping or stepped" --> sl["said, and no number"]
    h & as --> on["hand_on.py: the file<br/>the list takes"]
    st -- "a storey's levels" --> lv{"floor_levels.py: do two sheets<br/>print it over 25 mm apart?"}
    lv -- yes --> q
    lv -- no --> on
```

Principles 3 and 4: code lists every number and does every sum; the AI says by id what a number is. It never writes a number.

**Not proven yet**: on five known houses the mark of 85% given is missed on two, a height was wrong with no question before the last mend, and each kind of wording is known from one house only ([result](../results/heights.md)).

## 1. Which sheets

A title is a short line. Read in this order:

| The sheet prints | It is | Why not the file's name |
|---|---|---|
| a title with "ceiling plan" or "RCP" as its last words; the line above it belongs to it | a ceiling plan, of the storey its title names; of every storey when it names none | a firm names files as it likes |
| a title "Section A-A", "Sections AA, BB", "Sections Sheet 1", "... & Section" | a section sheet | the same |
| a ceiling word beside a number of 1.8 to 6.0 m | a sheet that says a ceiling height: elevations and floor plans may | the same |

- A sheet whose titles say "existing" is left out. So is one with no number that may be a height, and no two levels a storey apart.
- **Copies:** two pages that share nine of ten of the larger page's lines, have one title and print the same heights are one sheet; the other is listed as its copy. Where their heights differ
  both stay, and where they have one title the prompt names the two as issues of one sheet (`near_copies`): code cannot say which is the later, so a room whose height differs is a question.
- Pages under A3 are reports and schedules: not looked at, and counted.
- **Limit:** a page that is a picture, or whose lettering is drawn as outlines, has no text: it is listed as "code cannot read it".

## 2. The printed numbers

| Id | What | Found by |
|---|---|---|
| `L` | a level: finished floor, ceiling, slab | the level finder |
| `V` | an upright dimension | the dimension finder |
| `T` | any other text with a number of 1.8 to 6.0 m, whatever its words: "CH 2400", "CH - 2400", "+2.400", "2400 floor to clg" | `printed.py`. Not a width, a size "x by y", a date, a sheet number |
| `N` | a thickness in a note: "15mm board" | `printed.py`, on section sheets |

- **No list of ways to write a ceiling height.** `T` takes every number that could be one; the AI says which is. On a section or a ceiling plan it needs no
  ceiling word. On any other sheet it does, else every plan's dimensions would come in.
- **A text with two numbers, or a note with two thicknesses, has two ids**, and the list says which is which (`the 200 mm of "..."`): with the words alone the AI took the board for the joist.
- **In which room a number stands** (`room`), by code: the nearest printed name of a room of this house. An upright dimension's name stands between its two ends, and no farther off than the
  dimension is long; a tag's within 12 letter heights. None there: no room. Code sees names, not walls, so a number just past a wall can be put in the wrong room.
- Ids carry the sheet: `S2.V3`. Beside each stand the words printed next to it, so a height keeps its own words.
- A number code does not find cannot be picked. The AI says so in `doubts`, and the room is "cannot tell".

## 3. What the AI says

One answer a storey, closed sets ([prompt](../../proto/w1332/prompts/heights.v3.md)):

| Said about | Words |
|---|---|
| a height `K1`, `K2` ... | `floor to ceiling`: one id; `ceiling level less floor level`: a level less a level, on one drawing; `height less thicknesses`: a height, or a level less a level, less the layers named |
| a room `RM1` | its ceiling: `flat`, `sloping or stepped`, `none` (a stair, a void), `cannot tell`; its `K`, or none; and `against`: another `K` that a sheet prints for this very room. By room, not by height: a garage's own section against the note for the whole floor asks about the garage only |
| `rest_of_storey` | the `K` that counts for spaces with no name printed, or none |
| the storey | the id of its finished floor level; the ids of floor to floor |

**Which rooms a height on a section is for.** The rooms it is drawn through, and the storey's others under the same floor and roof, unless a sheet shows them otherwise
(another number, a bulkhead, a slope, a step in the floor, a wing with its own roof). A part no section cuts and that has its own roof is not known.

## 4. The sums, and two looks

| Case | What comes out |
|---|---|
| both looks give a height, within 10 mm | the first look's: `dimensioned` when it is one printed number, `calculated` when it is a sum |
| the same, but in either look the height is a sum whose first number stands in another room, or in none we can name | `assumed`: the number, marked so and never sure, and a question that names both rooms |
| the same, but in either look it starts from a level, and no word says that one is the top of a room ([below](#a-ceilings-level)) | `assumed`, and a question that names both levels as printed |
| both say sloping or stepped | said by name, with no number |
| both say "none": a stair, a lift, a void | nothing, and no height for the whole storey either |
| both find nothing printed | no number; the cause "not printed" |
| the looks differ in any other way, or a pick is refused | no number; the cause "not sure" |
| a look names a height `against` a room's, over 25 mm away | no number; the cause "sheets disagree", with both numbers and their sheets |

A pick is **refused** when its words deny it ([below](#whose-words-are-they)), when the upper level of a
level less a level is a floor's, a slab's or the eaves', when the two are on two drawings, or when the sum is not 1.8 to 6.0 m, the range the BIM model takes.

<a id="whose-words-are-they"></a>
**Whose words are they** (`own_words.py`, W1.343). One rule: a number belongs to the words nearest it, in its own part of the text; and words that may be another number's can deny it, never clear it.

```mermaid
flowchart TD
    n["a number, picked as<br/>a room's height"] --> l{"its own words, or a heading's,<br/>say a limit or a range?"}
    l -- yes --> no["refused"]
    l -- no --> o{"its own words, or words in doubt,<br/>name another thing?"}
    o -- yes --> no
    o -- no --> c{"a ceiling word in the text?"}
    c -- "its own" --> yes["taken"]
    c -- "another number's,<br/>or in doubt" --> no
    c -- none --> b{"the words beside it, by the<br/>same rule: a ceiling's, and<br/>none say floor to floor?"}
    b -- "yes, or nothing said" --> yes
    b -- "floor to floor; or another<br/>thing, and no ceiling" --> no
```

- **Its own part:** between two numbers the words are parted at a comma or its like. With none, a text that starts with a number has its words after each number, and one that ends with a number has them
  before it. Else nobody can say whose they are. Where no comma parts them, what they deny they deny for both. In "2400 floor to ceiling, 2700 floor to floor" the 2400 is taken and the 2700 refused.
- **A limit is never a measurement**, whatever ceiling word stands with it, and goes into no sum and no storey's level either: min, max, at least, not less than, up to, "2300+", "2400 to 2700", also with words inside it ("2400 at eaves rising to max 2700"). It is the number's that it touches: in
  "ceiling 2400, min 2000 headroom" only the 2000 is a limit. One that touches no number and names no other thing counts for the whole text ("Minimum heights: ..."). "30 min" is a fire rating.
- **Another thing:** joist, rafter, truss, beam, purlin, slab, SSL, top of steel, floor to floor however it is written ("F.F.L. - F.F.L.", "ground to first"), storey height, a stair's rise, headroom, a head, sill, lintel, plate, eaves, ridge or parapet. A ceiling word does not clear it: "ceiling joists" is a joist. In a text whose own words for the number name nothing, such a word anywhere denies it.
- **Where a ceiling's level is asked for**, a floor's is another thing too: FFL, FL, SFL, "floor level", and in its own text any floor or storey ("First floor 2.700"). A ceiling word of its own clears that.
- **Refused is not forgotten:** a height named `against` a room's, whose text names a ceiling, still makes its question.
- **Both labels beside a dimension**, floor to floor and floor to ceiling: nobody can say which is its own, so it is a question. A joist or a truss beside it is a thing that stands there, not a height's
  label, and a ceiling's label still clears it.
- **Limit:** so a right height with both labels is asked about too (P570).

<a id="a-ceilings-level"></a>
**A ceiling's level** (`names_ceiling`, W1.351). A dimension runs to something that is drawn; a level can be anything's. So a level less a level is a sure height only where the upper level's own words say it is a ceiling, a soffit,
or the underside of a floor or a roof. Every word with it has to be one we know
(`KNOWN`: of, the, finished, first, floor, above ...): "U/S of roof upstand" and "duct soffit" are asked about. There is no list of things to rule out.

| The upper level's words | What comes out |
|---|---|
| its own say ceiling, soffit, or underside of the floor, storey or roof ("U/S of first floor 2.400") | sure, by the rules of this page |
| its own name nothing ("+2.400", "Level 2.400"), and every text beside it that names something, with no other number, says it | sure, the same |
| two texts beside it, and one names something else ("top of upstand" and "Ceiling"), near or far | `assumed`, and asked: nobody can say which is its label |
| its own name something we do not know ("top of upstand 2.400", a room's name), or no word says anything | `assumed`, and asked |
| another thing's, a floor's or a storey's: a floor's level less a floor's level is floor to floor | refused, as above |

- **Where the layers under it are taken off** (`height less thicknesses`), the upper level is what they hang from. So the same holds with other words: it is sure where they say a floor, a slab, a joist, a rafter, a truss, a purlin, a roof, or a ceiling, and
  nothing we do not know: "SSL 2.650" is, "toe of floor 2.400" and "+2.400" are assumed and asked.
- **Limit:** a room's name with the ceiling's word ("Kitchen ceiling 2.400") is asked about too: a question more, never a wrong height. "Soffit" alone may be the eaves' soffit outside; "CL" may be a cover's level. Both count as a ceiling's.

An answer with a word outside the closed sets stops the run, also when it is settled later from disk.

**Where a sum may start.** A height is sure when its number is printed for that room, or for the storey the room lies in. So a sum is sure only from a number that stands in this very room, or whose own words,
read together with the words printed beside it, name this storey and no other. Else the room's floor or ceiling may differ from the other's, and two looks can miss that together: it is `assumed`. A name that two rooms of the house have says not which, so it
is assumed too. **Limit:** one printed height, with no sum, still counts for the storey's other rooms by the rule of part 3; code does not check that.

**At most three questions a house**, one a cause, each naming its rooms by storey; a doubt about a storey's levels stands in it in words of its own. **Nothing is measured off a section** where no number is printed: that would be a
height at the drawing's scale, and is not built (P470).

**One storey, two levels** (`floor_levels.py`, W1.351). A look says a level is a storey's finished floor in three places: the storey's own floor; the lower end of its floor to floor; the upper end of the floor to floor of the storey below.
Where two of these stand on two sheets over 25 mm apart, it is a question with both levels and their sheets (cause "sheets disagree"), and neither that floor level nor a floor to floor that ends on any level said for that storey is handed on.
It is asked once: where only its floor level was "not sure", this question stands in for that one. **Limits:** the storey below is known by its name (ground, first, second ...), else only the storey's own places are compared; two sheets with two datums are asked about too; two levels of one sheet are not (a floor may step).

## 5. Handed on

`hand_on.py` writes, a storey: `by_eye`, the heights with their rooms; `assumed`, the same for those only assumed; `asked`, each question's cause, rooms and words; `ceilings` (sloping or stepped); `levels` (floor level, floor to floor). The run adds the house's name.
[The list takes the file by itself](quantities.md#from-the-heights-step), by house, storey and room name (W1.376, [ADR 0173](../../decisions/0173-the-heights-step-feeds-the-list-by-code.md)). The key `by_eye` is the old name: these numbers are code's.
Levels are used on any house, each with its sheet and page: decided by the manager, waiting for Florin ([ADR 0163](../../decisions/0163-how-high-an-outside-wall-is-taken.md)). The list takes them for [how high the outside walls go](quantities.md#outside-wall-area) and for the most a door in a wall can be.
A ceiling this step calls sloping goes on the list on any house too: the manager's decision (ADR 0173).

- A room goes by its printed name; two rooms of one name by a place in each, metres on the storey's plan, with the name beside it in `called`.
- **`printed`** beside a height names the rooms for which both looks picked it as one printed number, no sum; a storey's height names them too, and then `printed_called` holds their names where one goes by a place. Where the look at the rooms calls such a room's
  ceiling not flat, the list takes the height and asks ([wall areas](quantities.md#wall-areas), W1.366). A room that this step itself calls sloping, or is not sure of, has no height here, so its word stands.
- **An assumed height** stands in a list of its own, `assumed`, not in `by_eye`, and its rooms are in `asked` too: [the list holds it as assumed, with that question](quantities.md#what-the-step-asks) (W1.378).
- **A height for the whole storey** is handed on only where both looks say so and no space of the storey slopes, is asked about, or has no ceiling (a lift, a stair): the list would
  give it to that one too.
- **Each height has its basis**, `dimensioned` or `calculated`, its sheet and its page. A sloping ceiling has none: the looks do not say on which sheet they saw it (P751).

## Rules and tolerances

| Rule | Value | Why |
|---|---|---|
| a room is | 1.8 to 6.0 m high | `room_rules.ROOM_H_M`: the BIM model takes no other |
| two looks are the same | within 10 mm | half the mark of 25 mm; one level read on two drawings agrees to 10 mm |
| two sheets disagree | over 25 mm | a skim coat and a rounding are less |
| a tag's room name | within 12 letter heights | a tag stands under its room's name; a guess, no house tried it |
| a title | at most 6 words | a note that mentions a section is longer |
| copies | 90% of the larger page's lines; under that both stay | the title block's date and revision differ; a sheet dropped by mistake loses its numbers |

## Tests

`tests/test_heights.py`, on small made-up sheets: each way to write a height; what is no height; a sheet by its title; what is left out, and why; a copy; each kind of sum; each refusal; whose words are they; in which room a number stands; each row of the
table of two looks; a ceiling's level by its words; one storey's level on two sheets; one question a cause, and one about levels; two issues of a sheet; the hand-on read by the list's own code. `proto/w1332/score.py` compares a run with a sealed list made by eye.

## Code map

| File | What |
|---|---|
| `bim/reader/job/heights/sheets.py` | which sheets, which left out |
| `bim/reader/job/heights/printed.py` | L, V, T, N with ids, the words beside them and the room they stand in |
| `bim/reader/job/heights/labels.py` | the shape of an answer, and why one is refused |
| `bim/reader/job/heights/own_words.py` | what the printed words say about one number: a limit, another thing, a ceiling; is a level a ceiling's |
| `bim/reader/job/heights/sums.py`, `settle.py` | a sum from ids; two looks into heights, ceilings, levels and questions |
| `bim/reader/job/heights/floor_levels.py` | one storey's floor level, said on two sheets |
| `bim/reader/job/heights/hand_on.py` | the shape the list takes |
| `proto/w1332/heights.py`, `prompts/heights.v3.md` | the run: pictures with ids, two sessions a storey, the result |
| `proto/w1332/score.py` | the marks, against a sealed list |
