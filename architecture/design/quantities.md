# The list: quantities of a whole job, read from the BIM model (W1.284)

**Purpose:** what the list holds, where each number comes from, and what makes a line a question. Run on six real jobs with no answers given:
[how far off, house by house](../results/first-lists.md#whole-houses-beside-our-calibrated-take-offs-w1294-28-dec-2026).

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → **this page**. Code: `bim/joblist/`. Reads:
> [bim-model.md](bim-model.md), [rooms and inside doors](bim-model-inside.md). Where each thing starts and stops, beside NRM 2: [how we measure](measuring.md).

## The picture

```mermaid
flowchart LR
    r["one reading of each storey<br/>+ a look at other sheets<br/>+ the estimator's answers"] --> h["held.py: one BIM model,<br/>through the validator"]
    h -- "numbers" --> l["lines.py: one line a quantity"]
    nr["nrm.py: which holes stay in<br/>(NRM 2 3.2.1, 28)"] --> l
    h -- "all not sure, not held,<br/>or possibly there" --> d[("doubts.py: one table<br/>kind, about, what it can change")]
    d --> l
    l -- "state = the doubts<br/>that reach the line" --> c["compare.py: the same for<br/>reading 2; its doubts and<br/>every difference go on too"]
    c --> q["quantities + questions"]
    n["needs.py: what a house needs"] --> nm["not measured, and why"]
    q --> dr["the draft take-off<br/>bim/draft/"]
    nm --> dr
```

Principles 1, 2, 4 and 7. `lines.py` reads only a `BimModel` and its doubts; the rule on holes is handed to it, and with none every hole comes off.

<a id="doubts"></a>

## Doubts

A doubt has a **kind**, what it is **about** (elements, a whole storey, or not known) and its words. The table `doubts.KINDS` says once, for each
kind, what it can change. No code reads a question's words to know what it does, but for one table, `READER`, that turns a saved
reading's words into kinds. Words we do not know may change every area and length.

| Kind of doubt | Examples | Can change |
|---|---|---|
| what a thing is | finish, wall type, a name, more names in one space, what a screen is made of | nothing: its number stands beside the line |
| where a room ends | a side our code drew, two spaces with no wall between them, a printed area against the measured one | floor, ceiling, skirting |
| a hole not taken off | stair, lift or void printed in a room, with no outline and no size read; [a crossed box](bim-reader-job.md#second-space) the reading takes for a void (W1.336); a hole we could not place | those, and the ceiling of the room under it |
| a ceiling nobody drew flat | no section, no answer | ceiling; the walls under it |
| where a wall stops | inside walls taken to the ceiling's height | both areas of the storey's inside walls |
| the same, and some walls wait for a height | the rooms beside a wall differ in height, one has none, or one slopes | the same; the length stands, and carries the question |
| a height nobody gave, a ceiling known to slope, a stair | | the total of the room walls: more may be there |
| a wall not sure | an open end; outside walls that do not meet | that wall's length; skirting along it |
| a wall taken to [run on through an opening](bim-reader-job.md#on-through-an-opening) (W1.356) | the reading saved it as assumed; it is held so, with the reading's own question | that wall's length and areas, and all that stands along it |
| a wall thicker than a new one can be (W1.299) | up to 1,000 mm is held while nobody has said new or existing; over 600 mm it is asked about by itself: is it a wall? "No" [takes it out](questions.md#a-wall-that-is-none) | every length and area of that wall, and what stands along it. The room's own floor line does not carry it, the floor total does |
| a wall [slightly uneven](bim-model.md#a-slightly-uneven-wall), held as assumed (W1.346) | 8 mm thicker at one end. Asked in the BIM model's own words, once a storey, also when the saved reading has it | every length and area of that wall, and of the rooms it is a side of, floor lines too |
| a wall [a hair outside its range](bim-model.md#inside-the-drawings-own-noise), held as assumed (W1.354) | 49.7 mm where 50 is the least, on a grid of 0.5 mm. The same question as the uneven walls' | as for an uneven wall |
| a wall left out, as the estimator said it is none (W1.319) | the rooms beside it were found again | nothing while they hold; it is said on their lines |
| a wall found, not held | refused by the BIM model | the rooms beside it; the wall length |
| a room found, not held; a space in no room; a storey with no room; [a stair that nothing shows](#what-each-line-is) | | the totals |
| a door not sure | two tags, no swing, a size guessed, no width; not the same in the second reading | its count; skirting on both sides; the floor in the doorways |
| sizes the door schedule itself leaves in doubt, for one cause on two doors of a storey or more (W1.316) | "TBC" printed beside each size | the count of each of those doors; skirting on both sides. One question about them all |
| a door or swing found, not held; a swing the AI says is no door in the wall code gave it, with no place standing where else it may shut (once, where no lost door or loose tag is asked about within 0.75 m); a tag with no door; a door the second reading alone has | | the count; skirting on both sides, or the storey's total when it has no place |
| the floor check fails, or cannot run | rooms and walls over 2% off the space inside the outside walls; outside walls that do not close | floor and ceiling totals. Never asked: on the first sheet |
| the two readings differ | over 2% apart and by enough to matter, or in one only | that line |

**The one rule.** `Line.basis` alone decides a state: a line is a question when a doubt that can change its item reaches it, and "said" when answers settled them all. `lines._reached` says which
lines those are: the ones on the elements the doubt is about; and the total it would add to, when more may be there or the element has no line.
**Clear** does not mean checked.

**No doubt is lost (W1.308).** A void's question stands in for no other doubt of its room ([W1.349](bim-reader-job.md#second-space)). Every doubt stands on a line or on a total; one that changes nothing names a line (`named_on`). A glass screen, in no wall length, is named on the lengths of its storey's walls. **A known gap:** a room
assumed for two reasons, of which only one can change the floor, shows that one alone on its floor line; answered, the floor is clear (P611). By design on none:

| Kind | Why |
|---|---|
| is it all new, which finishes | asked [once, for the whole job](questions.md#the-order) |
| something given that had no effect | it tells us, and asks nothing |
| a stair's size, a storey's heights, while no height is given | no room wall area is there to doubt: both are needs on the "not measured" page |
| a question of the reading about a space held as a stair | that space has no line. **A known gap** (P359): the words are seen by nobody |

**A total is never better than its worst line.** `with_totals` works each out from its lines; a doubt of its own stays on it, and the house
takes its storeys' too. A room listed apart is in no total, only named; its doors and walls stay in their counts, and the line says so.

## By place

`places.py`: rooms, doors and storeys meet by where they stand, never by a wall's id. A door comes off **each side of a room its hole faces**: one
room on both sides loses it twice; a wall read as two leaves makes no difference. Two storeys are laid over each other by the move that puts most
corners of the outside walls on one another; too few, or two moves as good: a question.

## What each line is

| Item | How it is worked out |
|---|---|
| Floor area, by room and in total | inside the room's outline, to the wall faces as drawn, less the holes in it, [but for a small one inside](measuring.md#holes), and the line says which and why. With a side in doubt: still our outline, assumed, with its question. A printed area is [a check and a note](bim-model-inside.md#a-print-larger-than-its-space): both areas are on the line |
| Ceiling area, the same | less the holes in the floor above, by the same rule; all open: no line, but named |
| Room perimeter less doors (for skirting) | the sides along walls and boxings, less the doors. No glass screen, no open side. A door of no known width: no line, but the room is named |
| Inside doors | counted by leaf, leaf size and fire rating; those in doubt on a line of their own. With no leaf read, the hole, and where its size is from: as the schedule prints it; the same, in doubt, and the question says why; or as drawn, with no printed size **read**. The list never says that a size or a height is not printed: we may not have read it (W1.308) |
| Floor in the doorways | under the inside doors, [the hole's width by the wall's thickness](measuring.md#doorway): one line a storey, in no room and no total. Doors of no known width are not in it, and it says how many |
| Outside doors | counted by the hole the schedule prints for the tag, as [the inside doors' step](bim-reader-job.md#inside-doors) saves them. Those [the openings' step](#windows) found go the same way |
| Windows; open ways in an outside wall | the same, by the size of the hole, [where they were read](#windows). One with no size is a line of its own, by its tag, or by its place |
| Inside walls, length | along the middle, openings not taken off, by drawn thickness: under 60, 60 to 120, 120 to 200, 200 to 280, 280 mm and over |
| Inside walls, area of one side, two lines | the length x the walls' height: openings left in; and less those of known size |
| Room wall area, less its doors, by room and in total | the sides the skirting runs along x floor to ceiling, less the doors on them, and less the windows where they were read. One with no size read stays in, and the line names it |
| Outside walls, length | along the middle of the closed ring; with no ring, the walls added up |
| Outside walls, round the outside | the ring moved out by half the thickness; with no ring, not measured |

Skirting, room walls and net area all lose what a door in doubt may take.

Only questions: a stair or void, a space under 0.25 m2.

<a id="windows"></a>
### Windows and outside doors on the list (W1.368)

[The openings' step](bim-reader-job.md#outside-openings) looks once at each plan and saves what it finds in the outside walls (`openings.json`). `bim/joblist/openings.py` puts that into the BIM model. With no such file the list is as it was, and says that windows are not read.

```mermaid
flowchart LR
    f[("openings.json")] --> same{"the same place,<br/>or the same loose tag?"}
    d[("doors.json:<br/>doors in outside walls")] --> same
    same -- "in both: one opening,<br/>the doubts of both" --> w{"an outside wall held<br/>at its place?"}
    same -- "in openings.json only" --> w
    same -- "in doors.json only" --> old["held as before, and asked:<br/>the openings' step found none here"]
    w -- yes --> add["add_opening:<br/>BIM model validator"]
    w -- no --> lost["not counted: a question,<br/>with its tag and place"]
    add -- "too tall for its wall" --> noh["held without its height; its line<br/>keeps the size; asked"]
    add -- "refused" --> lost
    add --> line["a line by kind and size, the tags in its note;<br/>no whole size: by its tag or place"]
    add -- "width and height known" --> off["off the walls of<br/>the rooms it opens to"]
    noh --> named["left in the wall area,<br/>by name, and asked"]
    add -- "no height" --> named
```

- **One look, both readings.** The step runs once a floor, on the first reading's walls. Like a thing read by eye it is given to both readings, and each opening goes on the outside wall that stands at its place, whatever that wall is called. A reading with a file of its own keeps it. One with no tag is named by the place the step gives it, so its name is the same in both.
  So the two readings do not check it: a line that rests on an opening only this step found is marked as read by eye, says "looked for once", and is never clear. A second look is parked (P700).
- **At a wall's end:** one that runs past it is moved in by at most 150 mm, as the doors are (`door_offer.offset`); further is refused, and asked.
- **Found by both steps:** the openings' step says what it is and where. A side of the size it did not read off a schedule is taken from the other step, where that has it. Two printed sizes over 10 mm apart, or a door in one and a window in the other: a question. A loose tag's doubt about its place goes once its door is found; one about its size stays.
- **What comes off:** the hole's width by its height, up to the ceiling, off each room it opens to. An outside door and an open way also come off the skirting, as every outside door does; a window never does. The outside walls' own area is another piece (W1.363).
- **One cause, one question:** a cause that several openings share is asked once, with all of them. No height read is one question a storey.
- **Never dropped:** what is not held (a curtain wall, ends not found, no wall there), a tag at no opening, and the questions of the storey and of the job each stand as a doubt. Roof lights are counted by their tags only: they are named on the "not measured" page, with sills and lintels.

<a id="who-is-this-opening"></a>
**Who is this opening?** An opening is a place on the plan. Its tag is something printed beside it, never who it is: two doors may print one tag, and one door may be read with two. "The look" is `openings.json`; "the doors' step" is `doors.json`.
`openings.who` gives the id of what the sheet names by a tag alone; `questions.place` and `answers` go by the id, never by a tag or an id read back out of a sentence.

| | What was found | Who it is | What is held | The question | What one answer settles |
|---|---|---|---|---|---|
| 1 | by both, one tag | the doors' step's id, so that answers saved before still fit | one, with that tag | the doubts of both | that opening |
| 2 | by both, a tag in one only | the same | one, with that tag | the doubts of both | that opening |
| 3 | by both, no tag | the same; its line names it by the look's place | one | the doubts of both | that opening |
| 4 | by both, two different tags | the same | one, with the look's tag and size | "our two looks read two tags at it", with both | that opening |
| 5 | one tag at two places | each its tag and its place | two, one line, the tag twice | each its own | the one asked about |
| 6 | not held, with a tag | the look's id | nothing | is there one here that we do not list? with the tag | that one |
| 7 | not held, no tag | the look's id | nothing | the same | that one |
| 8 | a tag at no opening | the tag and its place | nothing | the same, with the tag | that tag, at that place |
| 9 | a loose tag of the doors' step, its opening found by the look | the tag, as in 1 | one | the doubt on its size; the one on its place goes | that opening |

- **Found by one step only:** that step's own id; for an outside door the doors' step knows by its tag alone, the tag, as in rows 1 and 5.
- **An answer saved before** names a door by its tag alone (`tag D9`). It is taken where that tag stands at one place. Where it stands at two it fits neither, and both are asked again. Before W1.368 both doors had that one id, and one "No door there" took both off the list.
- **A tag may look like an id of ours:** W1 is a window on the sheet and a wall to us. Ids of ours are left out when the words of two doubts are compared; a printed tag is kept beside the words (`Doubt.who`), so W1 and W2 stay two.

**A stair we did not find** (W1.305). Of several storeys, one where no space labelled a stair is held as one (a riser, a lift or a void is none) still has one somewhere, counted as floor. Its doubt goes where the drawing says it can be:

```mermaid
flowchart LR
    no["no stair held<br/>on this storey"] --> w{"a room whose label or<br/>printed words say stair?"}
    w -- yes --> r["that room, its total,<br/>and the ceiling under it"]
    w -- no --> c{"a corridor, hall or landing,<br/>by label or printed name?"}
    c -- yes --> h["each of them, but for one with<br/>its hole known; the same"]
    c -- no --> t["the storey's totals alone, and<br/>the ceiling total under them"]
```

**Known limits.** A stair in a living room with no word: that room's own line is too big by the stair and says nothing. The doubt stands on a corridor, hall or landing if there is one, else only on
the totals. A note about a stair, or the name of a cupboard under one, printed in another room than the stair: the doubt stands there, not on the hall. Treads and arrows are not looked at.

<a id="wall-areas"></a>

## Wall areas (W1.293, W1.295)

A wall has an area only where someone read a height on a sheet and gave it. None given: no area, and one question a storey.
On any house, a storey's or a room's height is read by eye with its sheet, page and printed words: two blind readings that agree, or marked as one reading. The code does not check
that yet; it is written with the source. A step of the reader now writes them in this shape, off the numbers the sheets print: [heights.md](heights.md) (W1.332).

```mermaid
flowchart TD
    given["height read on a sheet<br/>metres, sheet, page, printed words"] --> of{"of what?"}
    of -- "floor to ceiling:<br/>a storey, or rooms named" --> room["RoomIn.height<br/>a room's own wins"]
    of -- "the inside walls'<br/>own height" --> wall["WallIn.height"]
    room -- "no wall height given" --> each{"wall by wall: the rooms<br/>on its two sides?"}
    each -- "all one height,<br/>all flat" --> wall2["WallIn.height, assumed"]
    each -- "they differ, one has none,<br/>or one slopes" --> wait["this wall waits: no area,<br/>named on 'not measured'"]
    wall2 --> ask["one question a storey: do<br/>the walls stop at the ceiling?"]
    wait --> ask
    room --> rw["room wall area"]
    wall --> iw["inside wall area"]
    wall2 --> iw
```

- **The one assumption**: an inside wall with no printed height of its own stops at the ceiling ([ADR 0128](../../decisions/0128-an-inside-wall-stops-at-the-ceiling-until-answered.md)). Marked as assumed, one question a storey.
- **Walls wait one by one** ([ADR 0129](../../decisions/0129-inside-walls-wait-for-a-height-one-by-one.md)). A side with no listed room (a shaft, a stair, the outside) says nothing; a wall with none on either side goes by all
  the rooms of its storey. The area line holds the walls with a height, and says how many metres of its group wait: the two add up to the length line.
- **While a wall waits, no answer settles the storey's question**: it is written down, and the lines stay a question.
- A height is shown to the millimetre, as printed.
- **Known size**: width and height both read. The rest is left in, and the line says how many. A door taller than its wall is counted, asked about, and
  comes off no wall.
- **No room wall area**: under a ceiling known to slope, in a stair, or where the floor above is all open. The total says more may be there.
- A room's side along a wall lower than the ceiling goes to the top of that wall. Both sides of an inside wall are in the rooms' areas; its own lines are one side.
- A height under 1.8 or over 6.0 m is not used, and said. Two heights for one thing stop the run.
- **Known limits**: where [the openings' step](#windows) was not run, a room's outside walls still hold their windows (the line says so); the walls beside a hole in the ceiling stop at the ceiling (P344);
  a room found and not held says nothing, so the wall beside it goes by its other side.

<a id="read-by-eye-from-another-sheet"></a>

## Read by eye from another sheet

What a look at another sheet finds goes in through the validator as `Basis.BY_EYE`, with the sheet, page and what
was seen. It is a known exception to principle 3. **Storey and room heights: allowed by Florin on any house** ([ADR 0131](../../decisions/0131-heights-read-by-eye-on-any-house.md)). **The rest (holes, bays, ceilings,
levels): a trial for the F-007 list only, not approved** ([ADR 0121](../../decisions/0121-a-first-whole-list-on-a-known-house-before-heights.md), point 4).

`Level`: a storey's floor level. `Ceiling`: named rooms are flat, or not. `Height`: [floor to ceiling, or the inside walls' own](#wall-areas). `Bay`: the straight wall across a bay becomes five, and the room runs into
it. `Hole`: [a hole in the floor](bim-model-inside.md#a-hole-in-a-floor), its two printed sizes laid from a corner of the room; if it reaches past the walls round that room it is refused, and a question.

<a id="questions-put-to-the-estimator"></a>

## Questions put to the estimator

Which questions, in what order, and what an answer does: [questions.md](questions.md). Below, those written by hand for one job. Until an answer comes the list stands on a named guess and its lines say they wait.

| Kind | Choices, and what the code does |
|---|---|
| `skirting` | every room; not the wet rooms (left out by name); nor behind units (the line stays a question) |
| `apart` | the room is in the totals; listed apart; or in, without skirting |
| `split` | one line; or two rooms, parted by a straight line from a corner; an area printed for the whole is checked against their sum |
| `ceiling` | flat; or sloping: its area is a question |

- **The scale** in HOUSE.json must be the one each reading was measured at, or no list is made. A scale taken from the user's setting, or a paper size
  nothing could check, stands on the first page, once for each sheet it was read from, with its storeys ([the rule](bim-reader-job.md#page-scale)). A drawing whose scale nobody knows: no list.
- A "do not scale" note is [no question](measuring.md#do-not-scale). A HOUSE.json that still holds the old question about it (`scaling`) is read without it.
- An answer goes into an answers file, never the list; one command makes all again: `proto/w1272/house.py HOUSE.json OUT ANSWERS.json`.
- A name that two rooms have stops the run, as does an unknown storey.
- One that changes nothing says so. Kept outside git: the answer and its date. **Never who.**

## Two readings

`compare.py` pairs rooms when they share over half of each, other lines by name. A line is clear only when **both** readings bear it out: over 2%
apart ([and by enough](questions.md#one-cause-one-question)), in one only, or in doubt in the second reading makes it a question. The list prints reading 1.
**Doors are compared one by one**, never by how many: each with the one in its place, within 0.3 m. In one reading only, or with another tag, size or fire rating, is a
doubt on that door.

**The floor in the doorways** is asked about by itself only for what no question on a door explains (`compare.doorways_apart`, W1.327). An answered doubt on a door silences no other cause:

```mermaid
flowchart LR
    d["each inside door"] --> b{"in both readings,<br/>as an inside door?"}
    b -- no --> out["left out: asked<br/>at the door"]
    b -- "yes, another width<br/>is asked about" --> w["the first's width by<br/>each reading's wall"]
    b -- "yes, the same" --> s["each reading's width<br/>by its own wall"]
    w --> c{"the two sums over 2%<br/>and 0.05 m2 apart?"}
    s --> c
    c -- yes --> q["the line is a question<br/>of its own"]
```

"The second is right" then takes the second's walls and holes, with the doors that differ as the first has them.
Two cases have no door question that reaches this line, so they count as a difference: the second reading has no width at all on the storey, and a door it has in an inside wall that the first has in an outside one.

## Not measured, NRM and the `takeoff/` file

`needs.py` lists what a house needs. Each is met by a line, or stands on the "not measured" page. Never a 0.
`nrm.py`, a table: inside doors NRM 1 2.8.1, outside doors 2.6.2, both counted; inside walls with their openings 2.7.1; room walls 3.1.1, where NRM 1 leaves
doors in, so the line says how much came off. `nrm.HOLES` is NRM 2's rule on [holes in floors and ceilings](measuring.md#holes). Less their openings has no NRM 1 code; its NRM 2 section is 14 or 20, by what the wall is made of. Nothing else has an NRM 1 code yet.
The lines go on, by NRM 2 work section, to the [draft take-off](draft.md). They do not fit the [review file](review-file.md#does-the-draft-fit) (P320).

## Tests

`tests/test_joblist_doubts.py`: each doubt, and that each kind stands on a line; 40 houses drawn at random. `tests/test_joblist.py`: numbers, answers, the command.
`tests/test_joblist_windows.py`: windows and outside doors, each sum by hand. `tests/test_joblist_doorway.py`: the floor in the doorways, each sum by hand. `tests/test_joblist_heights.py`: wall areas, each sum by hand. `tests/test_joblist_holes.py`: holes by size and place, the ceiling under a stair, a lift or a void, old answers.

## Code map

| File | What |
|---|---|
| `bim/joblist/held.py`, `doubts.py`, `places.py`, `lines.py`, `compare.py`, `needs.py` | as above |
| `bim/joblist/openings.py` | windows, outside doors and open ways, from `openings.json` |
| `bim/joblist/by_eye.py`, `asks.py`, `nrm.py` | read by eye; questions; NRM 1 sections and NRM 2's rule on holes |
| `bim/joblist/questions.py`, `answers.py`, `no_wall.py` | [questions.md](questions.md) |
| `proto/w1272/` | scratch: run, checks, workbook, marked plans |
| `proto/w1294/match.py` | scratch: which calibrated line each line stands beside, asked of a fresh session and frozen before the two are compared (W1.294) |
