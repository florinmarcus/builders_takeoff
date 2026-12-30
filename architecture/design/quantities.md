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
| a hole taken off, as assumed (W1.372) | [a stair drawn in the room](#stair-opening) | floor |
| a hole not taken off | stair, lift or void printed in a room, with no outline and no size read; [a crossed box](bim-reader-job.md#second-space) the reading takes for a void (W1.336); a hole we could not place | those, and the ceiling of the room under it |
| a ceiling nobody drew flat | no section, no answer | ceiling; the walls under it |
| where a wall stops | inside walls taken to the ceiling's height | both areas of the storey's inside walls |
| the same, and some walls wait for a height | no flat ceiling height is read beside a wall, or only for a part of what stands there | the same; the length stands, and carries the question |
| a door printed taller than the ceiling beside its wall (W1.380) | the wall goes up to the head of that door, for now | both areas of the inside walls that hold such a door |
| a printed height, and a drop or slope seen (W1.366) | both blind looks of the heights step give one printed height for a room that the look at the rooms calls not flat | that room's ceiling and walls, and the inside walls beside it that go by it |
| two ceiling heights, or a slope, beside a wall (W1.399) | the wall goes up to the highest flat ceiling beside it: at least that high | both areas of those walls |
| a height on one side of a wall only (W1.364) | a hall with no height: the wall is taken to the ceiling on its other side | both areas of the walls of that group between those rooms |
| a height nobody gave, a ceiling known to slope, a stair | | the total of the room walls: more may be there |
| a wall not sure | an open end; outside walls that do not meet | that wall's length; skirting along it |
| a floor that [may stand inside the roof](#roof-space) (W1.400) | a ceiling on it slopes, or it is smaller than the floor below both ways | the lengths of that floor's outside walls: too long, if the roof space is behind some. Named on its outside doors: one may lead to the loft |
| a wall taken to [run on through an opening](bim-reader-job.md#on-through-an-opening) (W1.356) | the reading saved it as assumed; it is held so, with the reading's own question | that wall's length and areas, and all that stands along it |
| a wall thicker than a new one can be (W1.299) | up to 1,000 mm is held while nobody has said new or existing; over 600 mm it is asked about by itself: is it a wall? "No" [takes it out](questions.md#a-wall-that-is-none) | every length and area of that wall, and what stands along it. The room's own floor line does not carry it, the floor total does |
| a wall [slightly uneven](bim-model.md#a-slightly-uneven-wall), held as assumed (W1.346) | 8 mm thicker at one end. Asked in the BIM model's own words, once a storey, also when the saved reading has it | every length and area of that wall, and of the rooms it is a side of, floor lines too |
| a wall [a hair outside its range](bim-model.md#inside-the-drawings-own-noise), held as assumed (W1.354) | 49.7 mm where 50 is the least, on a grid of 0.5 mm. The same question as the uneven walls' | as for an uneven wall |
| a wall left out, as the estimator said it is none (W1.319) | the rooms beside it were found again | nothing while they hold; it is said on their lines |
| a wall found, not held | refused by the BIM model | the rooms beside it, and [each room that stands on it](#a-lost-wall); the wall length |
| a room [found, not held](#a-lost-wall): asked by its name, its m2 as read (where saved) and why; a space in no room; a storey with no room; [a stair that nothing shows](#what-each-line-is) | | the totals |
| a door not sure | two tags, no swing, a size guessed, no width; not the same in the second reading | its count; skirting on both sides; the floor in the doorways |
| a staircase not sure (W1.352) | several alike on two plans; the one left on each of two; two rows of treads that may be one; a stair drawn on one plan only; one in the first reading alone, or in the second alone | the count of the staircases. Its width, steps, rise, balustrade and a floor half way up, and what the second reading gives otherwise, are asked too, and change no count |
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
| Staircases (W1.352) | [one for each floor climbed](bim-reader-job.md#staircase), on the storey it leaves; alike in all we say of them, one line. Width, steps, going, rise, landings or winders, flights. No stairs file handed over: no line, and the need stays "not measured" |
| Floor in the doorways | under the inside doors, [the hole's width by the wall's thickness](measuring.md#doorway): one line a storey, in no room and no total. Doors of no known width are not in it, and it says how many |
| Outside doors | counted by the hole the schedule prints for the tag, as [the inside doors' step](bim-reader-job.md#inside-doors) saves them. Those W1.318's step finds are not compared with them yet: the "not measured" page says how many (P890) |
| Windows | counted by the size of the hole, [where they were read](#windows). One with no whole size is a line of its own, by its tag, or by its place |
| Inside walls, length | along the middle, openings not taken off, by drawn thickness: under 60, 60 to 120, 120 to 200, 200 to 280, 280 mm and over |
| Inside walls, area of one side, two lines | the length x the walls' height: openings left in; and less those of known size |
| Room wall area, less its doors, by room and in total | the sides the skirting runs along x floor to ceiling, less the doors on them, and less the windows [where they were read](#windows). One with no height stays in, and the line names it |
| Outside walls, length | along the middle of the closed ring; with no ring, the walls added up |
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

<a id="staircases"></a>
**Staircases** (W1.352). `HOUSE.json` names each reading's `stair_runs.json` under `stair_runs`, on every storey or on none: some without others stop the run. The same pairs [tell of a stair's floor](#told-by-the-floor-below). A stair that fits none on the next plans is counted nowhere and asked about: on the staircases of its storey, else of the house.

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
- **What comes off:** the hole's width by its height, up to the ceiling. Nothing off the skirting, and nothing off the outside walls' own area (W1.363).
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

<a id="stair-opening"></a>

## A stair drawn in a room (W1.372, W1.393)

A hall or landing with a stair in it was counted as all floor. Now the stair comes off **the room it is drawn in, on the plan where it is drawn**, on any storey: [its space is in no floor](measuring.md#what-we-measure). At its foot the steps stand on that floor; above, the floor is open. [ADR 0169](../../decisions/0169-a-stair-comes-off-the-floor-it-is-drawn-on-assumed-and-asked.md).

```mermaid
flowchart TD
    s["a stair found on this plan<br/>stairs.json, by the stairs step"] --> starts{"does it start here (on the lowest floor read;<br/>or, between two floors, its numbers or arrow run<br/>up to the line and the floor below does not<br/>tell that it arrives), run on past its break line,<br/>and does the drawing tell the solid side?"}
    starts -- "yes" --> cut["its outline ends<br/>at the break line"] --> room
    starts -- "no: as it is" --> room{"does it stand in<br/>a room of the list?"}
    room -- "no: in its own walls" --> keep["nothing comes off"]
    room -- yes --> off{"does a hole read by eye, or<br/>another stair, cover half<br/>of it or more?"}
    off -- "yes: off already" --> keep
    off -- no --> part{"does it share any floor<br/>with a hole already held?"}
    part -- "yes: a part of it<br/>is off already" --> ask
    part -- no --> sure{"sure that it is one, and of its<br/>outline? A width in doubt may be<br/>settled by the plan it is paired with"}
    sure -- no --> ask["nothing comes off;<br/>a question names the room:<br/>it may hold a stair, and why"]
    sure -- yes --> ends{"the lowest floor read, and no break line?<br/>or not the top floor, and it still runs on<br/>past its break line? Not asked of one that the<br/>floor below tells arrives, if no number or<br/>arrow of its own says that it starts here"}
    ends -- yes --> ask
    ends -- no --> under{"over two rooms, or over<br/>three quarters of one?"}
    under -- "yes: one may be<br/>a room under it" --> ask
    under -- no --> val{"validator:<br/>add_hole"}
    val -- "refused" --> ask
    val -- "held" --> hole["a hole, ASSUMED;<br/>one question a group, with<br/>each area, every time"]
```

- **Code:** `bim/joblist/stairs.py` says why not (`why_not`); `held._stairs` offers the hole. `Reading.stairs` is None where the stairs step did not run: then nothing changes.
- **Each floor by its own plan.** What comes off is the outline drawn there. The plans of the floors beside it are used for two things only, [below](#told-by-the-floor-below): that a stair arrives, and that its width is sure. No place between floors is used. So it opens no ceiling below: that one keeps the question it had.
- **A room under a stair keeps its floor** (Florin). Where the outline runs into a second room by over a tenth of the stair, or fills three quarters of a room, nothing comes off and it is asked.
- **Where it starts,** only its drawn steps come off, to the break line; the floor past it, and in front of the first step, stays. The stairs step often measures the whole flight, past that line too. Over 0.15 of it past the line, the outline is cut there (W1.416, [how](bim-reader-job.md#up-to-the-break-line), `stairs.where_it_starts`), before anything is asked of the rooms it lies over: a room or a cupboard past the line keeps its floor. Where the drawing does not tell the side, or shows no break line on the lowest floor read, it is a question and nothing comes off: never the whole flight.
- **Between two floors** a stair may arrive or start, and either may have a break line. One with 0.15 or less past that line comes off whole, as on any floor. One that runs on further: cut at the line where only its own numbers or arrow say that it starts here; whole where only [the floor below tells](#told-by-the-floor-below) that it arrives; where both are said or neither is, not cut, nothing comes off, and asked.
- **Where it arrives,** the whole opening comes off with the quarter landings of the climb; the landing floor beside the top step stays. On the top floor read a break line stops nothing.
- **Where the outline stops short of the manager's rule:** strings and rails are outside it, on both floors, and so is an open space beside the steps up to the rail (P431). The room keeps that little too much floor; the question says so of the open space.
- Two runs found apart come off as two, and a landing between them that neither outline holds stays in (P722).
- **One stair is taken once.** The sure and large ones go first. Its word printed in the same room, or a stair that ran into the room when a wall was taken out, adds no second question (`Held.stair_told`).
- **A void beside the stair, inside its balustrade, is not in the outline** (P431): the question says so. On F-005's first floor that is about 8 m2, by a rough look.

<a id="told-by-the-floor-below"></a>

**What the floor below tells** (W1.430, `bim/joblist/stairs_paired.py`, [ADR 0204](../../decisions/0204-a-stair-paired-with-the-floor-below-arrives.md)). The pairs of [one staircase across the floors](bim-reader-job.md#staircase) settle two things here, and find nothing new. They are used only where every storey has both files, `stairs.json` and `stair_runs.json`, of one run of the stairs step.

```mermaid
flowchart TD
    p["a stair on this plan,<br/>and its pairs"] --> g{"paired by printed numbers,<br/>or by width and going?"}
    g -- "no pair, or only<br/>the one left" --> no["nothing is settled:<br/>asked as before"]
    g -- yes --> b{"between two floors: paired with the floor<br/>below, which has one for each that fits, and<br/>with none above; and every stair of this plan<br/>and of the one above is in a pair?"}
    b -- no --> w
    b -- yes --> c{"do its numbers or its arrow<br/>say that it starts here?"}
    c -- "yes, and it runs on<br/>past its break line" --> dis["the plans disagree: not cut,<br/>nothing comes off, asked"]
    c -- "no, or it ends<br/>at the line" --> a["it arrives: its break line stops nothing;<br/>all of it comes off, assumed and asked,<br/>if the other checks above let it"]
    g -- yes --> w{"its width is its only doubt, one stair<br/>with one, and the other plan is sure<br/>and gives the same within 2 cm?"}
    w -- yes --> s["its outline is sure"]
    w -- no --> no
```

- **Two alike in one well,** one from below and one that goes on: the pairs do not tell them apart, so neither is said to arrive. Each is as its own plan leaves it.
- **Floor laid over the lowest steps** of a stair that comes up here is in what comes off: 0.3 m2 on the one known house where it was seen. No outline tells, so the question says it.
- **The 2 cm** is the limit two plans are paired by (`staircases.WIDTH_M`), fitted on seen houses.

**Who is asked what.** Rooms and stairs that touch are **one group** (`stairs.groups`), and a group gets **one question that names every area**. No room is ever in two.

| Drawn | Comes off | Questions | The answer that settles, and what | The other answer |
|---|---|---|---|---|
| one sure stair in one room | it | 1 | "yes, about as marked": it | the line stays a question |
| two sure in one room | both | 1, both areas | the same: both | the same |
| two sure in one room, one spills a little into the next | both, the spill off the next room | 1, on both rooms, both areas | the same: both stairs, both rooms | the same, both rooms |
| one sure, over two rooms (over a tenth in the second) | nothing | 1, on both rooms, its area | "no stair here": both rooms | the same, both rooms |
| over three quarters of a room | nothing | 1, its area | "no stair here": the room | the same |
| not sure | nothing | 1, its area if measured, and why | "no stair here": the room | the same |
| one not sure beside a sure one | the sure one | 1: what is off, what is not, and why | "what is off is right, and all": both | the same |
| where it starts, past its break line, and the drawing tells the side | the steps up to the line | 1, that area | "yes, about as marked": it | the line stays a question |
| the same, and it does not tell; or no break line found | nothing | 1, its area, and which | "no stair here": the room | the same |
| between two floors, past its break line, and only the floor below tells: it arrives | all of it | 1, its area | "yes, about as marked": it | the line stays a question |
| the same, and its own numbers or arrow say that it starts here | nothing | 1, its area, and why | "no stair here": the room | the same |
| under 0.05 m2 in a room | nothing | 0 | - | - |
| in a space of its own, a tenth or less over the line into a hall | nothing off the hall | 0 | - | - |

Small holes stay in by [the standard](measuring.md#holes), as any other. The skirting beside the stair is asked about, as beside any hole.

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
that yet; it is written with the source. A step of the reader now writes them in this shape, off the numbers the sheets print: [heights.md](heights.md) (W1.332).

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
  prints both levels, else over 6.0 m, the most that any storey is. A wall whose own height is read on a sheet is not moved by a door.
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
  a room found and not held says nothing, so the wall beside it goes by its other side; **the wall rule knows a slope only where it reaches the list** (there: up to the highest flat ceiling, "at least this high", or it waits beside slopes only): the heights step hands its slopes on for one house only
  ([ADR 0131](../../decisions/0131-heights-read-by-eye-on-any-house.md)), so on any other the wall under a sloping room takes the other side's flat height, assumed and asked, 65 m on the 17 known readings (P683).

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

`compare.py` pairs rooms when they share over half of each, staircases by place, other lines by name. A line is clear only when **both** readings bear it out: over 2%
apart ([and by enough](questions.md#one-cause-one-question)), in one only, or in doubt in the second reading makes it a question. The list prints reading 1.
**Doors are compared one by one**, never by how many: each with the one in its place, within 0.3 m. In one reading only, or with another tag, size or fire rating, is a
doubt on that door. Windows go by [their name](#windows), and are never laid beside a door.

<a id="staircases-of-two-readings"></a>
**Staircases are compared one by one too** (W1.418, `stairs_apart.py`), by where they stand on the plan and never by the words of their line: those hold measured numbers, and 0.904 and 0.906 m print as 900 and 910 mm.

```mermaid
flowchart TD
    s["each staircase of<br/>both readings"] --> b{"same two floors, and the boxes round<br/>its treads share over half of<br/>the smaller, on either plan?"}
    b -- "yes" --> f{"over 2 cm of width, 5 mm of going,<br/>or other steps, turn or flights?"}
    f -- no --> same["the same staircase:<br/>nothing asked"]
    f -- yes --> apart["counted once; a question<br/>gives both readings"]
    b -- "in the first only" --> once["counted, in doubt"]
    b -- "in the second only" --> alone["not counted, and a question<br/>for each, unless the first asks<br/>about a run there already"]
```

- Several alike have all their places in common, and pair in their order. "About 13" and "about 14" steps are one number.
- More alike in the second reading than in the first, or two where the first joins the runs to one: each staircase more is a question of its own.
- A run in no staircase of the second reading is asked about too, once for each place.
- **Other lines still matched by words with a measured number** (seen on a drawn house, W1.418): the inside walls' length and both areas, by [thickness band](#what-each-line-is): one wall at 119.8 and 120.2 mm makes two lines apart (P1120). A door sized off the drawing, to 1 mm: 800 and 802 mm are asked about (P1121).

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
`nrm.py`, a table: inside doors NRM 1 2.8.1, outside doors 2.6.2, staircases 2.4.1, all counted; inside walls with their openings 2.7.1; room walls 3.1.1, where NRM 1 leaves
doors in, so the line says how much came off. `nrm.HOLES` is NRM 2's rule on [holes in floors and ceilings](measuring.md#holes). Less their openings has no NRM 1 code; its NRM 2 section is 14 or 20, by what the wall is made of. Nothing else has an NRM 1 code yet.
The lines go on, by NRM 2 work section, to the [draft take-off](draft.md). They do not fit the [review file](review-file.md#does-the-draft-fit) (P320).

## Tests

`tests/test_joblist_staircases.py`: staircases, each count by hand.
`tests/test_joblist_doubts.py`: each doubt, and that each kind stands on a line; 40 houses drawn at random. `tests/test_joblist.py`: numbers, answers, the command.
`tests/test_joblist_roof_space.py`: which floors are asked about. `tests/test_joblist_lost_rooms.py`: rooms on a wall not held, rooms not held. `tests/test_joblist_windows.py`: windows, each sum by hand. `tests/test_joblist_doorway.py`: the floor in the doorways, each sum by hand. `tests/test_joblist_heights.py`: wall areas, each sum by hand. `tests/test_joblist_stairs.py`: a stair drawn in a room. `tests/test_joblist_stairs_paired.py`: what the floor below tells of it. `tests/test_joblist_holes.py`: holes by size and place, the ceiling under a stair, a lift or a void, old answers.

## Code map

| File | What |
|---|---|
| `bim/joblist/held.py`, `doubts.py`, `places.py`, `lines.py`, `compare.py`, `needs.py` | as above |
| `bim/joblist/stairs.py` | [a stair drawn in a room](#stair-opening) |
| `bim/joblist/stairs_paired.py` | [what the floor below tells of it](#told-by-the-floor-below) |
| `bim/joblist/openings.py` | windows, from `openings.json` |
| `bim/joblist/by_eye.py`, `asks.py`, `nrm.py` | read by eye; questions; NRM 1 sections and NRM 2's rule on holes |
| `bim/joblist/staircases.py`, `stair_held.py`, `stairs_apart.py` | runs to staircases; staircases into the BIM model, with their questions; the staircases of two readings side by side |
| `bim/joblist/questions.py`, `answers.py`, `no_wall.py` | [questions.md](questions.md) |
| `proto/w1272/` | scratch: run, checks, workbook, marked plans |
| `proto/w1294/match.py` | scratch: which calibrated line each line stands beside, asked of a fresh session and frozen before the two are compared (W1.294) |
