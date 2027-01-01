# Openings, and the inside doors (the drawing reader, a whole job)

**What this page is for:** how an opening is found, and how inside doors are found, told and sized.

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → [drawing reader](bim-reader.md) → [a whole job](bim-reader-job.md) → **this page**.

## 6. Openings

**Purpose:** every window and outside door on its wall, with its size, through the BIM model validator
([bim model](bim-model.md#openings-in-walls-w1216)). The prototype read sizes well where a schedule exists (79 of 79
accepted sizes printed on two jobs) and placed them badly: from a box on the elevation, good to centimetres, with 14
to 15 openings a run on no wall at all.

**What of this is built** (W1.318, W1.325, a prototype step on held outside walls): the place and the width from the plan, the size from the schedule by
its tag, the labels by id from a longer list, the add. Where it differs from the design here, [as built](reader-windows.md#outside-openings) holds. A height off an elevation is now [two numbered lines](heights-off-elevations.md), named by two looks: its checks are built, nothing calls them (W1.437). **Not built:** the boxes on the elevations,
so no height or sill from them; arched heads; an opening in a gap wall; the look-again round. [The list](quantities.md#windows) counts its windows (W1.389), not its outside doors (P890).

This shows the sources and where they meet, as designed: the plan gives the place and the width, the schedule or the elevation
the rest.

```mermaid
flowchart LR
    plan["each floor plan:<br/>the walls offered"] --> of["opening finders (code, plug-ins):<br/>a gap in the wall with frame lines,<br/>a door swing, a tag beside it<br/>candidates K: host wall, offset, width"]
    gapw["a wall from a gap candidate"] --> kg["one K over the whole wall"]
    of --> lab{"the drawing expert labels K:<br/>window, outside door, garage door,<br/>not an opening"}
    kg --> lab
    sch["schedule drawings: rows R:<br/>tag, width, height, sill<br/>(text items, parsed by code)"] --> match
    el["elevations: boxes E<br/>(closed frames on a wall face):<br/>height and sill by code"] --> match
    lab --> match["code matches: by tag where tags are printed,<br/>else by side, storey and place along the wall"]
    match -- "matched" --> o["OpeningIn: wall, kind, offset, width,<br/>height, sill, shape"]
    match -- "plan only, or size only" --> left["listed: found, not matched;<br/>a question; never dropped"]
    o --> add["add_opening, before the storey closes"]
```

- **The place comes from the plan.** The opening sits in a wall code already measured, on its own storey. So an
  opening on an upper storey has a wall. Near an outside corner the offset may lie on the longer face
  ([bim model](bim-model.md#openings-in-walls-w1216), built by W1.219).
- **The width.**

  | What is printed | Width | Offset |
  |---|---|---|
  | a schedule row, or a size printed beside the opening | the printed width (`schedule`, `dimensioned`) | the printed width is centred on the plan gap: the gap's centre less half the width (`calculated`). More than 50 mm between printed width and gap is a question; both are kept |
  | nothing | the plan gap's width (`scaled`) | the gap's near edge (`scaled`) |

  An elevation never gives a width: a bay face seen at an angle is drawn narrower than it is.
- **Height and sill.** From the schedule row where it prints them (`schedule`). Else a height printed on the
  elevation (`dimensioned`). Else the elevation box measured by code (`scaled`): height is the box's; sill is the
  box's foot above that storey's floor line, and the floor line is the H candidate step 5 picked on the same
  drawing. Where step 5 picked no floor line on that drawing, the sill is `missing`. A door's sill is 0, or below 0
  down to its wall's `foot_below`.
- **A side with no elevation, and no schedule:** height and sill are `missing`, each with a question. The opening
  is still added (place and width known) and waits.
- **Labels into the BIM model.** Window is `OpeningIn` kind `window`. Outside door and garage door are kind `door`;
  the label is kept in the run report, since a garage door is priced apart. Not an opening adds nothing and is
  traced. Shape, per elevation box: rectangle or arched. An arched head goes in as `arched`; the BIM model holds it
  as its rectangle to the crown, assumed, with a question (parking lot P250).
- **A row with numbers that disagree** (sill plus height is not the head) keeps what is printed, with a question.
- **Order.** Storeys, then the walls of a storey, then its openings, then the close: a closed storey takes no more.
- **Found but not held.** An opening is real even when it cannot be added.

  | Case | What happens | Counts against |
  |---|---|---|
  | wall held; place and width known; height or sill not read | added with those numbers `missing`: the BIM model holds it and its quantities wait | its own wall, once the numbers come |
  | wall held; the BIM model validator refuses the opening | the look-again round; then listed with the refusal and its read area | its own wall, in the list only |
  | its wall is not held (refused, a pier, an open side), or no wall was matched | listed with what is known | **no wall.** It is never taken off the area of walls that are held |

  How the list meets the net wall area is question 3 for Florin.

<a id="inside-doors"></a>
### Inside doors (built, W1.254)

This shows how a door gets its wall, its kind and its size. Code does every step but two: the AI says, by id, what stands at each place, and what a schedule's heading code does not know holds.

```mermaid
flowchart LR
    plan["the plan's lines<br/>and curves"] --> sw["door curves:<br/>hinge, width, leaves"]
    held["walls held"] --> k{{"places K on a held wall:<br/>a curve that shuts in it,<br/>or a break in both faces"}}
    sw --> k
    ink["the page as seen:<br/>is the face drawn here?"] --> k
    held --> two_j["two jambs a door apart,<br/>and a sign the wall is not whole:<br/>door_openings.py"] -- "no place<br/>there yet" --> k
    k --> ai["the AI, by id: single, pair, sliding,<br/>no door, outside, lift, not a door,<br/>cannot tell"]
    sch["door schedule:<br/>headings name the numbers"] --> size["size, with every doubt"]
    sch -- "a heading that names a leaf or<br/>a hole, and words we do not know" --> col["the AI, by id: that size,<br/>neither, cannot tell"]
    col -- "code reads the number;<br/>always a doubt" --> size
    tags["tags on the plan"] --> near["the one door<br/>clearly nearest"]
    two["another plan of the floor<br/>that prints the tags"] --> fit{{"do the sheets fit?"}}
    fit -- yes --> near
    fit -- no --> q["question"]
    near --> size
    ai --> add["opening add:<br/>BIM model validator"]
    ai -- "not a door, but a swing<br/>is drawn, and no place stands<br/>where else it may shut" --> q
    size --> add
    size -- "any doubt;<br/>one from the schedule on<br/>many doors: asked once" --> q
```

- **The curve** (`doors.py`). Short lines joined end to end, all turning one way, on one circle 0.35 to 1.4 m in radius and open 50 to 200 degrees. A true curve is cut into short pieces first
  (`door_sheet.py`), so both are found alike. A part hidden by another leaf is bridged, up to 0.15 m.
- **Looked up by place (W1.387).** The pieces that carry a curve on are looked for in the squares of 0.1 m its circle passes through, not among every line of the sheet; the dashes that carry on from a dash are worked out once. This changes the time only, never what is found.
- **A curve drawn dashed (W1.260).** The dashes are joined first; then every test above applies, as for a whole curve.
  - A dash is a piece, or a few joined end to end, 6 to 300 mm long, free at both ends: no other line ends there.
  - The next dash is the nearest one ahead, within 0.15 m, in line with the last and on the circle of those before it. So a line that crosses, or a second swing, does not lead it astray.
  - Four dashes or more. Three quarters of the dashes, and of the gaps, are within 1.6 times of the middle one: even, but one may be hidden, and the first and the last may be cut short, never longer. Each dash runs along the circle, within 8 degrees and 1 mm at each end: a hatch or a stair's treads do not.
  - Dashes that go on for 0.5 m on no circle are a straight line. A curve that goes on, evenly dashed, in another size is no swing.
  - Limit: one dash over 0.15 m, drawn in four pieces or more, was carried on along its circle by the older rule before; there the two-sizes test does not hold.
- **Its wall.** Hinge and shut edge stand within 0.12 m of a held wall and run along it. Where a leaf opens against a second wall, the wall that is open there wins.
  Two leaves that hang on one side and shut against each other are a pair.
- **When the AI says it is the wrong wall (W1.307).** "Not a door", said of a place found by a swing, takes the place away, not the swing. A swing can shut along two lines from its hinge; code looks at the other one.
  If a place that stands is within 0.3 m of its middle, that door has its own answer (a break with no tag in an outside wall is none: it passes for a window). If not, the run saves it (`elsewhere`, saved as `loose_swings`), and [the list](quantities.md) asks there if a door is missing, unless a lost door, or a tag at no door, is
  asked about within 0.75 m already. Nothing is held from it. Known limits: a curve that is no door (a winding stair, a round corner) is asked about too: on six known houses 7 new places on 17 floors, one of them a door; on the unseen one 2, one of them a door. A pair
  with no tag is asked about once a leaf.
- **Is the wall open there?** This is read off the page as it looks, not off the file's lines: a file may hold the wall right through, clipped or painted over. Label or threshold in the doorway: still open. Drawn right through: a question.
- **A break with no curve** in both faces, 0.45 to 2.6 m wide, is a place too. The AI may call it a door; without a tag that stays a question.
- **An outside wall** with a room held on one side only is not asked about: that is an outside door. The saved run lists it with its tag and the hole its schedule row prints, and each tag at no door saved, with its place, also one given to a place the AI then calls a lift's door: [the list](quantities.md) reads both (W1.272).
- **The schedule** (`door_schedule.py`). Two rules, one for a column and one for a table (W1.256):
  - **A column counts only for what its own heading says.** Hole, frame, clear way, leaf, fire, room or mark: it counts only when every word of the heading is known for that kind (words in `door_words.json`). A count (number of leaves, quantity) or a thickness is no size, no mark, and no word about a width. A heading that names a leaf or a hole and more than we know is a question.
  - **A heading with words we do not know goes to the AI, once a schedule (W1.316, [ADR 0139](../../decisions/0139-the-ai-says-what-an-unknown-heading-holds.md)).** Only one that names a leaf or a hole, not both nor another sized thing, a size, no number, and stands once in its table.
    The AI sees the headings and four cells, and says by id: structural opening, door leaf, neither, cannot tell. Code refuses an answer the heading does not name, and reads the numbers by the same rules. "As per survey" and "incl. lintel" have one form and two meanings: no rule of code tells them apart.
    A size let through this way is never sure: the heading is its doubt, one question for all its doors. The answer is saved (`columns.json`) and stands for that heading in that file; a run with `--saved` and no answer reads nothing there, as before.
  - **A table is a door schedule only if** its headings give a mark and at least one size of a door, its leaf or its hole, or its own title says door schedule. Else it gives no rows, so no tags. A title line that speaks of doors, windows or a schedule is read like a heading: a word we do not know makes the rows questions, and so does a table where nothing says door. A bare "No" may be a row's number: a question. A schedule for windows too counts only with a leaf column.
  - **A door's size is sure only when every cell of its schedule row is accounted for (W1.259).** Each cell is one of three: empty or a "nothing" word ("n/a", "-"); fully read as what its own heading says; or free text with no number in it. Anything else, in any column, makes the door a question that names the column. A heading is a cell too: a number in it makes its rows questions.
    - No list of the ways a number may be written decides this. The forms that count as read are few, matched whole, and only under a heading understood for that kind:

      | Heading understood as | Read when the whole cell is |
      |---|---|
      | hole, leaf | the size its heading names, in mm, whole or ending in .5; words there ("to follow") are a question too. A bare "Leaf", with no word of size, may hold words ("solid") |
      | frame, clear way | the size its heading names |
      | mark | one code: letters and numbers joined by a dot, a dash, a stroke or an underscore; or a letter or two and a number |
      | room | names, and a number of one or two digits right after a room word (`room_words`), with a room word or nothing after it |
      | fire | 20, 30, 60, 90, 120 or 240, with FD or E before it, S or minutes after it |
      | thickness | one number under 300, whole or ending in .5, with or without mm |
      | count | one number of one or two digits |

    - **One size with words beside it (W1.316)** is read, and the words are its doubt: "820 x 2100 TBC" gives the size and the note "TBC", as printed. Any word is a doubt; there is no list of them. Not read: two sizes, any number left over, a word that names another
      thing (frame, clear, leaf in a hole's column), a single number with words. Such a size only fills a gap: where the row prints one with no words, or two of these differ, it stays unread. It is held as `assumed` with its question, an outside door's too.
    - A line with a number and no mark of its own may belong to the row above it or below it: both are questions.
    - The price is known: a column we do not understand that prints any number makes every door in it a question. Teaching the column its word is the way out, never a softer rule.
  - **A heading in two storeys (W1.316).** "DOOR LEAF" over "WIDTH" and "HEIGHT" belongs to both when the table's own rules show it: a level rule in the heading row, no upright above it between those columns, and one under it. Its words then go before each lower heading.
    Rules that do not show it, or a rule between the storeys that runs over half the table or more (it then parts two rows): a question, as before. A column understood without this keeps its reading.
  - **Every page of a file is read, in order (W1.258).** A page's first table goes on from the last table of the page before only when its columns stand at the same places and no other line is printed above it; then those headings hold. Overleaf, a mark written in another form than those before makes it and the rows after it questions.
  - A line between the rows with a word we do not know may be another table's title: the rows after it are questions. A floor's name is not, nor a row with only its mark filled.
  - **One cause, one question (W1.316).** The saved run lists apart what the schedule itself puts in doubt on each door (`by_schedule`). The same words on two doors of a storey or more are one question on the list, about all of them; each door still carries the doubt. Older doubts of an outside door's row do not reach the list yet (P381).
  - Not trusted: a second heading row that speaks of sizes, a mark with two different rows (over all schedules of the job), two columns that differ, a size wider than high. Where two rows or two columns differ, the first row or the smaller size is held, `assumed`; on the finder's list neither is (W1.446), for nobody chose between them.
  - **A pair** is held as both leaves together. Where the heading does not say one leaf or both, the printed hole and the drawn pair settle it when both are known and both agree within 15%; the door's source says so. Else it is a question.
  - Leaves wider than the hole, a hole more than 0.2 m wider than its leaves, or a width more than 15% off the drawn leaf: a question. With no leaf drawn, the break in the wall is the measure (W1.289): the printed hole, or the leaf where no hole is printed, more than 15% off it is a question. So is one leaf printed over 1.4 m.
- **The tag** (`door_tags.py`). To the door clearly nearest: within 1.2 m, and the next door 0.3 m further and twice as far. The same holds the other way round, tag against tag. A sign between two digits counts (5.66 is not 56.6); two marks that differ only in other signs take only a tag printed exactly so. A tag in two parts is joined when they stand side by side, or one right under the other in letters as high (W1.258); a part beside and a part below: neither. On the plan's own sheet a tag inside one door's swing is that door's.
  Two tags for one door or one tag for two: a question. The rooms in the row are checked against the names on the door's two sides: disagree is a question; not readable is one too when the tag came from another sheet.
- **Another sheet** (`sheet_fit.py`). Labels both sheets print (grid lines, room numbers) propose shifts; the held walls choose. More than half of the wall length must be drawn there, and 1.5 times as much as at any other shift. No fit: its tags are questions. On B-004 the eight right sheets fit at 58% to 76%;
  the ground floor's sheet laid on the first floor, 17%.
- **What is held** (`door_offer.py`). A sure size is the schedule's. A doubted one is `assumed` with its question, so no count by size takes it for sure. None printed: the drawn width, `scaled`, and a question. Status, the foot on the floor and heights are one question each for the storey.
- **Not found this way:** a door in a wall we do not hold (P440), unless its swing and leaf are drawn ([a door with no wall](#a-door-with-no-wall)); a swing whose hinge or open leaf stands by another wall that suits it better (P299: asked about when the AI says so, above); two jambs with no sign between them (P292, below). A tag with no door is listed, never dropped.

<a id="a-door-with-no-wall"></a>
#### A door with no wall (built, W1.377)

**Why.** Every place above is on a held wall. A door drawn in glazing, in a thin screen, in a single line or in a wall we did not trace has none, and was lost. What is drawn as a door is a door ([ADR 0174](../../decisions/0174-a-door-drawn-with-no-wall-held-still-counts.md)).

```mermaid
flowchart LR
    sw["a swing on the plan,<br/>its leaf drawn from the hinge"] --> p{"does a door<br/>stand there?"}
    p -- yes --> no["nothing"]
    p -- "no place, or its place<br/>is 'not a door'" --> pic["one picture of 3 m,<br/>a red line where it shuts"]
    pic --> ai["the AI, by id"]
    ai -- "inside door,<br/>cupboard door" --> f{"does it hang in front of<br/>an opening we hold, the<br/>sides between them closed?"}
    f -- no --> add["add_lone_door:<br/>place, width; assumed;<br/>one question"]
    f -- yes --> one["not held: one question<br/>on that opening"]
    ai -- "outside door,<br/>cannot tell" --> q["a question"]
    ai -- "screen or<br/>shower door" --> name["said by name"]
    ai -- "not a door" --> none["as before"]
    add -- "a held wall runs<br/>along it: refused" --> q
```

- **The sign** (`lone_doors.py`). A swing whose leaf is drawn: a line as long as its radius, from its hinge to one end of its curve. The leaf shuts at the other end. With a line at both ends, it shuts at the one nearer a held wall. A curve with no leaf is no sign: most are furniture.
- **A pair**: two such swings that shut against each other in line, within 0.15 m. One door, from hinge to hinge.
- **A door stands there** when the swing is that of one of our places, one that is not "not a door" and not an opening with no door; a file may draw the leaf shut, and then its line says nothing. Or when such a place runs the same way (within 45 degrees) no more than 0.5 m from the middle of the shut leaf. Some files draw a leaf's curve twice, or hang a pair clear of its wall.
- **In front of an opening** (`in_front`). A pair may hang at the front line of deep units, with the opening in the wall behind it. Whether that is the opening's door or a second one, as at the two ends of a small lobby, the drawing does not tell code. So the door is not held, nothing we hold changes, and one question stands on the opening: "the same door, or a second one?". All of these must hold, and none is a distance from the wall:
  1. the shut leaf runs as the opening's wall does, within 10 degrees, and lies clear of its face;
  2. along the wall it covers at least half of the narrower of the two;
  3. no other held wall crosses between them;
  4. at both sides drawn lines square to the wall close the passage, all the way from the leaf to the wall's face, and no further out than half a door's width beyond the two. A corridor is open there: its two doors are two. Its own open leaves can be such lines (P762).
- **The words**: `inside door`, `outside door`, `screen or shower door`, `cupboard door`, `not a door`, `cannot tell`. A cupboard's door counts, as it does in a wall: a cupboard, a store or a riser built into the house. A wardrobe and a kitchen unit are no door.
- **What is held**: the shut leaf as drawn, `assumed`, with the question "a door is drawn here and we hold no wall: is there a wall?". No wall is made up.
- **Its tag**: a tag no other door took, by the same rule of the nearest. Its size is the drawn one still (P760).
- **Saved** as `alone` in `doors.json`, and the AI's words in `near.json`. A saved run with no `near.json` lists the places as "not asked", and [the list](quantities.md) asks there.
- **Known fault** (P763): with no limit on how far, a real door across a narrow room lined with units is taken to be in front of the door opposite. One on F-012, 2.63 m away: asked about, not counted.
- **Not found this way**: a door with no swing (sliding, folding, shut), and one whose leaf is not drawn.
- [Result](../results/inside.md#result-of-a-door-with-no-wall)

<a id="two-doors-side-by-side"></a>
#### Two doors side by side (built, W1.495)

**Why.** Two doors in one wall, close together, become one place: from the first jamb to the last nothing reaches from face to face. It was listed as
one door, and nothing said so ([ADR 0234](../../decisions/0234-one-door-or-two-is-asked.md)).

```mermaid
flowchart LR
    p["a place the AI<br/>calls a door"] --> r{"all along it, on each side:<br/>which room is held there?"}
    r -- "two rooms on one side, each<br/>as long as a narrow door" --> q["in doubt: one door,<br/>or two side by side?"]
    r -- "one room, or<br/>none held" --> w{"a 'single door', wider<br/>than the widest leaf?"}
    w -- yes --> q
    w -- no --> one["one door, as before"]
    q -- "a person: two" --> two["counts two,<br/>'By your answer'"]
```

- **All along, not at each half** (`two_doors.py`). The room on each side is looked up every 50 mm. Beside two doors may stand a cupboard's plain
  wall, so a stretch with another room is not yet a door: code never says two, it asks.
- **A room counts** where it stands along 0.45 m of the place in all, a narrow leaf's opening. Less is the corner of a room that the place runs past.
  Where no room is held, or a wall ends there, is no room.
- **Too wide for one**: over 1.4 m from jamb to jamb, the widest leaf we take, and called a "single door". A pair or a sliding door may be that wide.
- **What is held does not change**: the one opening, as drawn. The doubt is saved with the others, and its reason as `two_doors`; [the
  list](questions.md#one-door-or-two) asks. An earlier `doors.json` has none, and its list is as it was.
- **Not seen**: two doors side by side between the same two rooms, called a pair; two doors into rooms we do not hold, called a pair or sliding.
- **Asked for nothing**: a wide sliding door or a pair with two spaces of one open plan along it, as the line between them is our code's.

<a id="between-two-jambs"></a>
#### An opening between two jambs (built, W1.328)

**Why.** A swing and a clean break are two ways to draw a door; a door part open, shut, sliding or in a pocket is drawn in others. One rule covers them all: **an opening is two jambs a door's width apart. What stands there is evidence, and one sign is enough.**
No list of door kinds, and no tag: a door placed at its tag was tried and stopped (W1.315). Why this way: [ADR 0144](../../decisions/0144-an-opening-is-two-jambs-and-a-sign.md).

```mermaid
flowchart LR
    w["a held inside wall"] --> j["jambs: lines square to it<br/>from face to face, but for<br/>a panel's slot"]
    x["not jambs: grid and dimension<br/>lines, a label's ground"] -. "left out" .-> j
    j --> o{"two jambs that follow<br/>each other, a door apart:<br/>is there a sign?"}
    o -- "a face is not drawn" --> k["a place K"]
    o -- "a panel ends in it" --> k
    o -- "a leaf stands at a jamb" --> k
    o -- "filled beside it, empty in it" --> k
    o -- none --> n["a piece of wall:<br/>no place"]
    k --> ai["the AI says what it is;<br/>code measures jamb to jamb"]
```

- **Where it stands.** After the swings and the breaks (`with_openings`, `door_openings.py`). A place they found stays as it was. Only breaks less than half as wide as the opening they lie in give way to it: a line down the middle of a wide opening parts it in two.
- **A jamb.** Lines within 10 degrees of square to the wall, within 50 mm of each other along it, that together reach from face to face; they may stop 30 mm past a face (a frame stands proud).
  A slot of at most 80 mm, and at most 0.7 of the wall, may be open: a panel runs through it. The wall's own ends count.
  A line that runs on past both faces, whole or in dashes, is a grid's or a dimension's, unless a piece of it stops at a face (a wall that meets this one). A box drawn with its diagonal, wider than 0.2 m, is a label's ground laid over the wall.
- **Width:** 0.45 to 3.1 m, jamb to jamb: one narrow leaf, to two of the widest with their frame.
- **The signs.** One is enough, none is a must:
  - *A face is not drawn* over a fifth or more of the opening, as seen on the page.
  - *A panel ends in it:* a thin bar (12 to 70 mm) inside the wall and along it comes in past a jamb and ends there. The longer part lies in its pocket; so the pocket itself is no second opening.
  - *A leaf stands at a jamb:* a line 0.75 to 1.1 times the opening's width, at any angle, from a jamb off the wall. Its far end is free, or meets only short lines: the bar's end, or its curve, however short.
    A line that lies on the leaf itself, either way round, is the leaf drawn again and no other line: a PDF may draw a line twice (W1.344). Not a line of a held wall, nor the leaf of a swing found already.
  - *Filled beside it, empty in it:* hatch or fill on both sides, none between. This finds a threshold drawn along both faces.
- **After that nothing is new:** the same labels, tags, sizes and doubts as a break ([above](#inside-doors)). With no tag, a door here is a question.
- **Not found:** a doorway with both faces drawn through, no leaf, no panel and no fill in the wall. It looks like a piece of wall between two studs (P292). Outside walls are left alone.
- **Two jamb rules.** [Windows and outside doors](reader-windows.md#outside-openings) have a jamb rule of their own (`openings.py`), looser on purpose: there every stretch goes to the AI, here only one with a sign. The two are not joined (P580):

  | A jamb | Here, inside walls | Outside walls |
  |---|---|---|
  | off square, at most | 10 degrees | 30 degrees |
  | lines taken together | 50 mm | 60 mm |
  | how much of the wall's thickness | face to face, but for a panel's slot | half |
  | past both faces, no jamb | 30 mm, unless a piece stops at a face | 150 mm |
- What it found on five known houses: [results](../results/inside.md#result-of-openings-between-two-jambs).

<a id="three-things-agree"></a>
#### Rejected: sure when leaf, hole and plan agree (W1.263)

**The idea.** A door is sure, whatever its other columns hold, when three things fit each other: the leaf read whole, the hole read whole, and the width drawn on the plan. It came after seeing that the strict rule left 8 / 8 of 118 doors sure, so the doors it wins back prove nothing. It was tried outside the repo and **not built**:

- **It reopens the silent second size.** At today's limit (printed within 15% of drawn) a note that the leaf is now another size, a second size under a door, type or supplier column, a size in a code, or a changed hole all pass as sure and wrong. The strict rule makes each a question.
- **The three are hardly three.** Leaf and hole come from one row, by one reader, through one tag. Only the plan is a separate witness, and a loose one. Every other row of the same schedule was laid on each drawn door: at 15% the row fits in 2,483 of 4,171 tries on B-004, 758 of them with another leaf width; on F-007 in 92 of 162, 70 of them with another.
- **A limit of 3% helps, not enough.** 99 of 100 doors read are within it, and 16 and 0 wrong widths fit. But that number comes from the doors it would be judged on, and a changed hole, a door marked as omitted, or a plan older than the note still pass.
- **All its gain is on a job we built on.** All three stand on 100 / 100 of the 100 / 100 tagged doors of the five floors built on, and on **0 of 81** of the other eight. It would add 84 / 83 sure doors, every one on B-004.
- It cannot see heights, a fire rating it does not know, or a pair drawn wrong.

<a id="one-question-per-schedule-column"></a>
#### One question per schedule column (designed, not built; W1.263, P276)

The columns we cannot read are the same on every row of a schedule. So the estimator can be asked once per column, not once per door. The strict rule stays; an answer accounts for one column of one schedule.

```mermaid
flowchart LR
    files["schedule files read,<br/>no door placed yet"] --> row{"would the row be free of doubt<br/>if its columns we cannot read,<br/>and that name no size,<br/>did not matter?"}
    row -- no --> strict["stays a question,<br/>door by door"]
    row -- "yes: it waits" --> ask["ask once a column:<br/>does it ever change<br/>the door's size?<br/>shows how many rows wait,<br/>and every form of its cells"]
    ask -- "yes, or<br/>no answer" --> strict
    ask -- no --> kept[("kept: date, the file's hash,<br/>the column's heading,<br/>the answer")]
    kept --> cell{"does the cell's form stand on<br/>two rows or more, with no<br/>number beside a word of<br/>leaf, hole or size?"}
    cell -- no --> strict
    cell -- yes --> done["column accounted for;<br/>doors placed as today;<br/>sure by an answer,<br/>counted apart"]
    classDef todo stroke-dasharray: 5 5
    class files,row,ask,strict,kept,cell,done todo
```

- **When to ask.** Once the schedule files are read, before any door is placed. It holds nothing up: with no answer the doors are questions, as today; an answer that comes later is used at the next run.
- **Which rows wait.** Those that would have no doubt left from the schedule itself if the columns asked about did not matter. A row that also waits on a column that names a size, or that prints no size, does not wait on an answer. A column no row waits on is not asked about, so nobody answers in vain. The plan may still raise doubts of its own later.
- **What is asked.** One question for a column, with its heading, how many schedule rows wait on it, and each form its cells take with one cell as an example, the rarest first. A form is the cell with every run of digits taken as one sign; its words and letters stay as they are, so a cell with another word is another form. No size is asked for, and none is taken: the size stays the one code read.
- **What is never asked.** A column that names a leaf, a hole, a width, a height or a size. There the question is what it means, not whether it matters (P297). Nor a column with no heading, or one whose heading stands twice in the file: the answer could not say which it is for.
- **How far an answer goes.** One column, one schedule file of one job, as that file stood (its hash). A new issue of the file is asked again. Never another job, not even with the same heading. Files of one job with the same heading may be asked in one question, which lists them; the answer is kept once for each file.
- **What is kept.** Four things, with the job, in the firm's storage, never in git: the date, the schedule file's hash, the column's heading, the answer. **Nothing about who answered,** in any form. The forms shown need no keeping: the same file gives the same forms.
- **A cell is still a question after a "no"** when any of these holds:
  - its form stands on one row only of the column: a sentence among codes, "omitted" with a date. The answer was about the column, not about this odd cell;
  - it holds a number and a word of leaf, hole, opening, width or size, or a number written as a size, whatever its form;
  - it holds another number sign than plain digits (a half, a circled figure).

  All other doubts stay as they are: title, tag, rooms, a line with no mark, a number in a heading, two rows for one mark, a printed size that does not fit the plan.
- **What it still cannot see.** A second size written as a plain code, in a form that two rows or more share; or "omitted" with a date on two rows. The estimator saw the form in the question; if the "no" is wrong, the doors are wrong with it. A word with no number ("omitted") is no question under the strict rule either. So the door's source names the answer, and doors sure by an answer are counted apart from doors sure by the drawings, always (P276).

**What-if on the 13 known floors, no result:** six questions, all on B-004, in place of 91 door by door; the other jobs are asked nothing.
The tests of a cell are not proven by it: they need made-up tables first.

<a id="unseen-tables"></a>

**Tables the reader was not made for (W1.256).** Three lists of made-up headings and tables, each read with the door's drawn width and without it. They are drawn cases (`UNSEEN` in the test file).

| List | Tables | A sure size where there should be none, at first | Now |
|---|---|---|---|
| 1, written with the reader's rules | 30 | 0 | 0 |
| 2, written when the reader had stopped changing | 16 | 6 | 1, reaches no door |
| 3, written after that repair | 12 | 1, only where the plan draws no leaf | 0 |

- **What list 2 found.** Five had one cause: a title was not held to the rule for headings, so door types, kitchen units, gates, hatches and doors to be removed read as doors. Now a title has the rule too. The sixth is a row for a range of marks: no single tag on a plan is that mark, so its doors get no size.
- **What list 3 found.** A height typed under the width. Against a drawn leaf it was a question already; a place with no swing has none to compare. There a printed leaf over 1.4 m is now a question, and since W1.289 so is a width more than 15% off the break in the wall.
- **Outcomes** of the 57 drawn cases, since W1.259: right 6, a question on at least one row 42, no rows 9. Right: a count of hinges or row numbers beside the marks, ironmongery or windows below the doors, a wall's thickness beside the size.
  Questions: a count of leaves beside one width; a lining or a handle beside the size (since W1.258); item numbers and odd thicknesses (since W1.259); two heading rows; a column for each leaf; two leaf widths; an active leaf; frame and leaf in one heading; height before width; two sizes or a count in one cell; other units; a size of no said thing. No rows: revisions, types and ironmongery alone; windows and doors with holes only; marks along the top; two tables side by side; floor, room or drawing numbers for marks.

**Five more lists, four after W1.258's changes and one after W1.259's**, each written with the reader standing still, now with pages, and with the hole checked beside the leaf (`UNSEEN_PAGES`). A hidden leaf is a hole held as sure while the row prints a leaf we did not read.

| List | Tables | Sure and wrong, at first | A leaf hidden, at first | Now |
|---|---|---|---|---|
| 4 | 33 | 5 | 3 | 0 |
| 5 | 30 | 1 | 7 | 0 |
| 6 | 20 | 2 | 4 | 0 |
| 7 | 18 | 2 | 3 | 1 wrong: a gate, below |
| 8, after the rule that every cell is accounted for (W1.259) | 36 | 2 | 4 | 2 wrong, 3 hidden: the limits below |

- **What they found.** Another table overleaf or under a line in the same columns; a bare "ID", which may be a row's number; and a leaf's width in a notes, type, room, fire or mark cell, in other units, or run together with its height.
- **The rule tested by script (W1.259).** Digits in 55 written forms and 3 numbers are put in every cell of three good rows, alone, before and after what stands there. No sure size comes out unless the cell is on a short list written by hand of what may be read, and the size held is the one printed.
- **List 8 met no number in a row's own cell that passed.** What it found stands outside the row's cells or is no number: a size in a heading (mended: a heading is a cell too), and the limits below.
- **Known limits, not mended.**
  - A size in words ("seven ninety") or Roman numbers under a heading that names no size: the rule counts numbers.
  - A size for all doors said outside the table, or in a line that reads as a door's row of its own ("Note 1"): only the rows beside a line with no mark are questions.
  - A gate among the doors of a door schedule reads as a door. A row for a range of marks ("Q1-Q4") is read, but no single tag is that mark.
  - A misprint that is itself a good size, as leaf and frame widths changed round, is held as printed unless it is more than 15% off the drawn leaf.
  - A mark that holds a size ("D1/790") is one code: it counts only for a tag printed exactly so.

**Limits.** The cost is sizes lost to questions, or whole tables unread. A firm's own word in a heading or a title (a job's name, "fire door schedule") needs a line in the words file; until then its rows are questions. The lists are ours: they show what we thought of, not every table, and list 2 shows that a list written with the reader
proves little. Only two firms' real schedules have been read.

Result: [80% on four of the five floors it was built on](../results/inside.md#result-of-inside-doors), [53% / 59% on eight others](../results/inside.md#result-of-inside-doors-on-five-more-jobs), [77% / 80% with dashed swings](../results/inside.md#result-of-the-dashed-swings), no longer blind. The step is `proto/w1232/doors.py`, prompt `prompts/doors.v1.md`; tests in `tests/test_inside_doors.py`.
