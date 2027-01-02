# What makes a room (the drawing reader, a whole job)

**What this page is for:** what shuts a space or leaves it open, what it is called, and what comes off its floor: open lines, glass screens, names, a second space, stairs.

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → [drawing reader](bim-reader.md) → [a whole job](bim-reader-job.md) → **this page**.

<a id="second-space"></a>
### Signs of a second space, and of a void (built, W1.265, W1.336)

A WC behind a thin screen, or a stair beyond a store, once stood inside a room held as sure, with nobody told: no wall is held between the two, and the second one has no name. This step asks. It parts nothing and adds no wall. Used today by the rough
[rooms reading](../results/inside.md#result-of-a-second-space), as the last thing before the rooms are offered. No AI call.

```mermaid
flowchart TD
    room["a space with one name in it"] --> thin{"a thin wall drawn right across it,<br/>nobody holds it, and<br/>a door shuts in a hole of it?"}
    room --> same{"a door in a held wall,<br/>this same space on both sides?"}
    room --> flight{"stair treads drawn across it,<br/>and its name is not a stair's?"}
    thin -- yes --> deep{"0.7 m or more of floor<br/>on both sides of the door?"}
    deep -- "no: a wardrobe" --> none["nothing"]
    deep -- yes --> ask["a question; the room is held as assumed"]
    same -- yes --> ask
    flight -- yes --> ask
```

- **A door where no wall is held.** The lines from side to side are those of [glass screens](#glass-screens); the door is found as [any inside door](reader-doors.md#inside-doors) is, with the same limits: beside the line, along it, and the line not drawn across the leaf. A door that shuts in a held wall is that wall's.
- **15 mm.** A wall drawn thinner, or as one line, gives no sign: it is glass, or the edge of a bath. Shower glass is about 10 mm or less.
- **0.7 m.** Clothes hang about 0.6 m deep, so a front with less floor behind it is a wardrobe's. This and the 15 mm are our own judgement of what these things are, not a size off a firm's sheet.
- **Treads.** Three goings or more, one after the other, alike within 10 mm, each from side to side, 220 to 400 mm: the least for a private stair and the most for any, in Approved Document K, table 1.1. Lines as far apart the other way too are tiles.
- **A printed area that fits does not clear it,** unlike a [gap left open](reader-walls.md#gaps-left-open): it says how large the whole is, not that it is one room.
- **A space with no name, or with two,** is a question already, so no sign is asked about there.
- **Weighed, not built: a line as thick as a screen with no door in it.** It would ask about 20 / 23 of the 263 / 267 sure rooms with one name on the known floors.
- **Limits.** A framed shower screen, 15 mm or more, with a hinged door asks too. Not seen: a second space with a folding or sliding door, one with a front drawn as a single line, a front that turns a corner or ends on nothing; a flight that does not reach from side to side, as in an open hall; a break line alone. Boards as wide as a tread look like a flight.

**A void inside a room (W1.336).** A landing round a void has the right walls and too much floor. So a space with a void in it is never held as sure:

```mermaid
flowchart TD
    space["a space, with a name or not"] --> word{"the word 'void'<br/>printed inside it?"}
    word -- yes --> self{"is the space the void itself:<br/>its only name, or nameless<br/>and the AI calls it a void?"}
    word -- no --> cross{"a crossed box over 1 m2<br/>drawn inside it?"}
    cross -- yes --> self
    cross -- no --> none["nothing"]
    self -- yes --> none
    self -- no --> ask["held as assumed; one question: part of this<br/>space looks like a void, is there floor there?"]
```

- **A crossed box** is two lines of one length that cross at their middles, within 10 mm. 1 m2 is the size up to which a [hole stays in the floor](measuring.md#holes); kitchen machines are drawn crossed too, and are under it. On 22 known floors
  only the word was the sign: **the crossed box rests on drawn cases alone.** A crossed shower tray or bed over 1 m2 would ask.
- **It asks for a printed area that fits too,** and it says nothing of how large the void is: nothing comes off. That is [the stairs' and the holes' work](#stairs) (P431).
- **The word is asked about once by the reading:** it no longer stands among the texts that may be a room's name. The [list](quantities.md#doubts) puts it in its own words (`void_in`), for every void the reading asks about. Only the word void or lift printed at that very place stands in for it; any other word in the middle of a crossed box does not (W1.452).
- **The void's question stands in for no other doubt (W1.349).** On the list the room stays assumed, as here, and keeps every doubt it has: "No, the floor runs on here" settles the void alone. Where nothing else on
  the list says why the room is not sure, it asks in neutral words whether the room's size looks right (`held.NOT_SURE`), never about a line of ours that is not there. With the void as the only reason that is one question too many (P610).
- **Limits.** A void with neither sign stays silent: dashed lines alone, a word such as "open to below", a cross drawn in pieces. "Void over" on the floor below asks too, though the floor is there.

<a id="stairs"></a>
### Stairs and their openings (built, W1.326, W1.345; joined for one use only, the floor area)

**Do not join it to a reading yet, but for one use:** the floor that a stair takes off its room, always asked about, which [the single run](run.md#the-stairs-step-w1463) does (W1.463). On five houses it was not mended on, W1.326's code found 20 of 33 flights and was sure of 4 of 22 outlines, one of them wrong with no question (W1.340, [the test](../results/inside.md#result-of-the-stairs-on-new-houses)). W1.345 mended the causes, on those same houses,
so its marks ([the numbers](../results/inside.md#result-of-the-stairs-mended)) are of known houses only. A second blind test, on houses not used, comes first (P430).
**No quantity reads the stairs before a new blind test, with one exception (W1.372): the floor that a stair takes off the room it is drawn in, as it is always assumed and always asked about.** [How](quantities.md#stair-opening).

Every house of two storeys has a stair, and the floor above it has a hole. Code finds the place, the AI says by id what each line there is, code checks its words against the way a stair repeats, measures the outline, and offers the opening to the BIM model
([ADR 0143](../../decisions/0143-the-ai-names-the-lines-of-a-stair.md); as many stairs as rows, each proved by what is drawn: [ADR 0154](../../decisions/0154-every-row-of-treads-is-its-own-stair.md)).

```mermaid
flowchart TD
    lines["the plan's drawn lines<br/>(pieces of one line joined)"] --> run{"four lines or more, where the step<br/>from one to the next repeats?"}
    run -- "no" --> none["nothing"]
    run -- yes --> place["a place: every line in it and 1.5 m round it, with an id"]
    place --> ai[/"two blind looks: the AI says by id what each line is:<br/>tread, side, handrail, cut line, arrow,<br/>not of the stair, cannot tell"/]
    ai --> order{"code: the longest row of steps<br/>the lines called tread make"}
    order -- "both looks name<br/>three treads or fewer" --> alone{"is code alone sure<br/>of a stair here?"}
    order -- "four or more, and they make<br/>no row or no outline" --> ask
    alone -- no --> none
    alone -- yes --> ask
    order -- "a row" --> outline["the outline through their ends,<br/>to the sides and corners drawn there"]
    outline -- "four treads or more left:<br/>the next row" --> order
    outline -- "each row, by itself" --> is{"is it a stair?<br/>a sign on the sheet, nothing against it,<br/>both looks see one"}
    is -- no --> ask["a question, with the place"]
    is -- yes --> sure{"is its outline right?<br/>no doubt in either look,<br/>and both give the same"}
    sure -- no --> ask
    sure -- yes --> low{"is this the lowest storey?"}
    low -- yes --> kept["no hole in this floor,<br/>and no question"]
    low -- no --> up{"a stair in the same place<br/>on the storey below?"}
    up -- "none found, or not known<br/>how the two stand" --> ask
    up -- yes --> hole["the opening: HoleIn,<br/>under the storey below"] --> gate{"validator:<br/>add_hole"}
    gate -- Refused --> ask
    gate -- Accepted --> held[("the BIM model")]
```

**Two words, kept apart.** `is_stair`: it is one. `outline_sure`: its outline is right. A stair can be sure and its outline a question; the first run (W1.320) had one word for both, and five wrong outlines were called sure.

**1. The place** (`stair_lines.py`, on the finder in `stairs.py`). **One rule: the step repeats.** What carries one tread line to the next carries that one to the third. With no turn in the step it is a straight flight; with a small one, a curved flight. There is no list of stair kinds.

- **The going** is 220 to 400 mm, measured between the middles of two lines: Approved Document K, table 1.1, the numbers of [second space](#second-space). Three goings alike make a flight. A tread is 0.6 to 2.0 m wide.
- **Alike** means each line lies within 15 mm and 6 degrees of where the step before says it should, and ends within 60 mm of the tread's ends. Printing at 1:100 moves a line by about 5 mm; these limits are our own judgement. To find a place, a line that the cut line stops counts from the first going on.
- **A hatch is no flight.** Where other lines run along the middle of the goings, in more than one going of four, the lines are a hatch, a fill or narrow boards.
- **What is offered.** Dashes and pieces on one line are one line (150 mm between them at most; not over a side that runs between two flights), a curve is one line. Left out: hatches (four lines or more beside each other within 200 mm; twelve for a line as long as a tread, which has a nosing, a riser and rails near it), a wall's filling
  (more than eight short lines of one length), scraps, and the sides of a painted area (`DoorSheet.areas`: a shape filled in the colour of its own edge, pale or thicker than 0.8 mm on paper; each shape by itself, at any slant).

**2. The words** (ids L; prompt `bim/reader/floor/prompts/stairs.v1.md`). The AI sees the place as printed, and with the ids, whole and in quarters. It gives each id one word, and never a size, a place or a count; an answer without [the shape that the check counts on](faults.md#whose-fault-is-it-the-ais-answer-or-our-check) is refused. Each look is a fresh session in a folder with the pictures alone.

**3. The measuring** (`stair_labels.py`). Every limit below is a size of a house or of the pen, our own judgement where no source is named; none is taken from one job.

- **A row is a run, or a stair with its turn; not yet a staircase.** Florin's rule (29 Dec 2026): a staircase is one object for each floor climbed, all its runs together, and a run is only a part of it. This code sees one plan at a time: it joins runs only where winders, a quarter landing or a half landing are drawn between them, knows no storeys and gives no count. Two runs of one staircase can come out as two sure stairs (P555).
  "Stair" in the rules below means what one row gives.
- **As many stairs as rows.** The longest row of treads is one stair. The treads left are tried again, until fewer than four are left or they make no row. Each stair has its own outline, sign, doubts and question. Two rows whose ends stand within 1.6 m (a landing) with nothing drawn between them: one stair or two? A doubt on both.
  The two looks are matched stair by stair (30% shared); one that a single look sees is a question. A stair that code alone is sure of, where neither look has one, is a question too. A place sees 1.5 m round it, so a stair may be found from two places: the one found at its own place stays (`once`).
  Treads that give no outline are a question of their own, unless most of them stand in a stair that is held or asked about.
- **A tread is cut where a side or a handrail crosses it,** or would, 150 mm further on (a post stands there): one line drawn is often the treads of two flights, or runs on past the stair as a wall's face or a dimension line.
  **It is cut too where two other treads or more end on it**: there it is the side of their flight, and what is left past them may be a tread of the next one (two things drawn in one line).
- **Two pieces on one line are one tread** with 300 mm between them at most, or more where the cut line runs through the gap; never with a side between them, and never longer together than the longest tread drawn in one: those are two flights beside each other.
- **In order.** Two treads beside each other are a going, two that lean by 13 to 60 degrees and meet at a post are winders, more is a corner; two flights beside each other have a half landing. Its far side is a line the AI calls a side; else the nearest line that runs from side to side of the landing; else a wall in pieces round a window. A line that covers most of it only (a cupboard) gives a depth in doubt. Each side of a tread goes with the nearest tread. A tread that the cut line stops goes on past it.
- **The width** is that of the treads most others are as long as. One cut short, or one a little longer, gets its flight's width. The two treads the others are measured from are the pair that says where most of the others end. Treads drawn up to a handrail go on to the side of the stair, if one is drawn within 150 mm past it.
- **Past the cut line** a plan often draws only the flight's last step. A line called tread, straight on within 4 m, is that step when the cut line runs between and both sides of the flight are drawn all the way. Else it is a doubt. With no such line, a flight that the cut line stops is in doubt when both its sides run on 0.8 m past its last tread and no other stair stands there: the rest is hidden, not absent.
- **A stair begins and ends square to its flight.** After winders at the foot or the top one more line comes, through the post and square to the flight, whatever the AI calls it (it is a side or a wall's edge too). It must turn about as much as the winders do (1.5 times the most at the outside). None there, or one slanted step only: a doubt.
- **The outline** runs through the ends of the tread lines, one side and then the other. Round a corner it takes the square corner where the winders' ends lie on it or lines are drawn along it, and an arc where they do not. Nothing drawn that shows either: a doubt. Posts, strings, handrails and rounded ends are outside it. **The well** between two flights beside each other is in the opening, not in the stair.
- **Words and steps disagree: the outline is a question.** Any one of these, in either look:

| Doubt | When |
|---|---|
| a line left over | a line called tread fits no step and stands within 300 mm of this stair, or straight on from its end (the rounded end of a step does not count) |
| one stair or two | another row's end stands within 1.6 m of its own, with nothing drawn between |
| its end | it ends on a slanted step, and no line square to its flight is drawn there |
| the rest hidden | the cut line stops it, and both its sides run on past it with no last step and no other stair there |
| its corner | nothing drawn shows where the outer side runs round a corner, or how deep a landing is |
| one missing | two goings or more between two treads, or a line just like a tread, in the next one's place, that is called something else |
| goings not alike | one is 30% or more off the middle one of its flight |
| the width | no two treads beside each other are alike, or one is 100 mm longer with no side drawn there |
| no row | the lines called tread make no four steps in order, or the outline crosses itself: no outline at all, and they are asked about at their own place |
| the two looks | more than 3% of one outline lies outside the other: a question, however tidy one of them is |

**Signs that it is a stair**, any one (`stairs.py`); the AI's word alone will not do:

| Sign | What code looks for |
|---|---|
| an arrow | a drawn line or curve that runs along the flight across three treads or more, inside its sides, and stays in the stair |
| step numbers | three whole numbers or more, printed one tread after the other, in order |
| the sheet's word | stair, steps, riser, up, down, dn, or ST. and a number, printed in it |
| a turn | two flights round a corner, or a flight and three lines that turn on after it (two winders and what follows them): no boards do that |

**Against it**, any one: the same lines run on past one side (boards, tiles, a rack); two lines or more, 205 mm or more apart, run the other way across the whole flight (tiles); more than 36 risers without a turn (Approved Document K, paragraph 1.17, asks for a turn).

<a id="up-to-the-break-line"></a>
**Up to the break line** (`stair_cut.py`, W1.416, [ADR 0196](../../decisions/0196-a-stair-that-starts-here-comes-off-up-to-its-break-line.md)). A plan is cut at a height. The steps below it are drawn solid; past the break line they are dashed, dotted or not drawn. So the drawing says which side is there, never the size of either:

```mermaid
flowchart TD
    c["the pieces that either look<br/>calls cut line, on this stair"] --> one{"one line, near straight, that<br/>crosses one flight from side to side?"}
    one -- no --> none["up_to: empty,<br/>the drawing does not tell"]
    one -- yes --> two["the outline in two, at that line;<br/>the other flight and the well<br/>are never cut"]
    two --> solid{"on one side 3 steps in 4 drawn solid,<br/>two at least; on the other<br/>1 in 4 at most?"}
    solid -- no --> none
    solid -- yes --> up["up_to: the solid side"] --> way{"do three numbers in turn rise to the<br/>line? else, with no numbers, is an<br/>arrow's head at its end by the line?"}
    way -- "yes, and no word 'down'" --> climbs["climbs: it starts on this floor"]
    way -- no --> not["not said"]
```

- **One line:** all its pieces within 0.25 m of the straight line from end to end (a zigzag, or two lines beside each other). It may stop 0.3 m short of the flight's side, or run past it. One that crosses two steps at 55 degrees or more runs along the flight, as an arrow does, and is no break line (W1.452).
- **Solid:** one piece drawn with no gap over 60% of the step on that side of the line. The file's own dashed lines (`DoorSheet.dashed`) never count; loose dashes are short pieces. Pieces of a step under 0.3 m say nothing.
- **A number** is one or two decimal digits. A lone "²" or a number in a ring, as an area printed in the stair may leave, is none, and stops nothing (W1.463).
- **An arrow points up**, as plans in the UK draw it. The word DN or DOWN in the stair makes it say nothing.
- `stairs.json` holds both, `up_to` and `climbs`; a file without them stops the list's run, so the step `measure` is run again on the saved looks (no AI). Tests: `tests/test_stair_cut.py`.

**4. The opening.** What the list does today is simpler, and needs no place between the floors: [each stair comes off the room it is drawn in](quantities.md#stair-opening), from `stairs.json`, which `proto/w1232/stairs.py` writes. The full way below (`stair_offer.py`) is tested on drawn storeys only: no reading runs it, but for `opening`, which joins the stair and its well into one ring.

- **Which floor the hole is in.** A stair is drawn on the storey it leaves and on the one it reaches. So a stair here whose place covers half of one on the storey below (of the smaller of the two, as the lower plan stops at the cut line) came up through this floor. On the lowest storey no stair makes a hole; one that is not sure to be a stair, or whose outline is not sure, is asked about all the same.
- **Offered only where** it is a stair, its outline is sure and a stair stands under it. On a storey above the lowest everything else is a question with its place: not sure to be a stair, an outline in doubt, none found below, one below with none here, how the two storeys stand not known, a hole the validator refuses.

**Code alone** (`stairs.find`, W1.320) also follows a stair round its corners. It is used for one thing now: where code is sure of a stair and neither look has one there, that is a question. Its rules round a corner: from a flight's last tread, a line that starts near its inner end (350 mm, room for a post) and is turned 10 to 100 degrees on about it is a winder,
or the first riser after a quarter landing. After a landing (turned more than 60 degrees in one step) there are two goings or more, or one riser: a line drawn in one piece, where the landing is closed on its two other sides and nothing is drawn along behind the riser as a wall or a handrail would be. A landing does not follow a winder.

**Which floor loses what.** The list takes each stair off the room it is drawn in, on its own plan ([W1.372](quantities.md#stair-opening)). For `offer`, still open: [Measuring](measuring.md) stands: the steps drawn standing on a floor are no floor there, and a room under the stair, closed by its own walls, keeps its floor. The floor above loses one hole. How several runs become that one hole, nothing taken off twice, is not designed: `offer` makes one a run.

**Limits.** Runs are not joined into a staircase, nor counted (P555). A stair is measured as this plan draws it: one that stops at the cut line, where its two sides do not run on, ends there and can be sure (P554). Fewer than four lines called tread that stand beside no stair are dropped with no question. Not found: a flight of fewer than three goings, a spiral with goings under 220 mm at the middle, treads drawn as boxes with no line shared, treads painted first and then drawn round on the very same points (P433), a page that is a picture. A step with rounded ends counts at the stair's width. A tread hidden behind a wall drawn over it is not seen. A word "void" near a stair is not looked at (P431). The walls beside a stair are not
taken from it.

**Tests:** `tests/test_stairs.py`, `tests/test_stair_labels.py`, `tests/test_stair_cut.py`, `tests/test_stair_offer.py`, drawn cases only. **Results**: [the stairs](../results/inside.md#result-of-the-stairs), on the houses it was mended on; [on new houses](../results/inside.md#result-of-the-stairs-on-new-houses); [after the second mend](../results/inside.md#result-of-the-stairs-mended).

<a id="open-lines"></a>
### Open lines and edges along a wall (built, W1.244, W1.245, W1.336, W1.349)

Where a held wall ends free, code draws a line from its end straight ahead to the next wall, and the AI says what stands there. Where the wall is only a nib inside one
room, that line cuts the room in two. A look at 26 wrong rooms on seven houses beside the paper (W1.336) found ten of them cut so, with nothing on the paper under the line. This shows how code decides. Used today by the rough
[rooms reading](../results/inside.md#result-of-the-open-lines).

```mermaid
flowchart TD
    line["a line of ours at a gap, cut where the<br/>space on either side of it changes"] --> both{"does the AI say open between rooms, does a room not<br/>fit its printed area alone, but fit it together with<br/>a nameless space, and has neither<br/>another it would fit with?"}
    both -- "yes" --> sign2{"a sign of a wall<br/>or a door on it?"}
    sign2 -- "no" --> gone["that stretch goes:<br/>one room, proven"]
    sign2 -- "yes" --> asked
    both -- "no" --> wide{"does the AI say open between rooms,<br/>and is the stretch the two sides<br/>share over 2 m?"}
    wide -- "yes, whatever is printed" --> sign{"does a wall that was seen and is not held lie<br/>along it, or meet it and part the two if it stood;<br/>or does a door shut along it?"}
    sign -- "no" --> joined["the stretch goes: one space with all its names,<br/>held as assumed; one question with its m2<br/>and the sum of the areas printed in it"]
    wide -- "no" --> wall{"does it close an opening in a wall:<br/>2 m or less, a wall that runs its way<br/>ending at both its ends?"}
    wall -- "yes" --> stays["the line stays"]
    wall -- "no: it stands<br/>on nothing" --> named{"is no area printed on either side, and<br/>nothing at all on one: no name,<br/>no text without a place?"}
    named -- "yes" --> sign
    named -- "no" --> stays
    sign -- "yes" --> asked["the line stays, and one question says what was<br/>seen there: is it open, or do they stay two?"]
    asked --> stays
    stays --> check{"each room beside it: is an area or size<br/>printed for it?"}
    check -- "yes" --> area["the BIM model's room-area check:<br/>agrees: held as sure;<br/>disagrees: held as assumed"]
    check -- "no" --> mark["held as assumed (W1.245);<br/>one question for each line"]
```

- **A line on nothing cuts no room that prints one name (W1.336).** It is code's own guess. With no area printed for either side it goes whatever word the AI gave it, the glazed screen at a wall's end too: a shower screen stands inside its room. With one printed,
  only a line the AI calls open between rooms can go: by that area, or because it is over 2 m. A
  [glass screen](#glass-screens) drawn from wall to wall is no line of ours, and stays.
- **A space ends at walls, so an open line over 2 m parts nothing (W1.349, Florin's rule).** A kitchen and a living room with no wall between them are one space and keep both names, as [measured](measuring.md) for open plan rooms.
  An area printed for one side, or for both, is no reason to keep the line, even where each side fits its own. The space is held against the **sum** of the areas printed in it, and its question says whether that agrees within 5%.
  Where one of the names prints no area, nothing is compared, and the question says so.
- **But a sign of a wall or a door keeps the line (W1.349).** On P-011 a wall was traced where two such lines ended, and the BIM model refused it (its faces are not parallel): the rule above made three spaces one. So the line stays, and is asked about,
  where a wall the reading saw and does not hold, refused or not measured, lies along the stretch, or meets it and would part the joined space if it stood (one that is flat, crosses itself or has a corner turned inwards stays a sign: no space can be told beside it, W1.563); or where a door's leaf shuts along it. A curve is no door there when its leaf is under 0.6 m **and** its hinge stands at no wall, held or seen:
  so is the round end of a bath, which parted an ensuite on F-005. Whether the leaf is drawn does not tell them apart (the bath 0.71 of it, true doors on that plan 0.67 to 0.69), and a door in the middle of a wall we missed still counts. "Meets" is within 1.6 mm on paper (`END_MM`, how far off a
  traced end may be). **To meet the line is not enough:** on F-005 a refused wall stands on a line across one landing and ends free beside it, and that landing is one space. A refused wall counts as it was read, before any of its ends was moved.
  A refused strip that code found counts by its faces on the paper: the cut at the wall it runs into (`square_cut`) can run one face off by hundreds of metres, or leave none, where that wall's side is nearly parallel to it (P617: no wall is lost by it on 43 readings). One with a face
  too short for the BIM model is no sign, and is named (`seen_with_no_length`). One that lies for
  half its length or more in held walls is one of those seen twice, and no sign. One sign on any stretch that closes no opening in a wall keeps every line between those two spaces. A door in an
  opening of a wall does not, where the two are also open to each other past that wall's end: a door in a wall one can walk round parts no space. A sign comes before a print: a room and a nameless space may fit the printed area together by chance. **This rests on two houses,** P-011 and F-005, and on their shapes drawn as tests. Asked also where both sides fit their printed areas.
- **A wall run on through its opening** ([W1.356](reader-walls.md#a-wall-runs-on-through-its-opening-built-w1356)) is a wall held, like any other: its gap gets no line of ours. Were the BIM model to refuse it, it is no sign of a wall either, for nobody read it there.
  Any other refused wall is one, a wall [measured to its hatch](reader-walls.md#walls-with-a-hatch-and-no-line-behind-it) too, though it is assumed (W1.452).
- **What counts is the stretch the two spaces share,** not the length of the line. A line may run on past the end of a wall that comes down to it: 3 m open on one side of that wall and 1.9 m on the other are two openings.
- **A nameless space beside a room short of its printed area stays apart** at a line of 2 m or less, or one the AI does not call open: it may be that room's.
- **Only the stretch two spaces share goes.** A long line may have one space on this side and two behind it, one of them with its area printed: the stretch beside that one stays.
- **Weighed, not built: more that would keep a line.** Any text at all in the nameless space, or a door that swings anywhere in it, not on the line. Together they undo 7 of the 9 rooms mended on known floors, for what they read there is door tags, notes and the room's own
  entrance door. Every joined space is assumed and asked about, so a wrong join is never silent. Fittings are not looked for.
- **2 m.** On known floors the openings that stand in a wall are 0.88 to 1.56 m wide on four houses; the next ones are 2.43 m and more, on two. **A known limit:** a cupboard with no name behind an opening of 2.1 m becomes part of the room, assumed and asked about.
- **Known to be wrong, and kept for now (P612):** a gap in a wall with no door in it does not split a room (Florin, 29 Dec). Here a line of 2 m or less stays between two names or beside a printed area, door or not. Three houses have a
  sliding door in just such a gap, 0.90 m wide, and there the two are real rooms. Such a door is found where the wall is held through the opening, and lost where a reading stops the wall there. So two spaces and a question is the safe answer until that is mended.
- **The danger:** where the reader never saw a wall, and no door is drawn in it, the line was the only thing between two rooms, and now they are one. So nothing joined this way is ever held as sure, and the question says where to look.
- **"Fits" is `room-area`'s own 5%,** read from the BIM model's checks. No check and no tolerance changed, and every room is still offered and may be refused.
- **At 2 m or less, where an area is printed, only it can take a line away.** Such a line between two named rooms stays, also where both areas say it is in the wrong place: `room-area` then marks both rooms.
- **One room, one space.** Where a space would make two rooms whole, or two spaces would each make the same room whole, nobody knows which: every line of 2 m or less stays.
- **So the printed area is used up there.** A room made whole this way fits its print because the print chose it. A wrong pair could fit by chance.
- **A room that rests on an open line, with nothing printed to check it, is held as assumed (W1.245).** Where the line stands is a judgement, not a drawn wall. A printed area that
  agrees clears its own room only: 5% of a large room can be much of the small one beside it. An open line that lies along a held wall all the way marks nothing.
- **Joined is asked even where another open line of the same space is asked about:** those are two doubts.
- **One question for each open line,** naming every room beside it. It also says what is sure: the area of all the rooms joined by open lines, together, where
  every other edge of theirs is held and none is assumed. No area is called sure where another side is open to no closed space, or where one of these rooms does not fit its printed area. The
  BIM model's own assumed basis and questions are used; a room with two such lines points to one of the questions, and both name the room.
- **An edge that lies along a held wall names that wall.** An open line, an assumed line or a pier's side may run along a wall's face or end, within the 10 mm of
  `room-edge`. That stretch is offered as the wall's face or end, the rest as it was. The outline keeps its shape. An edge with no length to the BIM model (two walls' corners rounded to the grid) is left
  out: one such scrap refused the whole room (`room-closed`).
- **Nothing goes in silence.** The lines kept by a sign are listed too (`open_kept_by_a_sign`). The stretches taken away are listed in the run (`open_stretches_gone`; those no print proves, `joined_not_proven`).
- **Limits.** Only a room and one nameless space are tried at a time: where neither of two nameless spaces makes the room whole by itself, it stays cut, and marked. That is where an area is printed.

<a id="glass-screens"></a>
### Glass screens (built, W1.249)

A thin glass screen parts two rooms, but it is no wall the BIM model can hold: it is thinner than any (P272), and the first look is told not to trace it. So two rooms ran together. The BIM model has a place for it already: an
edge of kind `other` with the screen's id. This step finds such screens. Used today by the rough [rooms reading](../results/inside.md#result-of-the-fresh-run), once, after the look again.

```mermaid
flowchart TD
    room["a room held with two names or more,<br/>or larger than its printed area"] --> code["code: every straight line drawn across it,<br/>from side to side"]
    code --> ids["each one line S1, S2 ... on a picture;<br/>lines close together are one"]
    ids --> ai{"the AI, by id:<br/>glass screen?"}
    ai -- "not a screen" --> none["nothing"]
    ai -- "not sure" --> ask["a question"]
    ai -- "glass screen" --> edge["an edge down its middle:<br/>no wall, no thickness"]
    edge --> named{"a room named on both sides?"}
    named -- "yes" --> sure["both rooms measured as any other"]
    named -- "no" --> area{"does the room fit<br/>its printed area?"}
    area -- "yes" --> sure
    area -- "no, or none printed" --> marked["held as assumed, with a question:<br/>the glass may stand inside the room"]
```

- **Only where something says a side is missing.** Looked for everywhere, a shower's glass would cut a bathroom in two. A named room open to a space with no name, with no area printed, is not looked at: nothing on the sheet says a side is missing.
- **What code calls a line across:** it starts and ends within 50 mm of a side (the slit of [ends run on](reader-walls.md#ends-run-on)). A hole in it is no wider than 2 m, two door leaves. Lines within 150 mm of the next are one screen; a band wider than 200 mm
  is a floor pattern. A line within 300 mm of the wall beside it all along cuts off no space, and one shorter than 0.5 m closes no way through.
- **The AI gives only the word.** Code has the place and the length.
- **Pieces of one line** are joined longest first: a piece joins the first line it lies on, both ends within 5 mm and within a degree. No rounded place or angle decides, so a nearly level screen with a door in it stays one line, and another line close by does not part it (W1.250).
- **Limits.** A curved screen, one that turns a corner, and one that ends on nothing are not found. Glass between a room and the open outside is not looked for: that space is no room yet. A screen's length and area are in no quantity (P272).

<a id="room-names"></a>
### Room names, areas and sizes (built, W1.240, W1.241, W1.337)

The sheet's own numbers are the only second opinion on a room. Before W1.240 code read a name only straight above a bare area, so on most sheets
nothing checked a room. Used today by the rough [rooms reading](../results/inside.md#result-of-room-names).

This shows how a line of text becomes a room's name, and where its number comes from.

```mermaid
flowchart TD
    lines["the page's text lines: words, place,<br/>font, height, colour"] --> say{"code: what is its shape?"}
    say -- "a tag, a level, a dimension,<br/>a load, a long note" --> out["not taken"]
    say -- "a number, an area,<br/>a width x length" --> label["code: lines printed under each other<br/>are one label"]
    say -- "words: T1, T2 ..." --> ai{"the AI, by id:<br/>what is it the name of?"}
    ai -- "room" --> label
    ai -- "home or storey" --> label
    ai -- "no room name" --> out
    ai -- "cannot tell" --> q["a question; the name of a space<br/>that prints no other, with that question"]
    label -- "of a room" --> name["a room's name, as printed"]
    label -- "of a home or a storey" --> home["names no room: its area is<br/>checked against the floor's sum"]
    table["the sheet's room list:<br/>rows that end in an area"] -- "by number, or by a name printed<br/>once in both" --> name
    label -- "an area, tied to no name" --> lone["area read, no name:<br/>listed with an id and its place"]
    name --> can{"can the print be this space's?"}
    can -- "over twice the space, or it fits<br/>the whole floor instead" --> no["not used: the space as measured,<br/>assumed, a question with both"]
    can -- "yes" --> check["the area to check against, with its source,<br/>to the BIM model validator: room-area"]
```

- **Every number is the page's own text, and carries its source:** printed at the name; from the sheet's room list; calculated from printed sizes
  (width x length, multiplied by code); or summed, naming each part.
- **The AI says which text is a room's name; no list of words does (W1.337, [ADR 0152](../../decisions/0152-the-ai-says-by-id-which-text-names-a-room.md)).** `asked` gives every line on the plan that is words an id. Only its shape
  leaves a line out: a tag (letters stuck to a number), a level, a measure, a load, a scale, or more than six words. `look_names.py` asks once a reading, before
  the first build; the looks again use the same answer (`names.json`). The words are kept as printed, a slip of spelling too.
- **Doubt is a question.** A text the AI cannot tell is asked about: where its space prints no other name it is that room's name with the question on it, else it names nothing. A text code alone reads as a name and the AI says is none is asked about too; it names no room.
- **A second text in a named space.** Such a text, doubted or denied, inside a space that has its name may be a second room behind a missed wall. The space keeps its name and is not sure: one question a storey, as for [a second space](#second-space). A printed area that fits does not clear it.
- **One question a storey for each cause:** names in doubt, second texts, prints that are not the space's own, prints larger than the space. Each names its rooms.
- **A home's area is never a room's.** A line the AI calls a home's or a storey's keeps its words, so it stays apart from the room's name printed above it ("Floor area 91.5 m2"). A line that is only GIA or NIA (or in full, gross or net
  internal area) and a number is no room's whatever the AI says: a home's when the AI says so, else an area with no name. "Area: 4.04 m2" under a name is still that room's.
- **With no answer file** (a reading made before W1.337) code decides alone, as it did: by the sheet's style and the word list, and reads the same names as before. One hole is left there: "GIA" on a line of its own, its number under it, below a room's name.
- **The style** (code alone, and told to the AI as S1, S2 ...): a sheet writes its room names in one font, height and colour. The same words on an outside dimension
  string or in a note are written in another. With no area and no number on the plan, the style is the one most room words are written in.
- **A printed area that cannot be the space's (W1.337)** is not used as its area: one over **twice** the space (`PRINT_MOST`), since then more than half of what it
  measures lies somewhere else; or one that does not fit its space (5%) and fits all the floor's spaces together. The space is held as measured, assumed, with a question that gives both.
- **A print larger than its space by over 5%, up to twice,** may be right: a false wall may cut the room. The floor's number is still our outline, assumed, with a question that gives both
  ([floor area](bim-model-inside.md#the-quantities)).
- **The label of a home or a storey** names no room. The homes' areas are added up and compared with all the floor's spaces; more than 5% apart is one question, since a home may have more than one floor.
- **A size under a lift, a shower or a stair is the product's**, not the room's.
- **Every line that holds an area is in one of three places:** tied to a name, a row of the room list, or listed as "area read, no name" (`A1` ...) with
  its text and place. That goes for the whole sheet, and also for totals, windows, a line with two areas, and an area code sees but cannot read ("12,5 m2").
  Those on the plan are asked about. An area is seen by its unit: a digit, then m2, m², sq m or sqm. One in square feet only, or with no unit, is not seen.
- **Names have no such rule.** A line with a room word that is a note, a title, or over six words is not listed when it holds no area.
- **A size code cannot read** ("3 x 4", with no unit) is left out; the name and the area beside it stay.
- **Number over the name, or under it:** what most of the sheet's labels with a number start with, the number or the name, is how this sheet writes.
- **A strength is no room number:** 7.3N, unless the sheet's own room list has it.
- **A drawing's title is no room:** it stands off the plan, or its last word is "plan" beside a storey word or a scale. "Open plan" is a way to lay out a room.
- **The name and the list disagree:** the number at the name stands, and the difference is a question.
- **Two rooms open into each other** are checked against both areas added up; with one of them not given, the space is not checked.
- **The words are data** (`room_words.json`). Where the AI was asked, no word makes a text a room's name; the words still read the rows of the sheet's room list, say which names take no printed size (a lift, a shower, a stair), and find the names code reads that the AI denies or was not asked about, which are questions. No word is added for a new sheet.
- **Limits.** A row of the room list that no name on the plan matches is kept in the output, not asked about; one number with two areas in the list
  leaves its room not checked. A bare decimal printed with a name, such as a level, reads as the room's number. Text inside a picture is not read. Width x length is
  proved on cases drawn by code only: no counted plan prints one for a room.
