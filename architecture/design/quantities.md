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

## Doors with no wall

A door [held by itself](bim-model.md#a-door-by-itself) (W1.377) counts with the inside doors, on a line of its own that says "no wall held", assumed, with its question. It takes nothing off a wall, a skirting or a room's walls, and is not in the floor in the doorways: we know no wall's thickness there.
"No door there" takes it out. One drawn in front of an opening we hold is in no count: a question stands on that opening (`door_in_front`, or `door_before_way` where we hold it with no door). A screen's or a shower's door is on the "not measured" page by name. A place that may be an outside door, or that the AI cannot tell, is asked about unless a lost door is asked about within 0.75 m already.
Between the two readings, a door one has in a wall and the other by itself, within 0.3 m, is the same door.

<a id="doubts"></a>
## Doubts

A doubt has a **kind**, what it is **about** (elements, a whole storey, or not known) and its words. The table `doubts.KINDS` says once, for each
kind, what it can change. No code reads a question's words to know what it does, but for one table, `READER`, that turns a saved
reading's words into kinds. Words we do not know may change every area and length.

| Kind of doubt | Examples | Can change |
|---|---|---|
| what a thing is | finish, wall type, a name, more names in one space, what a screen is made of | nothing: its number stands beside the line |
| where a room ends | a side our code drew, two spaces with no wall between them, a printed area against the measured one | floor, ceiling, skirting |
| a hole not taken off | stair, lift or void printed in a room, with no outline and no size read; a hole we could not place | those, and the ceiling of the room under it |
| a ceiling nobody drew flat | no section, no answer | ceiling; the walls under it |
| how high an outside wall goes (W1.440) | no floor line above and no eaves or coping read: taken to the ceiling as "at least"; none at all for some walls; a door or a window taller than the wall | the area of the storey's outside walls |
| where a wall stops | inside walls taken to the ceiling's height | both areas of the storey's inside walls |
| the same, and some walls wait for a height | no flat ceiling height is read beside a wall, or only for a part of what stands there | the same; the length stands, and carries the question |
| a door printed taller than the ceiling beside its wall (W1.380) | the wall goes up to the head of that door, for now | both areas of the inside walls that hold such a door |
| a printed height, and a drop or slope seen (W1.366) | both blind looks of the heights step give one printed height for a room that the look at the rooms calls not flat | that room's ceiling and walls, and the inside walls beside it that go by it |
| two ceiling heights, or a slope, beside a wall (W1.399) | the wall goes up to the highest flat ceiling beside it: at least that high | both areas of those walls |
| a height on one side of a wall only (W1.364) | a hall with no height: the wall is taken to the ceiling on its other side | both areas of the walls of that group between those rooms |
| a height nobody gave, a ceiling known to slope, a stair; a printed height that [finds no storey or room by name](#from-the-heights-step), or that only a part of an open space has | | the total of the room walls: more may be there |
| a height by hand and another from the heights step | the one by hand is used; for the height from floor to floor, the step's | nothing: both are said on the line |
| a wall not sure | an open end; outside walls that do not meet | that wall's length; skirting along it |
| a floor that [may stand inside the roof](#roof-space) (W1.400) | a ceiling on it slopes, or it is smaller than the floor below both ways | the lengths and the area of that floor's outside walls: too much, if the roof space is behind some. Named on its outside doors: one may lead to the loft |
| a wall taken to [run on through an opening](bim-reader-job.md#on-through-an-opening) (W1.356) | the reading saved it as assumed; it is held so, with the reading's own question | that wall's length and areas, and all that stands along it |
| a wall thicker than a new one can be (W1.299) | up to 1,000 mm is held while nobody has said new or existing; over 600 mm it is asked about by itself: is it a wall? "No" [takes it out](questions.md#a-wall-that-is-none) | every length and area of that wall, and what stands along it. The room's own floor line does not carry it, the floor total does |
| a wall [slightly uneven](bim-model.md#a-slightly-uneven-wall), held as assumed (W1.346) | 8 mm thicker at one end. Asked in the BIM model's own words, once a storey, also when the saved reading has it | every length and area of that wall, and of the rooms it is a side of, floor lines too |
| a wall [a hair outside its range](bim-model.md#inside-the-drawings-own-noise), held as assumed (W1.354) | 49.7 mm where 50 is the least, on a grid of 0.5 mm. The same question as the uneven walls' | as for an uneven wall |
| a wall left out, as the estimator said it is none (W1.319) | the rooms beside it were found again | nothing while they hold; it is said on their lines |
| a wall found, not held | refused by the BIM model | the rooms beside it, and [each room that stands on it](#a-lost-wall); the wall length |
| a room [found, not held](#a-lost-wall): asked by its name, its m2 as read (where saved) and why; a space in no room; a storey with no room; [a stair that nothing shows](#what-each-line-is) | | the totals |
| a door not sure | two tags, no swing, a size guessed, no width; not the same in the second reading | its count; skirting on both sides; the floor in the doorways |
| sizes the door schedule itself leaves in doubt, for one cause on two doors of a storey or more (W1.316) | "TBC" printed beside each size | the count of each of those doors; skirting on both sides. One question about them all |
| a door or swing found, not held; a swing the AI says is no door in the wall code gave it, with no place standing where else it may shut (once, where no lost door or loose tag is asked about within 0.75 m); a tag with no door; a door the second reading alone has | | the count; skirting on both sides, or the storey's total when it has no place |
| the floor check fails, or cannot run | rooms and walls over 2% off the space inside the outside walls; outside walls that do not close | floor and ceiling totals. Never asked: on the first sheet |
| the two readings differ | over 2% apart and by enough to matter, or in one only | that line |

**The one rule.** `Line.basis` alone decides a state: a line is a question when a doubt that can change its item reaches it, and "said" when answers settled them all. `lines._reached` says which
lines those are: the ones on the elements the doubt is about; and the total it would add to, when more may be there or the element has no line.
**Clear** does not mean checked.

**No doubt is lost (W1.308).** Every doubt stands on a line or on a total; one that changes nothing names a line (`named_on`). A glass screen, in no wall length, is named on the lengths of its storey's walls. By design on none:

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
| Ceiling area, the same | less the holes in the floor above and the roof lights in it (W1.419), by the same rule; all open: no line, but named |
| Room perimeter less doors (for skirting) | the sides along walls and boxings, less the doors. No glass screen, no open side. A door of no known width: no line, but the room is named |
| Inside doors | counted by leaf, leaf size and fire rating; those in doubt on a line of their own. With no leaf read, the hole, and where its size is from: as the schedule prints it; the same, in doubt, and the question says why; or as drawn, with no printed size **read**. The list never says that a size or a height is not printed: we may not have read it (W1.308) |
| Floor in the doorways | under the inside doors, [the hole's width by the wall's thickness](measuring.md#doorway): one line a storey, in no room and no total. Doors of no known width are not in it, and it says how many |
| Outside doors | counted by the hole the schedule prints for the tag, as [the inside doors' step](bim-reader-job.md#inside-doors) saves them. Those W1.318's step finds are not compared with them yet: the "not measured" page says how many (P890) |
| Windows | counted by the size of the hole, [where they were read](#windows). One with no whole size is a line of its own, by its tag, or by its place |
| Inside walls, length | along the middle, openings not taken off, by drawn thickness: under 60, 60 to 120, 120 to 200, 200 to 280, 280 mm and over |
| Inside walls, area of one side, two lines | the length x the walls' height: openings left in; and less those of known size |
| Room wall area, less its doors, by room and in total | the sides the skirting runs along x floor to ceiling, less the doors on them, and less the windows [where they were read](#windows). One with no height stays in, and the line names it |
| Outside walls, length | along the middle of the closed ring; with no ring, the walls added up |
| Outside walls, area, openings left in | [the outer face x how high each goes outside](#outside-wall-area) |
| Outside walls, round the outside | the ring moved out by half the thickness; with no ring, not measured |

<a id="roof-space"></a>

**Walls to the roof space** (W1.400, [ADR 0189](../../decisions/0189-a-floor-that-may-stand-in-the-roof-is-asked-about.md)). Under a sloping roof the rooms often stop at a wall with the roof space behind it. The reading calls it outside, and so do we: the BIM model has no other word yet.
No sign on the wall itself parts it from a real outside wall that stands in from the one below, so the **floor** is asked about, once (`held._roof_behind`). No number moves. Which wall it is comes later (W1.408).

```mermaid
flowchart LR
    f["a storey above<br/>another one"] --> a{"a listed room whose ceiling<br/>was seen or said to<br/>slope or step?"}
    a -- yes --> q["one question: do some side walls<br/>have the roof space behind them?"]
    a -- no --> b{"over 1 m smaller than the<br/>storey below, along its longest<br/>outside wall AND across it?"}
    b -- yes --> q
    b -- no --> n["not asked: also a storey<br/>set back one way only"]
    q -- "no" --> s["the lengths stand,<br/>on that word"]
    q -- "yes, or<br/>don't know" --> k["the same lengths,<br/>still in doubt"]
```

The sizes are over the outside faces of the outside walls, so the two plans need not be laid on each other. A slope counts also where the ceiling is held flat for its printed height (W1.366), and where one part of a space found again [without a wall](questions.md#a-wall-that-is-none) has it. **Known limits:** a real floor set back both ways under a flat roof is asked about
for nothing; an attic whose ceilings nobody read as sloping, and that is not smaller both ways, is not asked about; nor is the lowest floor in the list, or one read alone. A store under the roof that lies inside the ring of outside walls may be asked about for nothing too: the walls to it are inside walls already (P983). **The 1 m was picked on 13 floors already seen: a fit, not a proof.** On 3 fresh upper floors, by a tester's eye, 2 were asked about rightly and 1 was rightly not; the slope asked both, and the 1 m asked about none, so it is still not proven (P982).

Skirting, room walls and net area all lose what a door in doubt may take.

Only questions: a stair or void, a space under 0.25 m2.

<a id="windows"></a>

### Windows on the list (W1.389)

[The openings' step](bim-reader-job.md#outside-openings) looks once at each plan and saves what it finds in the outside walls (`openings.json`). `bim/joblist/openings.py` puts its windows into the BIM model. With no such file the list is as it was, and says that windows are not read.

```mermaid
flowchart LR
    f[("openings.json")] --> what{"what is it?"}
    what -- "outside door,<br/>open way" --> nm["counted on the<br/>'not measured' page"]
    what -- "not known, or a<br/>tag at no opening" --> lost
    what -- window --> w{"an outside wall held<br/>at its place?"}
    w -- no --> lost["not counted: a question,<br/>with its tag"]
    w -- yes --> add["add_opening:<br/>BIM model validator"]
    add -- "refused, as where<br/>a door is held" --> lost
    add -- "too tall for its wall" --> noh["held without its height;<br/>its line keeps the size"]
    add --> line["a line by size,<br/>its tags in the note"]
    add -- "width and height known" --> off["off the walls of<br/>its room"]
    noh --> named["left in the wall area,<br/>by name, and asked"]
    add -- "no height" --> named
```

- **No answer takes a window off or changes a number.** "No window there" is written down and its line stays a question. ([One thing an answer](questions.md#one-thing) holds for windows with nothing to take off.)
- **One look, both readings** ([ADR 0167](../../decisions/0167-one-look-at-the-windows-is-given-to-both-readings.md)). The step runs once a floor. Its windows are given to both readings, each on the outside wall that stands at its place, whatever that wall is called. The two readings do not check it: a line that rests on it says "looked for once" and is read by eye at best, never clear.
- **What comes off:** the hole's width by its height, up to the ceiling. Nothing off the skirting, and nothing off the outside walls' area, which has its openings left in (W1.440).
- **At a wall's end:** a window that runs past it is moved in by at most 150 mm, as the doors are; further is refused, and asked.
- **Who it is:** the window's id in that file, never its tag, never a mark of the reading it came from. Every place where that could slip, and what it must be:

| | Where a name or a mark hangs on the reading or the step | For a window it is |
|---|---|---|
| 1 | the lasting name (`answers._names`, `_called`): what only the second reading has is marked `2:` | `window O1`, its id in the one look, in both readings and in every run, also when an answer about a door lets it in |
| 2 | held in one reading only (`openings.windows_apart`) | asked in the first reading's table alone: held there and not in the second, or lost there |
| 3 | one cause on several windows, which may be other windows in the other reading | a place a window; the cause is one question, and the page's tick answers the next places too |
| 4 | no height read: which windows are named | one place a storey |
| 5 | held by neither, for two different reasons | one place, `window O1`; the first reading's reason is shown |
| 6 | a loose tag that is the door of one reading only | not asked about beside that door, which is asked about itself; so too for a door held by itself (W1.377), and for one [an answer took out](questions.md#does-not-come-back) (W1.426) |
| 7 | a look of its own for each reading | refused: the run stops, as O1 in one is not O1 in the other (P892) |
| 8 | a printed tag in the words of a question: W1 looks like an id of ours, and those are left out | kept apart from the words (`Doubt.who`), so W1 and W2 stay two |
| 9 | the number on the marked plan and in the workbook | "window 5 (W1)", of the first reading's plan only, as every number there |
| 10 | the line's own words | the size; with no whole size its tag, or the place the look gives it, never the wall's |

- **A question of the storey goes to what it is about** (`openings.NOT_OF_DOORS`). Three of the step's questions say nothing against an outside door we hold, which has its own tag, size and doubts from the doors' step: no schedule with sizes, no tag on the plan, and tags printed beside the plan.
  They reach the windows. A code on the plan that nobody can name, a question of the whole job, and any words the list does not know may hide a door, so they reach the outside doors too. On a real floor, 21 tags beside the plan had put seven sure door lines in doubt.
- **Never dropped:** what is not held, a tag at no opening that the doors' step has not either, and the questions of the storey and of the job each stand as a doubt. Roof lights by their tags, sills and lintels are on the "not measured" page.
- **Known limit:** where the doors' step holds a door at a guessed place, a window there is refused and asked about (P891).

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

<a id="a-lost-wall"></a>

### A room on a wall that is not held (W1.417)

The list builds the BIM model again from a saved reading. It may refuse a wall the reading held: the reading offered it as existing, 50 mm or more; the list does not know if it is new, and then an outside wall is 100 mm or more. The walls after it then get other numbers than the reading gave them, so **a reading's wall number never names a wall in the BIM model**
([ADR 0197](../../decisions/0197-a-room-outlives-a-wall-that-is-not-held.md), proposed).

```mermaid
flowchart TD
    s["a side of a room,<br/>as read"] --> h{"its wall held?"}
    h -- yes --> n["named by the number<br/>the BIM model gave it"]
    h -- no --> x{"an outside wall, along<br/>over 10 mm of it, and<br/>the room has no name?"}
    x -- yes --> l
    x -- no --> p{"a held wall within 10 mm<br/>along it?"}
    p -- yes --> w["named by that wall,<br/>by its place"]
    p -- no --> o["other: a thing drawn there,<br/>with skirting"]
    n --> v{"the BIM model<br/>takes the room?"}
    w --> v
    o --> v
    v -- yes --> q["the room is held; the question<br/>on a lost wall is about it too"]
    v -- no --> l
    r["a room the reading<br/>could not hold"] --> l["asked: its name, its m2 as read, why;<br/>and named under 'not measured'<br/>till a person says it is none"]
```

- **A space with no name, along over 10 mm of a refused outside wall, is not held**: a roof's edge or a door's threshold once closed a room that was none (W1.299). It is asked about with its m2.
- The m2 in the question is no part of its place: two readings that differ only in it ask once, and an answer still fits.
- Where to look: a point inside the room, where the list refused it. For one the reading could not hold, the place it saved, else where the room's name is printed, if once; else no place is shown.
- The question on the lost wall gives the BIM model's reason. It does not say that the refused thing closes the room (P1111).

<a id="wall-areas"></a>

## Wall areas (W1.293, W1.295, W1.364, W1.380, W1.399)

A wall has an area only where someone read a height on a sheet and gave it. None given: no area, and one question a storey.
On any house, a storey's or a room's height is read by eye with its sheet, page and printed words: two blind readings that agree, or marked as one reading. The code does not check
that yet; it is written with the source. A step of the reader finds them too, off the numbers the sheets print, and [code puts them on the list](#from-the-heights-step) (W1.376).

```mermaid
flowchart TD
    given["height read on a sheet<br/>metres, sheet, page, printed words"] --> of{"of what?"}
    of -- "floor to ceiling:<br/>a storey, or rooms named" --> room["RoomIn.height<br/>a room's own wins"]
    of -- "the inside walls'<br/>own height" --> wall["WallIn.height"]
    room -- "no wall height given" --> each{"wall by wall: the rooms<br/>on its two sides?"}
    each -- "all one height,<br/>all flat" --> tall{"a door printed in it<br/>taller than that ceiling?"}
    each -- "one side has one, all flat;<br/>the other side has none" --> tall
    each -- "two heights, or a slope,<br/>and a flat height read" --> most["the highest flat<br/>ceiling beside it"] --> tall
    most --> ask5["one question a storey:<br/>where do these stop?"]
    tall -- no --> wall2["WallIn.height, the ceiling's,<br/>assumed"]
    tall -- yes --> storey{"taller than<br/>the storey too?"}
    storey -- no --> wall3["WallIn.height, up to the<br/>head of the tallest door,<br/>assumed"]
    storey -- yes --> wait
    storey --> ask4["one question a storey:<br/>the tallest such door<br/>of each wall"]
    wall2 -- "one side only" --> ask3["its own question: the group,<br/>both sides, the height"]
    each -- "no flat height read,<br/>or no side known whole" --> wait["this wall waits: no area,<br/>named on 'not measured'"]
    wall2 --> ask["one question a storey: do<br/>the walls stop at the ceiling?"]
    wait --> ask
    room --> rw["room wall area"]
    wall --> iw["inside wall area"]
    wall2 --> iw
    wall3 --> iw
```

- **The one assumption**: an inside wall with no printed height of its own stops at the ceiling ([ADR 0128](../../decisions/0128-an-inside-wall-stops-at-the-ceiling-until-answered.md)). Marked as assumed, one question a storey.
- **Walls wait one by one** ([ADR 0129](../../decisions/0129-inside-walls-wait-for-a-height-one-by-one.md)). A side with no listed room (a shaft, a stair, the outside) says nothing; a wall with none on either side goes by all
  the rooms of its storey. The area line holds the walls with a height, and says how many metres of its group wait: the two add up to the length line.
- **One side known** (W1.364, [ADR 0164](../../decisions/0164-a-wall-with-one-known-side-takes-that-sides-height.md), proposed): the rooms along one side all have one flat height, and a room on the other has none (a hall open above, a
  garage, a cupboard, a space with no name). The wall takes that height, assumed, with a question that names its group, both sides and the height. The room with none keeps no lining. A side known only in part is not known.
  A space found again [without a false wall](questions.md#a-wall-that-is-none) speaks with each of its parts: one that slopes or has another height makes the wall wait.
- **Two heights, or a slope** (W1.399, [ADR 0188](../../decisions/0188-a-wall-between-two-heights-goes-up-to-the-highest-flat-ceiling.md), proposed): where the rooms beside a wall have two flat heights, or one slopes and another has a flat height read, the wall goes up to the **highest flat ceiling beside it**, assumed. A
  wall that closes a room reaches that room's ceiling, so this is the least it can be; on the known drawings such walls mostly go on above. The line says "at least this high", and one question a storey gives each group with the heights beside it. The linings stay at
  each room's own ceiling. A height given for a room that slopes is no flat ceiling. With slopes only, the wall waits. One with no listed room beside it still goes by all the rooms of its storey, as above, and waits where those have two heights or a slope. A long wall past several rooms gets one height, the highest (P970).
- **A wall is at least as high as the tallest door printed in it** (W1.380, [ADR 0177](../../decisions/0177-a-printed-door-wins-over-an-assumed-wall-height.md), proposed). Where that is over the ceiling the wall would take, on both sides or on one, the wall
  goes up to the door's head, assumed, and one question a storey names the tallest such door of each wall, with both heights. The door keeps its size. The rooms' linings stay at their own ceiling. Printed is the hole's height, or else the leaf's, also of a door with a question
  on it. A hole's height we worked out (leaf and 50 mm) is no print: where only that is over the ceiling, the wall stays and the door is asked about. The wall waits only where the door is higher than the storey: from floor to floor where a sheet
  prints that height or both levels, by hand or [in the heights step's file](#from-the-heights-step), else over 6.0 m, the most that any storey is. A wall whose own height is read on a sheet is not moved by a door.
- **While a wall waits, no answer settles the storey's question**: it is written down, and the lines stay a question.
- A height is shown to the millimetre, as printed.
- **Known size**: width and height both read. The rest is left in, and the line says how many. A door taller than its wall, where the wall does not go up to it, is counted, asked about, and
  comes off no wall.
- **No room wall area**: under a ceiling known to slope, in a stair, or where the floor above is all open. The total says more may be there.
- **A printed height and a drop or slope seen** (W1.366, [ADR 0178](../../decisions/0178-a-printed-height-stands-against-a-drop-seen.md), proposed): the look at the rooms calls the ceiling sloping or stepped, and both blind
  looks of the [heights step](heights.md#5-handed-on) picked one printed number for that room. The height stands and the ceiling is held as flat, both assumed, with one question a room that says both signs (`held._drops`).
  A sum, one look, or a height given only for the storey does not do this; a section that draws the slope, or a ceiling question written by hand for the job (`asks.py`), wins. A "no" to the question this rule asks is written down, and the lines stay as they are, a question. A bulkhead's own sides are not measured.
  A space found again [without a false wall](questions.md#a-wall-that-is-none) whose parts were all seen to slope goes so only where each has that one height; else the slope stands. Where one part is flat and the heights differ, the space has no height, and the ordinary question asks if it is flat.
- A room's side along a wall lower than the ceiling goes to the top of that wall. Both sides of an inside wall are in the rooms' areas; its own lines are one side.
- A height under 1.8 or over 6.0 m is not used, and said. Two heights for one thing stop the run.
- **Known limits**: where [the openings' step](#windows) was not run, a room's outside walls still hold their windows (the line says so); the walls beside a hole in the ceiling, and those of a cupboard under a stair, go to the ceiling (P344);
  a room found and not held says nothing, so the wall beside it goes by its other side; **the wall rule knows a slope only where it reaches the list** (there: up to the highest flat ceiling, "at least this high", or it waits beside slopes only):
  with [the heights step's file](#from-the-heights-step) it does; a room no look called sloping leaves its wall to the other side's flat height, assumed and asked.

<a id="outside-wall-area"></a>

## The area of the outside walls (W1.440, [ADR 0208](../../decisions/0208-an-outside-wall-goes-to-the-floor-line-above.md), proposed)

One line a storey, with the openings left in. A wall goes from the floor line it stands on to the floor line above; on the top storey to the eaves, or the coping of a flat roof. **A room's ceiling is never its height.** This shows where each stretch of a wall gets its height.

```mermaid
flowchart TD
    a{"does the storey above stand<br/>over this stretch, by the<br/>two storeys' outlines?"}
    a -- yes --> f{"floor to floor printed, or both<br/>storeys' levels on one sheet?"}
    f -- yes --> ff["floor line to floor line"]
    a -- "no, or it is<br/>the top storey" --> e{"eaves or coping<br/>printed?"}
    e -- yes --> top["floor line to there"]
    a -- "their places on each<br/>other are not known" --> c
    f -- no --> c{"a flat ceiling height<br/>beside this stretch?"}
    e -- no --> c
    c -- yes --> least["that one, as 'at least':<br/>assumed, one question a storey"]
    c -- "no: a slope" --> none["this stretch waits; nothing<br/>left: no line"]
    c -- "no height read there" --> low["the lowest flat ceiling of<br/>the storey, as 'at least'"] --> area
    ff --> area["length x height, stretch by stretch"]
    top --> area
    least --> area
```

<a id="two-heights"></a>

**Two heights, two things.** Each row has its test in `tests/test_joblist_outside.py`.

| Height | Where it is read | Who reads it | Who must not |
|---|---|---|---|
| the room's ceiling | the heights step or by eye: `RoomIn.height` | the room's own walls, the inside walls beside it, the fit of doors and windows; outside only as "at least" (last rows) | the outside wall as its height: a garage of 3.2 or 5.0 m in a storey of 2.8 m keeps its 3.2 or 5.0 m inside |
| the wall's height in the BIM model, `WallIn.height` | inside walls only; an outside wall has none, as before | the inside walls' areas, `lines.room_walls`, the validator's fit of an opening | the outside area: a 3.0 m door in the higher stretch keeps its size |
| floor line to floor line, `by_eye.Rise` | [the heights step's file](#from-the-heights-step) | the outside walls with a storey over them | the top storey's walls; the rooms |
| two floor levels, `by_eye.Level` | the same file, on one sheet and page; of two sheets they are never subtracted | the same; and, as before, the validator's storeys and the tallest a door may be | the rooms |
| eaves or coping, `by_eye.Top` | printed; no step reads one yet (P350) | the outside walls, or stretches, with no storey over them | the walls a storey stands over; the rooms |
| any of the last three, read by eye | by eye | nobody here, until Florin says yes: the question says one is there | the outside area |
| under 2.0 or over 6.0 m, from floor to floor or to the eaves | | nobody; said | the outside area |
| none of them known | | the outside walls, to the flat ceiling beside each stretch, as "at least"; with no height read there, the lowest of the storey, and the line says so; under a slope, that stretch waits | |
| two that do not fit: a ceiling higher than the wall beside it; the step's height and its own two levels | | the wall as said above; one question names both (`outside_differ`) | |
| an opening taller than its wall's height | the schedule or the look | that wall alone waits, and one question names it; the opening keeps its size | |

- **Where it is held:** `Held.outer`, beside the BIM model: that holds one height a wall, and the rooms read it (P1210). So no other line can move.
- **Length.** The ring closes: each wall on its [outer face](bim-model.md#the-outer-face-w1331), corner to corner. It does not: each wall along its middle, added up. The line gives the metres at each height.
- **Which stretch.** `places.bare` walks each face of the wall and looks for a wall or a room of the storey above, up to 0.3 m to either side. A stretch without one that is shorter than the wall is thick is only a corner, and goes with the rest.
- **Not in it, and said:** a gable above that height; a wall that waits, in metres. Not in it: the strip below the lowest floor (P350), a projection (P463), and the area less the openings (W1.441).
- **One floor level a storey** is all we hold: a part with its floor or its roof at another level is not told apart (P1211). No printed level is held against the drawing yet (P1212).
- **The line is never clear**: no fresh house has tried the levels.
- **No height at all**: no line, no new question; "not measured" names the storey.
- **Where:** `held._outside_heights`, `lines.outside_area`, `quantities.outside_area`.

<a id="read-by-eye-from-another-sheet"></a>

## Read by eye from another sheet

What a look at another sheet finds goes in through the validator as `Basis.BY_EYE`, with the sheet, page and what
was seen. It is a known exception to principle 3. **Storey and room heights: allowed by Florin on any house** ([ADR 0131](../../decisions/0131-heights-read-by-eye-on-any-house.md)). **The rest (holes, bays, ceilings,
levels): a trial for the F-007 list only, not approved** ([ADR 0121](../../decisions/0121-a-first-whole-list-on-a-known-house-before-heights.md), point 4).
What [the heights step](#from-the-heights-step) finds is not read by eye: its heights, levels and sloping ceilings go on any house's list, the ceilings by the manager's decision ([ADR 0173](../../decisions/0173-the-heights-step-feeds-the-list-by-code.md)).

`Level`: a storey's floor level. `Rise`: from floor line to floor line. `Top`: the eaves or the coping above the floor line. These three carry their basis, and [the outside walls](#two-heights) take only those that code read. `Ceiling`: named rooms are flat, or not. `Height`: [floor to ceiling, or the inside walls' own](#wall-areas). `Bay`: the straight wall across a bay becomes five, and the room runs into
it. `Hole`: [a hole in the floor](bim-model-inside.md#a-hole-in-a-floor), its two printed sizes laid from a corner of the room; if it reaches past the walls round that room it is refused, and a question.

<a id="from-the-heights-step"></a>

## From the heights step (W1.376, on the list with W1.440)

`"heights"` in HOUSE.json names the file [the heights step](heights.md#5-handed-on) wrote. Nobody copies a number. Why: [ADR 0173](../../decisions/0173-the-heights-step-feeds-the-list-by-code.md).

```mermaid
flowchart TD
    f["heights.json"] --> h{"this house's?"}
    h -- no --> stop["the run stops"]
    h -- yes --> s{"a storey of ours<br/>by name?"}
    s -- no --> q["a question; used nowhere"]
    s -- yes --> r{"one room of ours<br/>by name?"}
    r -- "none, or two" --> q
    r -- one --> n{"every name printed in<br/>that room has this height?"}
    n -- no --> p["a question: is it one<br/>height all over?"]
    n -- yes --> e{"given by hand too?"}
    e -- yes --> w["the one by hand;<br/>both are said"]
    e -- no --> v["through the validator, with<br/>its sheet, page and basis"]
```

- **Names**: a storey's may differ in case and spaces; a room's is as printed. Two rooms of one name go by a place in each, and the room there must have that name.
- **The rest of the storey's height** goes to every room the step gave none of its own. While one of the step's rooms is not found, or two have its name, it goes neither to a room with no name nor to those two.
- **By hand wins**, room by room: a height by hand for the storey wins over every one of the step's there. The same for a ceiling. **Not for a height from floor line to floor line**: the outside walls go by the step's, and where one read by eye says another, both are said ([two heights](#two-heights)). A number by hand that can be none (24 m) wins over nothing.
- **Who read it** is said: "read by eye", "read by code", or both on one line. The model holds the step's basis, `dimensioned` or `calculated`. The state of the line stays "read by eye", never clear: no fresh house has tried the step.
- **A sloping ceiling** is the word of two looks, and they name no sheet (P751): the line says so.
- What the step only assumes, and its own questions, do not come in (P750). A room without a height waits, as before.
- **Where:** `bim/joblist/printed.py`; `held._storey`, `held._rise`.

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
doubt on that door. Windows go by [their name](#windows), and are never laid beside a door.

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
`tests/test_joblist_roof_space.py`: which floors are asked about. `tests/test_joblist_lost_rooms.py`: rooms on a wall not held, rooms not held. `tests/test_joblist_windows.py`: windows, each sum by hand. `tests/test_joblist_doorway.py`: the floor in the doorways, each sum by hand. `tests/test_joblist_heights.py`: wall areas, each sum by hand. `tests/test_joblist_outside.py`: the area of the outside walls. `tests/test_joblist_printed.py`: the heights step's file, from its own writer to the lines. `tests/test_joblist_holes.py`: holes by size and place, the ceiling under a stair, a lift or a void, old answers.

## Code map

| File | What |
|---|---|
| `bim/joblist/held.py`, `doubts.py`, `places.py`, `lines.py`, `compare.py`, `needs.py` | as above |
| `bim/joblist/openings.py` | windows, from `openings.json` |
| `bim/joblist/by_eye.py`, `asks.py`, `nrm.py` | read by eye; questions; NRM 1 sections and NRM 2's rule on holes |
| `bim/joblist/printed.py` | [the heights step's file](#from-the-heights-step), by storey and room name |
| `bim/joblist/questions.py`, `answers.py`, `no_wall.py` | [questions.md](questions.md) |
| `proto/w1272/` | scratch: run, checks, workbook, marked plans |
| `proto/w1294/match.py` | scratch: which calibrated line each line stands beside, asked of a fresh session and frozen before the two are compared (W1.294) |
