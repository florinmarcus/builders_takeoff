# The list: quantities of a whole job, read from the BIM model (W1.284)

**Purpose:** what the list holds, where each number comes from, and what makes a line a question. Run on six real jobs with no answers given:
[how far off, house by house](../results/first-lists.md#whole-houses-beside-our-calibrated-take-offs-w1294-28-dec-2026).

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → **this page**. Code: `bim/joblist/`. Reads:
> [bim-model.md](bim-model.md), [rooms and inside doors](bim-model-inside.md). Where each thing starts and stops, beside NRM 2: [how we measure](measuring.md).

## The picture

```mermaid
flowchart LR
    r["one reading of each storey<br/>+ a look at other sheets<br/>+ the estimator's answers"] --> h["held/: one BIM model,<br/>through the validator"]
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
"No door there" takes it out. One drawn in front of an opening we hold is in no count: a question stands on that opening (`door_in_front`, or `door_before_way` where we hold it with no door). A person who says that it is a door of its own [adds it](questions.md#a-door-is-there) (W1.507). A screen's or a shower's door is on the "not measured" page by name. A place that may be an outside door, or that the AI cannot tell, is asked about unless a lost door is asked about within 0.75 m already.
Between the two readings, a door one has in a wall and the other by itself, within 0.3 m, is the same door.

<a id="doubts"></a>
## Doubts

A doubt has a **kind**, what it is **about** (elements, a whole storey, or not known) and its words. `doubts.KINDS` says once, for each
kind, what it can change. No code reads a question's words to know what it does, but for one table, `READER`, that turns a saved
reading's words into kinds. Words we do not know may change every area and length.

| Kind of doubt | Examples | Can change |
|---|---|---|
| what a thing is | finish, wall type, a name, more names in one space, what a screen is made of | nothing: its number stands beside the line |
| where a room ends | a side our code drew, two spaces with no wall between them, a printed area against the measured one | floor, ceiling, skirting |
| a hole taken off, as assumed (W1.372) | [a stair drawn in the room](#stair-opening) | floor |
| a hole not taken off | stair, lift or void printed in a room, with no outline and no size read; [a crossed box](reader-rooms.md#second-space) the reading takes for a void (W1.336); a hole we could not place | those, and the ceiling of the room under it |
| a ceiling nobody drew flat | no section, no answer | ceiling; the walls under it |
| where a wall stops | inside walls taken to the ceiling's height | both areas of the storey's inside walls |
| the same, and some walls wait for a height | no flat ceiling height is read beside a wall, or only for a part of what stands there | the same; the length stands, and carries the question |
| a door printed taller than the ceiling beside its wall (W1.380) | the wall goes up to the head of that door, for now | both areas of the inside walls that hold such a door |
| a printed height, and a drop or slope seen (W1.366) | both blind looks of the heights step give one printed height for a room that the look at the rooms calls not flat | that room's ceiling and walls, and the inside walls beside it that go by it |
| two ceiling heights, or a slope, beside a wall (W1.399) | the wall goes up to the highest flat ceiling beside it: at least that high | both areas of those walls |
| a height on one side of a wall only (W1.364) | a hall with no height: the wall is taken to the ceiling on its other side | both areas of the walls of that group between those rooms |
| a height nobody gave, a ceiling known to slope | | the total of the room walls: more may be there |
| a space taken for a stair, a lift, a void or a shaft (W1.461) | [a space left out](#spaces-left-out), by a printed word or by the AI's label alone | the floor, ceiling and room wall totals: more may be there |
| the walls beside a room said to be right (W1.474) | [nobody was asked about them](questions.md#a-room-not-its-walls) | the lengths and areas of the walls the question reached, and the floor in the doorways |
| a room the reading took for a stair, a void or a lift (W1.462) | [a landing with its name in it](#walked-into), counted as a room | that room's floor, ceiling, skirting and walls |
| the skirting and walls of [floor that a person gave](#floor-that-a-person-gave) (W1.470) | nobody measured them | the skirting and room wall totals: more is there |
| such floor, and not said whether it has a ceiling (W1.470) | none is counted | the ceiling total |
| a part of a space given as floor, and all of it off the ceiling below (W1.470) | nobody said which part | that ceiling, and its total |
| a part of a space given as floor with a ceiling, where some of the space is open to the floor above (W1.470) | nobody said which part | that ceiling |
| a wall not sure | an open end; outside walls that do not meet, or [only touch](questions.md#outside-walls-that-only-touch); [walls that look out](questions.md#walls-that-look-out) | that wall's length; skirting along it |
| a floor that [may stand inside the roof](#roof-space) (W1.400) | a ceiling on it slopes, or it is smaller than the floor below both ways | the lengths of that floor's outside walls: too long, if the roof space is behind some. Named on its outside doors: one may lead to the loft |
| a wall taken to [run on through an opening](reader-walls.md#on-through-an-opening) (W1.356) | the reading saved it as assumed; it is held so, with the reading's own question | that wall's length and areas, and all that stands along it |
| a wall thicker than a new one can be (W1.299) | up to 1,000 mm is held while nobody has said new or existing; over 600 mm it is asked about by itself: is it a wall? "No" [takes it out](questions.md#a-wall-that-is-none) | every length and area of that wall, and what stands along it. The room's own floor line does not carry it, the floor total does |
| a wall [slightly uneven](bim-model.md#a-slightly-uneven-wall), held as assumed (W1.346) | 8 mm thicker at one end. Asked in the BIM model's own words, once a storey, also when the saved reading has it | every length and area of that wall, and of the rooms it is a side of, floor lines too |
| a wall [a hair outside its range](bim-model.md#inside-the-drawings-own-noise), held as assumed (W1.354) | 49.7 mm where 50 is the least, on a grid of 0.5 mm. The same question as the uneven walls' | as for an uneven wall |
| a wall left out, as the estimator said it is none (W1.319) | the rooms beside it were found again | nothing while they hold; it is said on their lines |
| a wall found, not held | refused by the BIM model; or [our code could not finish it](reader-left-out.md) (W1.558) | the rooms beside it, and [each room that stands on it](#a-lost-wall); the wall length |
| a room [found, not held](#a-lost-wall): asked by its name, its m2 as read (where saved) and why; a space in no room; a storey with no room; [a stair that nothing shows](#what-each-line-is) | | the totals |
| a door not sure | two tags, no swing, a size guessed, no width; not the same in the second reading | its count; skirting on both sides; the floor in the doorways |
| one door, or two side by side (W1.495) | two rooms along one side of it; a single door over 1.4 m wide ([which](questions.md#one-door-or-two)) | as a door not sure |
| the width of two doors that a person said stand side by side | nobody read it | skirting and walls on both sides; the floor in the doorways |
| sizes the door schedule itself leaves in doubt, for one cause on two doors of a storey or more (W1.316) | "TBC" printed beside each size | the count of each of those doors; skirting on both sides. One question about them all |
| a door or swing found, not held; a swing the AI says is no door in the wall code gave it, with no place standing where else it may shut (once, where no lost door or loose tag is asked about within 0.75 m); a tag with no door; a door the second reading alone has | | the count; skirting on both sides, or the storey's total when it has no place |
| the floor check fails, or cannot run | rooms and walls over 2% off the space inside the outside walls; outside walls that do not close | floor and ceiling totals. Never asked: on the first sheet |
| the two readings differ | over 2% apart and by enough to matter, or in one only | that line |

**The one rule.** `Line.basis` alone decides a state: a line is a question when a doubt that can change its item reaches it, and "said" when answers settled them all. `lines._reached` says which
lines those are: the ones on the elements the doubt is about; and, [where more may be missing](questions.md#which-lines), the total, or all lines of a wall or a door. On the outside lengths only [a doubt about an outside wall](questions.md#the-length-round-the-house) stands (W1.516).
**Clear** does not mean checked.

**No doubt is lost (W1.308).** A void's question stands in for no other doubt of its room ([W1.349](reader-rooms.md#second-space)). Every open doubt stands on a line or on a total; one that changes nothing names a line (`named_on`). A glass screen, in no wall length, is named on the lengths of its storey's walls. **A known gap:** a room
assumed for two reasons, of which only one can change the floor, shows that one alone on its floor line; answered, the floor is clear (P611). By design on none:

| Kind | Why |
|---|---|
| is it all new, which finishes | asked [once, for the whole job](questions.md#the-order); in the single run the first is never asked, as a person says [what the job is](run.md#what-the-job-is-w1479) before any floor; where that is not all new, every line and total [is in doubt](run.md#which-doubts) (`some_there`); and the finishes are told once, "to confirm" |
| something given that had no effect | it tells us, and asks nothing |
| a storey's heights, while no height is given | no room wall area is there to doubt: they are a need on the "not measured" page |
| a question of the reading about a space held as a stair | that space has no line. **A known gap** (P359): the words are seen by nobody |

**A total is never better than its worst line.** `with_totals` works each out from its lines; a doubt of its own stays on it, and the house
takes its storeys' too. A room listed apart is in no total, only named; its doors and walls stay in their counts, and the line says so. [A new finish on an old floor or ceiling](old-work.md) has a total of its own.

## By place

`places.py`: rooms, doors and storeys meet by where they stand, never by a wall's id. A door comes off **each side of a room its hole faces**: one
room on both sides loses it twice; a wall read as two leaves makes no difference. Two storeys are laid over each other by the move that puts most
corners of the outside walls on one another; too few, or two moves as good: a question.

## What each line is

| Item | How it is worked out |
|---|---|
| Floor area, by room and in total | inside the room's outline, to the wall faces as drawn, less the holes in it, [but for a small one inside](measuring.md#holes), and the line says which and why. With a side in doubt: still our outline, assumed, with its question. A printed area is [a check and a note](bim-model-inside.md#a-print-larger-than-its-space): both areas are on the line |
| Ceiling area, the same | less the holes in the floor above and the roof lights in it (W1.419), by the same rule; one that [slopes](questions.md#it-slopes): that, and the slope adds to it; all open: no line, but named |
| Room perimeter less doors (for skirting) | the sides along walls and boxings, less the doors. No glass screen, no open side. A door of no known width: no line, but the room is named |
| Inside doors | counted by leaf, leaf size and fire rating; those in doubt on a line of their own. With no leaf read, the hole, and where its size is from: as the schedule prints it; the same, in doubt, and the question says why; or as drawn, with no printed size **read**, [no doubt by itself](questions.md#a-door-as-drawn). Never that a size is not printed (W1.308) |
| Floor in the doorways | under the inside doors, [the hole's width by the wall's thickness](measuring.md#doorway): one line a storey, in no room and no total. Doors of no known width are not in it, and it says how many |
| Outside doors | counted by the hole the schedule prints for the tag, as [the inside doors' step](reader-doors.md#inside-doors) saves them. Those W1.318's step finds are not compared with them yet: the "not measured" page says how many (P890) |
| Windows | counted by the size of the hole, [where they were read](#windows). One with no whole size is a line of its own, by its tag, or by its place |
| Inside walls, length | along the middle, openings not taken off, by [type](bim-model-inside.md#the-type-a-person-gave) where given, and drawn thickness, cut at 60, 120, 200, 280 mm. A [parted wall](wall-types.md#a-wall-that-changes-kind-on-its-way) is on a line for each part; glazed screen and what stands already have no area |
| Inside walls, area of one side, two lines | the length x the walls' height: openings left in; and less those of known size |
| New inside walls, where a person gave types | [one total](wall-types.md#the-new-walls-together) of the lines above, with a doubt of its own |
| Room wall area, less its doors, by room and in total | the sides the skirting runs along x floor to ceiling, less the doors on them, and less the windows [where they were read](#windows). One with no height stays in, and the line names it |
| Outside walls, length ([what stands](bim-model-old-walls.md)) | along the middle of the closed ring; open: the walls added, in doubt |
| Outside walls, round the outside | the ring moved out by half the thickness; no ring: not measured; [a neighbour's part](run-questions.md#a-wall-shared-with-a-neighbour-w1531) apart, and [what is not of this home](run-questions.md#what-is-not-of-this-home-w1571) off it |

<a id="roof-space"></a>

**Walls to the roof space** (W1.400, [ADR 0189](../../decisions/0189-a-floor-that-may-stand-in-the-roof-is-asked-about.md)). Under a sloping roof the rooms often stop at a wall with the roof space behind it. The reading calls it outside, and so do we: the BIM model has no other word yet.
No sign on the wall itself parts it from a real outside wall that stands in from the one below, so the **floor** is asked about, once (`held/outside.py`). No number moves. Which wall it is comes later (W1.408).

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

<a id="spaces-left-out"></a>

### Spaces left out (W1.461)

A stair, a lift, a void, a scrap under 0.25 m2, and a room the BIM model refused are on no line. One rule, `not_counted.py`, names them for the second stop of [the single run](run.md) and for the list and the draft:

```mermaid
flowchart LR
    m[("BIM model held,<br/>and the rooms it refused")] --> r["not_counted.py: each space<br/>on no line, largest first,<br/>scraps as one count"]
    f["the floor check: a space<br/>between walls in no room,<br/>its size rough"] --> w{"seen_through.py:<br/>do the walls show<br/>that it is inside?"}
    w -- yes --> r
    w -- "no, 4 m2 or more" --> u["'we cannot tell if it is<br/>a room or outside'"] --> r
    w -- "no, smaller" --> k["on no list: its<br/>question stays"]
    r --> s["second stop:<br/>names and m2"]
    r --> t["floor and ceiling totals:<br/>how many spaces, how many m2"]
    r --> n["'Not measured': each by name,<br/>with floor, m2 and why"]
```

- **No quantity changes.** The totals say what they leave out and stand in doubt because of it (the doubts `stair`, `scrap`, `room_lost`). `stair` is never asked at the third stop: a person may answer it [at the second](#floor-that-a-person-gave).
- **Why** says whether a word printed in the space calls it a stair, or only the AI's label does: then it may be a hall or a landing with floor.
- **What a person can do.** Of a stair, a lift or a void (`not_counted.SAY`): say how much is floor at the second stop, or add it by hand. Of the others (`ADD`): add it by hand, less what another room covers, as a refused room may lie over one we hold.
- Not said here: floor a stair was [taken off](#stair-opening), as its hall's line says it; a scrap or a refused room that a person said is nothing.
- **A space between walls that is in no room** (W1.491): only the floor check saw it (the doubt `space`), and [the walls show that it is inside](#is-it-inside). It is named "about 18.0 m2 between walls, in no room": the size is rough, and the doubt's question asks what it is. It has no outline, so it carries its place (`Space.at`) for [a mark on the picture](run.md#what-the-picture-of-gate-2-may-claim), and no answer in m2 can put it in yet.
  - **Where the walls do not show it, one of 4 m2 or more is named too** (W1.492, `Space.is_inside`, [ADR 0240](../../decisions/0240-a-large-space-is-named-though-it-may-be-outside.md)): "about 16.0 m2 between walls, in no room (we cannot tell if it is a room or outside)". The stop and the totals join several. A large part of a floor [is said first](run.md#a-large-part-is-missing-w1519).
  - **A rough size is never added to a measured one**: "2 spaces, 24.36 m2, and about 18.0 m2 between walls, in no room".
  - Not named: one that a person said is outside or a shaft; one under 0.25 m2; one where a room is held after all; one that the refused rooms in the same empty space fill, to 10% of its rough size: they are named themselves. Where they do not fill it, or a refused room has no known place, both are named: "about 30.0 m2 between walls, in no room, which may hold Den, 16.00 m2 as read".
  - **Said once**: the total counts it, and under "Not measured" its question stands for it, with no second why.
- A space that a person walks into is no longer among them: it is [a room](#walked-into) (W1.462).

<a id="is-it-inside"></a>

**Is it inside?** (`bim/bimmodel/seen_through.py`). Most such spaces on real houses are open air between two parts of a house. An outside wall with a held room behind one face has its other face in the open; an inside wall stands there only where a garden or screen wall is held as one. So code looks through each wall round the space, stretch by stretch:

| The stretch is | It says |
|---|---|
| a face of an inside wall | inside |
| a face of an outside wall, a held room behind it | **outside** |
| a face of an outside wall, no room behind it | nothing |

```mermaid
flowchart LR
    s["a space in no room"] --> o{"0.5 m or more<br/>says outside?"}
    o -- yes --> q["we cannot tell"]
    o -- no --> i{"1 m or more<br/>says inside?"}
    i -- no --> q
    i -- yes --> l["on the list"]
```

- **The outer face decides first**: a strip along the outer wall, its far line wrongly read as an inside wall, has more "inside" round it than "outside".
- **It may name a yard**: one with 1 m or more of garden or screen wall held as an inside wall, where no held room is behind the house walls beside it. Its question still asks whether it is outside.
- Of a space that is not found again between the walls held we cannot tell.
- The empty spaces of a storey are worked out once for all its questions (`spaces_between`): that is slow on a large storey.
- **It misses rooms**: a small one keeps its question, and the total stays "In doubt". The weak place is an attached garage and the rooms along its wall. How often, and the two limits: [the rules register](rules-register.md).

<a id="walked-into"></a>

### A room read as a stair or a void (W1.462)

The AI gives a space one label. A landing or a hall with a stair or a void in it was so labelled a stair, and all its floor and ceiling left the list. A person who walks into a space stands on a floor, so code looks for the two signs of that. The label is kept. Why: [ADR 0218](../../decisions/0218-a-space-a-person-walks-into-is-a-room-whatever-its-label.md), proposed.

```mermaid
flowchart TD
    s["a space of 0.25 m2 or more,<br/>labelled stair, void or lift"] --> n{"a known room's name<br/>printed in it?"}
    n -- yes --> room["a room of the list, assumed, with<br/>one question: is there floor all over it?"]
    n -- "only other names" --> stay
    n -- "no name at all" --> d{"not a lift, no other word printed there,<br/>no crossed box saved for it, a door<br/>swings on it, and over 1 m2 of it is<br/>beside the drawn stair?"}
    d -- yes --> room
    d -- "no, or not known" --> stay["as before: on no line,<br/>and said to be left out"]
    room --> f["a stair drawn in it comes off<br/>its floor once, as in any room"]
```

- **What a room's name is** (`room_names.names_a_room`). It holds a word we know for a room, and the last word known decides: "Lift lobby", "Stair hall" and "Riser cupboard" are rooms; "Plant riser", "Stair core" and "Lift shaft" are none. "Area" says nothing: "Void area" is a void. A name that speaks of another space is none, whatever else it holds: "Void over hall", "Kitchen / dining below", "Double height living room". So is a double name with a hole in it: "Landing / void". A stair in it is no hole: "Stairs and landing" is a room. The words are data, `room` and `no_floor` in `room_words.json`.
- **A word we do not know brings nothing back**: "Liftshaft", "Zephyr", "Open plan". The space stays out and is named, where a person can answer. We do not list every word for a hole: no list is ever whole, and a missed one would count a floor that is not there.
- **The door** is found by its place in a wall of the space, not by the room numbers saved with it. An open way is no door here, nor is a door an answer took off. A door does not overrule the sheet: where any word that is no known room's name is printed in a space with no name, or a crossed box is saved for it, the door says nothing and the space stays out. That is so for "Void", and for "UP" or "Loft hatch" too: under, and named as left out.
- **The drawn stair** is what the [stairs step](reader-rooms.md#stairs) found (`Reading.stairs`), sure or not. In a space labelled a stair where it found none, or where it did not run, what is beside it is not known: the space stays out. A void with none in it is clear all over, where the step ran.
- **What comes off** goes by [the rule for any room](#stair-opening): a stair we are sure of, once. One we are not sure of stays in, asked: over and asked is better than under. So a landing whose stair fills over three quarters of it is listed whole (P1199).
- **The question** (`walked`) names the label and the sign. The word of that same label printed in the space asks nothing more; another one does: "Void" on a landing labelled a stair.
- **Gate 2** asks how much is floor only of [a space left out](#floor-that-a-person-gave), so not of one that this rule counts. An answer given before it was counted is not used, and said: never both.
- **The ceiling below** loses nothing for such a space, as we do not know which part is open: it is asked about (`open_above`).
- **Limits.** With the stairs step not run, only a name brings a space back. The single run does that step (W1.463); a list made by hand must be given its `stairs.json`. A label "shaft" stays out whatever is printed in it (P1201). The ceiling over a stair or a void that stays out is still on no line (P1198). The reader saves no crossed box for a space with no name that the AI labelled a void: a door on it makes it a room, asked about (P1200).

<a id="floor-that-a-person-gave"></a>

### Floor that a person gave (W1.470)

[The second stop](run.md#a-space-that-is-not-counted-w1470) asks how much of such a space is floor. `floor_said.py` puts the answer into the BIM model as [an element of its own](bim-model-inside.md#floor-that-a-person-gave), and the lines are read from there (principle 2).

| A person says | Floor line and total | Ceiling of the space | Ceiling below, where the space had cut its hole |
|---|---|---|---|
| none | no line. The total's doubt about it goes; it says "you said: no floor in ...", and "not measured" names it as judged | none | the hole stays |
| all | the space, less what another room or hole held there covers | where said: the space, less what another room covers and what is [open to the floor above](#floor-that-a-person-gave); a hole in its own floor stays in, as for any room; where nobody said, none, and the total is in doubt | no hole: it is floor |
| a number | that number; the rest counts as no floor | the same | the hole stays whole, and that ceiling is in doubt: nobody said which part |
| nothing | as [above](#spaces-left-out) | | |

- **State**: "by your answer", never "no doubt found", with the gate, the date and the time beside the outline's m2. Its skirting and walls are not measured: "not measured" names them, and those two totals are in doubt.
- **A space said to be all floor holds no stair**, so where the storey's stair is is asked again, as on a storey with none found.
- **Open to the floor above**, as one stair hall over another: that part is no ceiling. "All": it comes off, and the line says how much. A number: the ceiling is no larger than what is not open, and it is in doubt, as nobody said which part. Small holes stay in, [as in any ceiling](measuring.md#holes). Where the floor above only may be open, the ceiling carries that question.
- **Tied by its size and place**, never by an id. No such space there: not used, and said.
- **No answer: every number, state and line is as before.**

<a id="windows"></a>

### Windows on the list (W1.389)

[The openings' step](reader-windows.md#outside-openings) looks once at each plan and saves what it finds in the outside walls (`openings.json`). `bim/joblist/openings.py` puts its windows into the BIM model. With no such file the list is as it was, and says that windows are not read.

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
    no["no stair held<br/>on this storey"] --> w{"a room whose label or<br/>printed words say stair, or one<br/>the stairs step found a stair in?"}
    w -- yes --> r["that room, its total,<br/>and the ceiling under it"]
    w -- no --> c{"a corridor, hall or landing,<br/>by label or printed name?"}
    c -- yes --> h["each of them, but for one with<br/>its hole known; the same"]
    c -- no --> t["the storey's totals alone, and<br/>the ceiling total under them"]
```

Treads that the AI says are no stair are asked about in their own room, and do not say where the storey's stair is: the hall or landing is asked about too (W1.452, `Held.stair_not`).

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

<a id="stair-opening"></a>

## A stair drawn in a room (W1.372, W1.393)

The stair comes off **the room it is drawn in, on the plan where it is drawn**, on any storey: [its space is in no floor](measuring.md#what-we-measure). At its foot the steps stand on that floor; above, the floor is open. [ADR 0169](../../decisions/0169-a-stair-comes-off-the-floor-it-is-drawn-on-assumed-and-asked.md).

```mermaid
flowchart TD
    s["a stair found on this plan<br/>stairs.json, by the stairs step"] --> starts{"does it start here (the lowest floor read,<br/>or its numbers or arrow run up to the line)<br/>and run on past its break line, and does<br/>the drawing tell the solid side?"}
    starts -- "yes" --> cut["its outline ends<br/>at the break line"] --> room
    starts -- "no: as it is" --> room{"does it stand in<br/>a room of the list?"}
    room -- "no: in its own walls" --> keep["nothing comes off"]
    room -- yes --> off{"does a hole read by eye, or<br/>another stair, cover half<br/>of it or more?"}
    off -- "yes: off already" --> next{"does it stand in a room<br/>that hole is not in?"}
    next -- no --> keep
    next -- "yes: that room" --> ask
    off -- no --> part{"does it share any floor<br/>with a hole already held?"}
    part -- "yes: a part of it<br/>is off already" --> ask
    part -- no --> sure{"sure that it is one,<br/>and of its outline?"}
    sure -- no --> ask["nothing comes off;<br/>a question names the room:<br/>it may hold a stair, and why"]
    sure -- yes --> ends{"the lowest floor read, and no break line?<br/>or not the top floor, and it still<br/>runs on past its break line?"}
    ends -- yes --> ask
    ends -- no --> under{"over two rooms, or over<br/>three quarters of one?"}
    under -- "yes: one may be<br/>a room under it" --> ask
    under -- no --> val{"validator:<br/>add_hole"}
    val -- "refused" --> ask
    val -- "held" --> hole["a hole, ASSUMED;<br/>one question a group, with<br/>each area, every time"]
```

- **Code:** `bim/joblist/stairs.py` says why not (`why_not`); `hold_stairs` (`bim/joblist/held/holes.py`) offers the hole. `Reading.stairs` is None where the stairs step did not run: then nothing changes.
- **Each floor by its own plan.** No other floor is looked at, and no place between floors is used. So it opens no ceiling below: that one keeps the question it had.
- **A room under a stair keeps its floor** (Florin). Where the outline runs into a second room by over a tenth of the stair, or fills three quarters of a room, nothing comes off and it is asked.
- **Where it starts,** only its drawn steps come off, to the break line; the floor past it, and in front of the first step, stays. The stairs step often measures the whole flight, past that line too. Over 0.15 of it past the line, the outline is cut there (W1.416, [how](reader-rooms.md#up-to-the-break-line), `stairs.where_it_starts`), before anything is asked of the rooms it lies over: a room or a cupboard past the line keeps its floor. Where the drawing does not tell the side, or shows no break line on the lowest floor read, it is a question and nothing comes off: never the whole flight.
- **Between two floors** a stair may arrive or start, and either may have a break line. It is cut only where its numbers or its arrow run up to that line; else asked (P1101).
- **Where it arrives,** the whole opening comes off with the quarter landings of the climb; the landing floor beside the top step stays. On the top floor read a break line stops nothing.
- **Where the outline stops short of the manager's rule:** strings and rails are outside it, on both floors, and so is an open space beside the steps up to the rail (P431). The room keeps that little too much floor; the question says so of the open space.
- Two runs found apart come off as two, and a landing between them that neither outline holds stays in (P555, P722).
- **One stair is taken once.** The sure and large ones go first. Its word printed in the same room, or a stair that ran into the room when a wall was taken out, adds no second question (`Held.stair_told`).
  The word void or lift there, or a crossed box, is still asked about: it may reach past the steps, and only they are off (W1.452).
  A hole that covers half of it or more settles only the rooms that hole is in. Where the stair stands in another room too, nothing is off there, and that room is asked about (W1.452).
- **A void beside the stair, inside its balustrade, is not in the outline** (P431): the question says so. On F-005's first floor that is about 8 m2, by a rough look.

**The area said to be off** is the stair as drawn, a sliver in a wall too, less what lies in a space of its own: that was in no floor (W1.452).

**A person may say how many m2 more have no floor**: [no floor there](questions.md#no-floor-there) (W1.498).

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
| under 0.05 m2 in a room | nothing | 0 | - | - |
| in a space of its own, a tenth or less over the line into a hall | nothing off the hall | 0 | - | - |

Small holes stay in by [the standard](measuring.md#holes), as any other: the line says "left in", and the question says that such a one is not off (W1.452). The skirting beside the stair is asked about, as beside any hole.

<a id="wall-areas"></a>

## Wall areas (W1.293, W1.295, W1.364, W1.380, W1.399)

A wall has an area only where someone read a height on a sheet, or [a person gave it](run-questions.md#how-high-the-ceiling-is-w1518) (`height_said.py`, W1.518). None given: no area, and one question a storey.
A height read by eye has its sheet, page and printed words: two blind readings that agree, or marked as one reading. The code does not check that yet. A step of the reader now writes them in this shape, off the numbers the sheets print: [heights.md](heights.md) (W1.332).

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
- **Known size**: width and height both read. The rest is left in, and the line [says how many, and why](run-questions.md#how-high-the-ceiling-is-w1518). A person [may give one](run.md#how-high-the-doors-are-w1534). One read taller than its wall, where that does not go up to it, is counted, asked about, and
  comes off no wall.
- **No room wall area**: under a ceiling known to slope, in a stair, or where the floor above is all open. The total says more may be there.
- **A printed height and a drop or slope seen** (W1.366, [ADR 0178](../../decisions/0178-a-printed-height-stands-against-a-drop-seen.md), proposed): the look at the rooms calls the ceiling sloping or stepped, and both blind
  looks of the [heights step](heights.md#5-handed-on) picked one printed number for that room. The height stands and the ceiling is held as flat, both assumed, with one question a room that says both signs (`held/heights.py`).
  A sum, one look, or a height given only for the storey does not do this; a section that draws the slope, or a ceiling question written by hand for the job (`asks.py`), wins. A "no" to the question this rule asks says [that it slopes](questions.md#it-slopes). A bulkhead's own sides are not measured.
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
| `ceiling` | flat; or sloping: [the plan under it, and the slope adds](questions.md#it-slopes) (W1.522) |

- **The scale** in HOUSE.json must be the one each reading was measured at, or no list is made. A scale taken from the user's setting, or a paper size
  nothing could check, stands on the first page, once for each sheet it was read from, with its storeys ([the rule](reader-scale.md#page-scale)). A drawing whose scale nobody knows: no list.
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

`needs.py` lists what a house needs, [the extras of dry lining](draft.md) among them (W1.592). Each is met by a line, or stands on the "not measured" page. Never a 0. [A part of a job](part-of-a-job.md) is cut from the finished list.
`nrm.py`, a table: inside doors NRM 1 2.8.1, outside doors 2.6.2, both counted; inside walls with their openings 2.7.1; room walls 3.1.1, where NRM 1 leaves
doors in, so the line says how much came off. `nrm.HOLES` is NRM 2's rule on [holes in floors and ceilings](measuring.md#holes). Less their openings has no NRM 1 code; its NRM 2 section is 14 or 20, by what the wall is made of. Nothing else has an NRM 1 code yet.
The lines go on, by NRM 2 work section, to the [draft take-off](draft.md). They do not fit the [review file](review-file.md#does-the-draft-fit) (P320).

## Tests

`tests/test_joblist.py`: numbers, answers, the command. `tests/test_joblist_doubts.py`: each doubt, and that each kind stands on a line; 40 houses drawn at random. `tests/test_joblist_*.py`: one for each part above, each sum by hand. `tests/test_space_in_no_room.py`; `tests/test_seen_through.py`: [is it inside](#is-it-inside), each length by hand.

## Code map

| File | What |
|---|---|
| `bim/joblist/held/` | readings to one BIM model: one thing a file, `storey.py` their order |
| `bim/joblist/doubts.py`, `places.py`, `lines.py`, `compare.py`, `needs.py` | as above |
| `bim/joblist/not_counted.py` | [spaces left out](#spaces-left-out) |
| `bim/bimmodel/seen_through.py` | [is it inside?](#is-it-inside) |
| `bim/joblist/walked_into.py` | [a room read as a stair or a void](#walked-into) |
| `bim/joblist/floor_said.py` | [floor that a person gave](#floor-that-a-person-gave) |
| `bim/joblist/openings.py` | windows, from `openings.json` |
| `bim/joblist/stairs.py` | [a stair drawn in a room](#stair-opening) |
| `bim/joblist/door_said.py` | [a door is there](questions.md#a-door-is-there) |
| `bim/joblist/no_floor.py` | [no floor there: how many m2](questions.md#no-floor-there) |
| `bim/joblist/by_eye.py`, `asks.py`, `nrm.py` | read by eye; questions; NRM 1 sections and NRM 2's rule on holes |
| `bim/joblist/questions.py`, `answers/`, `no_wall.py` | [questions.md](questions.md) |
| `proto/w1272/` | scratch: run, checks, workbook, marked plans |
| `proto/w1294/match.py` | scratch: which calibrated line each line stands beside (W1.294) |
