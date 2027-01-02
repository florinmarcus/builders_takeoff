# The questions of the list, one at a time, and what an answer does (W1.284 to W1.286)

**Purpose:** ask a person what a list of a job still needs, never the same thing twice, and measure how many questions that is and what each was worth.
Run on one known house, with [one person's twelve answers](../results/first-lists.md#the-small-house-with-a-persons-answers-w1292-28-dec-2026).

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → [the list](quantities.md) → **this page**. Code: `bim/joblist/questions.py`, `answers/`, `no_wall.py`.

```mermaid
flowchart LR
    d[("doubts of both readings<br/>+ where they differ")] --> q["one question a kind,<br/>showing every place it is in"]
    q --> who{"who can<br/>answer it?"}
    who -- "we have not<br/>built it yet" --> nm["never asked:<br/>'not measured'"]
    who -- "the estimator, or<br/>a look at the plan" --> o["the one that can change<br/>most lines comes first"]
    o --> a["an answer,<br/>place by place"]
    a --> run["the whole list again,<br/>by the same code"]
    run -- "what is still open" --> o
    run --> rec[("which lines changed,<br/>from what to what")]
    rec --> re["the job as if we had<br/>stopped after 0, 5, 10 ..."]
```

Principles 1, 2 and 4. How many questions a job has is measured, not limited ([ADR 0122](../../decisions/0122-no-limit-on-the-number-of-questions.md)); how many are put to a person is
cut by money ([below](#biggest-money-first), built in [the single run](run.md#which-doubts) only).

## Who can answer

One column of the table of doubts, `doubts.KINDS`:

| `who` | What it is | Examples |
|---|---|---|
| `estimator` | scope or taste, on no sheet | new work, finishes, wall types, a flat ceiling, whether inside walls stop at it, or at the one ceiling read beside them (W1.364), where those beside two heights or a slope stop (W1.399), which is right where a door is printed taller than that (W1.380), skirting beside a hole |
| `plan` | anyone who looks: a picture settles it | a door in doubt, a wall's open end, a wall too thick to be a new one (W1.299), a space in no room, the roof space behind some side walls of a floor (W1.400), a drop or slope seen in a ceiling whose height is printed (W1.366), two readings apart |
| `us` | we have not built it | a height nobody gave, a space taken for a stair, how steep a ceiling is, kitchen units |

A "do not scale" note is no question: [we always measure](measuring.md#do-not-scale). An answer once given to that old question is read, said to be needless, and changes nothing (`house.given`, W1.334).

What is ours is never asked. It stands on the "not measured" page. Which kinds of work are in the job is asked before the list, once, and saved (not built): [discovery](discovery.md).

## One cause, one question

A kind of doubt is one question; its **places** (`Spot`) are the parts of the plan it is about. Each place takes its own answer, or one answer serves
all. A total that is off by its rooms alone is asked about at the rooms.
What a door schedule leaves in doubt on many doors (W1.316) is one place a storey, showing all of them, and is named by its cause, not by its doors: it stays the same place when a door goes.

**A room we could not hold** (`room_lost`, W1.417, [why it happens](quantities.md#a-lost-wall)) is asked about by its name, or as a space with no name, with its m2 as read where the reading saved it. The m2 is no part of the place's name (`questions.SIZE`): two readings that differ only in it ask once. "No, it is none" settles, and the "not measured" page names it no more; "yes, it is a room" is written down and adds none yet, so there it stays.

<a id="one-thing"></a>
**An answer that takes something off takes off one thing** (W1.388, [ADR 0183](../../decisions/0183-an-answer-that-takes-something-off-takes-off-one-thing.md)). A door, a wall or a room is itself, whatever tag it prints and whatever cause it shares.

```mermaid
flowchart LR
    c["a doubt,<br/>one cause"] --> n{"over one thing?"}
    n -- no --> p["one place"]
    n -- yes --> t{"can an answer to it take<br/>off or change a thing?<br/>(drops, no wall, shorter, names)"}
    t -- "no: it settles" --> p
    t -- yes --> each["one place a thing,<br/>the same words"]
```

- **In one place, for every kind:** `Held.note` splits it, by what the choices do (`questions.TOUCHES`). A door keeps the rooms on its two sides.
- **A tag is no name where it stands twice.** An outside door known by its tag alone is `tag D9`. Where that tag stands at two places of a storey, each is `tag D9 at 2.00;-0.15`, its place in metres (`held.tag_id`).
- **An answer saved before** under `tag D9` fits the one door it stands at. Where it now fits two it is used for neither: the run goes on, "Your answers" says "not used", and both are asked (`answers.in_words`).
- **The page's tick** "same answer here and in the next places" carries an answer that settles, never one that takes off or changes a thing. It says so.

<a id="one-fact"></a>
**One fact is one question** (W1.471, in [the single run](run.md#which-doubts) only; the page of questions still asks each).

| Two questions | One, when | Never |
|---|---|---|
| "outline A, the sheet gives B" and "A between its walls and B printed" | same room, same two sizes (`doubts.sizes`). The one that names most is asked, the other takes its answer (`money.follow`) | two rooms, or other sizes |
| "the sheet gives more area than the space has", over many rooms | each of its rooms is asked by a question of its own. It is "right" when all are, "wrong" when one is | one of its rooms is not asked elsewhere: then it is asked itself |
| the same words on two floors | the table says that it is asked once for the job (`Kind.one_fact`): the flat ceiling; outside walls that do not all meet, its floors as the places (W1.516) | a stair, or any kind with an answer that takes something off |

**Names that last.** The ids held in the BIM model are handed out in order: a door left out, or a space parted, moves them all. So no doubt and no answer
goes by one. `answers.work` first holds the house with no answers, and names each element once: its storey and the first reading's own id; the second
reading's rooms, doors and walls take the name of the first's in the same spot. Every later run looks an element up by that name (`Work.held`), and a doubt
at a point of the plan keeps the place it had there. This is the one way from a doubt or an answer to an element.

<a id="windows"></a>
**Windows, and what the look at the openings could not hold** (W1.389, [windows on the list](quantities.md#windows)). One look a storey is given to both readings, so its names are the same in both:

```mermaid
flowchart LR
    look["one look at a storey's<br/>openings, saved"] --> w["a window held:<br/>the look's own name"]
    look --> l["not held, or a tag<br/>at no opening"]
    w --> both["the same name in<br/>both readings and in every run"]
    l --> tag["known by its tag and place, or<br/>the look's name for it (`Doubt.who`)"]
    tag --> same["one place, whatever<br/>stopped each reading"]
    both --> ans["one answer<br/>serves both"]
    same --> ans
```

- **A window is never marked as the second reading's own** (`answers._second`), as a door or a wall is that it alone has: the look found it, not the reading. Held in the first reading and not in the second, it is asked about in the first's table (`openings.windows_apart`).
- **What was not held is told by who it is, not by our words** (`questions.place`, `bare`). The two readings may refuse it for different reasons, and it is still one thing and one question.
- **Two different looks at one storey stop the run** (P892): with two, one name could mean two windows.
- **Six questions**: `window`, `window_lost`, `opening_lost`, asked place by place; `no_height`, once a storey for all windows with no height; `windows_asked` and `openings_asked`, what the look leaves open on a storey. "No window there", "yes, there is one" and a size are
  written down: **no answer takes a window off, adds one or gives it a size yet**, and both answers to `no_height` are written down too. "Yes, that window", "there is none" and "they are right" settle.

**Too small to matter.** Two readings apart are asked about when they are over 2% apart **and** by over 0.05 m2 or 0.05 m (`compare.LEAST`). Two walls may be
10 mm off and still meet ([bim model](bim-model.md)). 10 mm on each side of a space of 2.5 m2 is about 0.06 m2, and there 2% is 0.05; on the four sides of
a room it is 0.04 m of length. Under that a difference is within what the drawing can say. Counts have no such amount. An answer given to one still holds.

**A stair, a lift or a void printed inside a room** is asked about only while we hold no outline and no size for it. The ceiling under a stair or a shaft may still be asked about when the outline is known,
where it is not sure that it opens downwards ([which ones](bim-model-inside.md#a-hole-in-a-floor)). The question is what is there, never how to measure it: [that is the standard's](measuring.md#holes).
**One exception (W1.372, W1.393):** [a stair drawn in the room](quantities.md#stair-opening), as the stairs step gives it, is taken off and asked about every time, one question for all rooms and stairs that touch, with every area ([who is asked what](quantities.md#stair-opening)).
For `stair_off`, "Yes, about as marked" settles it, and "No, or not all of it" is written down and the line stays a question. With a stair not sure beside a sure one it is `stair_more`: "No, what is off is right, and all" settles it, and "Yes, there is more" leaves the line a question.
**A space our reading took for a stair, a void or a lift, and that a person walks into** (`walked`, W1.462, [which ones](quantities.md#walked-into)) is asked about as a whole, once a room. "Yes, but for the stair you took off, if any" settles it; "No, some or all of it has no floor" is written down and the lines stay a question.

<a id="one-door-or-two"></a>
**One door, or two side by side** (`two_doors`, W1.495, [which places](reader-doors.md#two-doors-side-by-side)). It stands in place of "Is this door
right?" at that door, and says all else that is in doubt there, so one place is one question.

| Answer | What it does |
|---|---|
| "One door, as marked" | settles it |
| "Two doors side by side" | the count takes two there, "By your answer" (`Held.two`). Nobody read how wide each is, so what comes off the skirting and the walls, and the floor in the doorways, stays in doubt (`two_wide`) |
| "One door, but of another size" | written down |
| "No door there" | it comes off the count |

<a id="which-lines"></a>
## On which lines a doubt stands

W1.540, [ADR 0259](../../decisions/0259-a-doubt-about-one-thing-stands-on-the-lines-that-hold-it.md), `lines._reached`. A doubt that names a room, a wall or a door we hold speaks of that one, and of no other. Item by item:

```mermaid
flowchart TD
    d["a doubt that names<br/>something we hold"] --> h{"a line of this item<br/>holds it?"}
    h -- "yes" --> own["that line; and, if the item is in `adds`<br/>and nothing is settled, its total or all its lines too"]
    h -- "no" --> r{"a room with no line here,<br/>of an item with a total?"}
    r -- "yes" --> tt["that total: the room is missing<br/>from it, answered or not"]
    r -- "no" --> s{"settled by<br/>an answer?"}
    s -- "yes" --> a["no line: it stands on<br/>'Your answers'"]
    s -- "no" --> m{"is the item in the kind's `adds`,<br/>or the kind `reader`, `looked` or `space`?"}
    m -- "yes" --> t["the floor's total, or every<br/>line of an item with none"]
    m -- "no" --> g{"an item with no total, and it<br/>stands on another item?"}
    g -- "yes" --> n["not on this one"]
    g -- "no" --> t
```

An item that is not in the kind's `adds` gets none of it where none can be missing: the room is a stair or a void or has no skirting by an answer, or a line of the same family holds the thing, as a door of the other kind.

**`adds` is what this may be missing from**: the number may be too large or too small by something that we do not hold. Only such a thing can sit in a line of walls or doors that does not name it.

| The doubt is about | Kinds | Where no line holds it, beside the rooms' totals |
|---|---|---|
| a door we may have lost | `inside_door_lost`; `door_lost` | the inside doors, the floor in the doorways, and the inside walls less their openings: the door may still be in that area. `door_lost`: the outside doors too. Not the area with the openings left in |
| a lift's door, drawn and not held | `lift_door` | the inside walls less their openings |
| an outside door we may have lost | `outside_door_lost` | the outside doors. Not the inside walls |
| a window or a wall we may have lost | `window_lost`, `opening_lost`, `inside_wall_lost`, `outside_wall_lost` | the items it would be counted in |
| a wall's open end, where that wall is not found again | `end_lost`, asked as `open_end` (`Doubt.of`) | the walls, by length and area: any of them may be the one |
| what may be about anything: a question we have no words of our own for, or a space in no room where a wall may be missed | `reader`, `looked`; `space` | while it is open, as before W1.540: every item it may change, but where it names a wall and a line of walls holds that one; the outside lengths by [their own rule](#the-length-round-the-house) |
| a shut space beside the house | `beside` | the outside lengths |
| anything else | all other kinds | the items in the kind's `adds`, as `runs_in` or `windows_asked`. A kind with none of walls or doors, as `open_end` with its wall found, `size_inside` or `roof_behind`: nowhere else |

A doubt about a whole floor, or that names nothing we hold, stands on that floor's totals and lines as before. **No doubt is lost**: an open one that would stand nowhere stands where it might. A room whose ceiling is all open has no line, so the total says it: "of the ceiling of Landing you said: yes, there is some".
**A line can so read "No doubt found" where it read "By your answer"**: that answer was about another thing.

## The order

`Work.open`, worked out again after every answer: the lines a question can change, then how much of the house they hold (each line's share of its
item), then the lines that only name it. A place no answer can bear on any more is not asked about. A question that touches no line (finishes, new
work) is asked last, and says that it changes nothing yet.
Inside a question, the place with most in doubt comes first. The [floor in the doorways](measuring.md#doorway) moves nothing up: it goes with its door.

A wall's end that stands open is put on the plan by its place, never by the wall's name, which is from before the reading's last numbering. Where
two walls held end on one point there, nothing stands open, and it is not asked.

## Biggest money first

Decided, built in [the single run](run.md#which-doubts) only. [Principle 9](../ARCHITECTURE.md#principles), [ADR 0124](../../decisions/0124-biggest-money-first.md). **On the page of questions the order above goes by lines, not by money**; the code
is W1.298, next and not started (P340). We hold no prices, so each question has a rough size, from a [rough weighing of ten practice jobs](../results/money.md).
Florin corrects it.

| Money | A doubt about | What happens |
|---|---|---|
| big | the whole job: is it all new, which finishes, what each wall is made of (the single run never asks the first of these: it asks [what the job is](run.md#what-the-job-is-w1479) before any floor; and it only tells the other two, "to confirm", as [no number moves](run.md#which-doubts)); a storey's height; an outside wall, a roof, a floor build-up, a window or an outside door, a kitchen or bathroom missing or counted twice | asked first |
| medium | a whole room; an inside wall or door missing; a ceiling | asked next |
| small | skirting; a cupboard; who owns a wall's corner; a boxing; a name; one line or two | a sensible default, not asked: a mark on its line |

- **About three a floor are asked, the biggest money first; the rest are marks on their lines** ([ADR 0132](../../decisions/0132-ask-the-big-doubts-mark-the-small.md)). The order and the cut go by
  money, not by m2 or lines. The person can open a mark and answer it. "I don't know" stays a choice.
- **In [the single run](run.md) the cut is ten a job at most**, big and medium doubts only ([ADR 0212](../../decisions/0212-one-run-with-human-gates-before-more-reading-rules.md)), not three a floor. Built there (`bim/run/money.py`, W1.451): [which doubts](run.md#which-doubts). The page of questions does not use it.
- The size is the mistake's, not only the kind's: 0.2 m of an outside wall is small, a missed outside wall is big.
- **A default is never hidden**: the line says it is assumed and what was assumed, and the estimator can change it. Its question stays in the BIM model, as
  every assumed number needs one; it is only not put to a person.
- **A default is for a choice** (skirting in every room), **never for a number we could not read**: that is still missing, with its question (principle 4).

## What an answer does

<a id="a-room-not-its-walls"></a>

**A yes about a room settles the room, not the walls beside it** (W1.474). A question of the reading on a room's size reaches the walls too: the size may be off because a wall is. So far a yes made their metres "By your answer", though nobody was asked about a wall.

```mermaid
flowchart LR
    q["a question of the reading:<br/>a room, or its size"] --> yes["'Yes, it looks right'"]
    yes --> r["the room's lines:<br/>by your answer"]
    yes --> w["the walls it reached:<br/>still in doubt, in words<br/>of their own"]
    w --> page["the page of questions:<br/>asked by itself"]
    w --> run["the single run: a mark,<br/>none of the ten"]
```

- **Which questions**: every one that a saved reading holds as words of its own (`reader`), but for a short list of those about a wall (`doubts.ABOUT_A_WALL`), such as "a wall's end stops short of the next: do they meet?". A yes to one on the list settles the walls it names; asked on a room alone, it settles none. The floor check lists a room's walls beside many questions about the room ("is it the name of the room?"), so the walls a question lists say nothing. **A wording nobody thought of leaves the walls in doubt**, never the other way.
- `tests/test_what_a_question_is_about.py` takes every wording out of `floor_check.py`, `build.py`, `walls.py`, `wall_ends.py`, `names.py`, `spaces.py`, `space_doubts.py`, `rooms.py` and `second_space.py`, and fails on a new one until someone says "room" or "wall".
- **A look at the marked plans** (`looked`) that marks a room and a wall together follows the same rule. One that marks walls alone is about them, and one with choices written for it settles what it marks. Our own kinds of question, as `not_new`, settle what the table of doubts says they can change. A question that names nothing reaches every wall of the floor, and those stay in doubt too.
- **On the old page of questions** the walls are asked about by themselves. It is the second half of a doubt that was asked before, not a new one.
- **Split when the yes comes, not when the doubt is made.** Two doubts from the start would be two questions in a draft that nobody has answered, and would give the first a new place, so answers saved before would not fit it.
- **What is left** is a doubt of its own (`size_walls`, made by `answers._walls_left_open`), on the same wall lines as before. Two wordings of one room leave one. With no yes there is none, and nothing changes.

<a id="the-length-round-the-house"></a>
**The length round the house** (W1.516). A doubt stands on an outside wall's length only if it is about an outside wall (`doubts.on_the_outside`, asked by `lines._reached`). Else a room's name in doubt would make a right length "In doubt".

```mermaid
flowchart TD
    d["a doubt that can reach<br/>the outside lengths"] --> r{"a question of the reading<br/>about a room's name or size?<br/>(ABOUT_A_ROOM)"}
    r -- yes --> off["off them: it stays on<br/>all its other lines"]
    r -- no --> w{"does it name walls?"}
    w -- "yes, one held as outside" --> on["on them"]
    w -- "yes, inside ones only" --> off
    w -- "none" --> n{"a question of the reading that<br/>names only rooms, and is not<br/>about a wall?"}
    n -- yes --> off
    n -- no --> on
```

- **Why by its words first**: the floor check lists all the walls round a room beside a question about its size, the outside ones too. The same test holds this list and `ABOUT_A_WALL` to what was decided by hand.
- **A "no, something is wrong"** to such a question reaches the lengths if it names an outside wall. A print for the whole floor that does not fit stays on them too: a part of the floor may not be read.
- **Words nobody thought of** stay on the length where they name an outside wall, or nothing at all.
- **After a yes about a room** the question on the walls beside it leaves these lengths alone (`size_inside`), as they were in no doubt. "No, something is wrong" is a person's word on those walls, and stands on them.

<a id="walls-that-look-out"></a>
**Walls that look out, in the question on an open ring** (W1.511). Where the outside walls do not all meet, one of them may be held as an inside wall. So that question, `no_ring`, also names each part of 0.5 m or more of an inside wall that [looks out of the house](bim-model-inside.md#it-looks-out), by its length and the rooms beside it, and asks if it is outside wall.

```mermaid
flowchart LR
    c{"the outside walls<br/>close as one ring?"} -- yes --> n["nothing is said:<br/>the look is not asked"]
    c -- no --> l{"a part of an inside wall,<br/>0.5 m or more, looks out?"}
    l -- no --> q["the question as it was"]
    l -- yes --> w["the same question names it;<br/>the lines of inside walls that<br/>hold it are in doubt (faces_out)"]
```

- **No new question, no number moved, no wall turned.** Each answer is only written down; one of them is "yes, but you hold some of them as inside walls".
- **Only the lines that hold a named wall** are in doubt: the length and the areas of its thickness on that storey.
- The single run asks it once for the house, and says which walls of which floor. On the draft's sheet "Questions" floors with other words are rows of their own.

<a id="outside-walls-that-only-touch"></a>
**Outside walls that only touch** (W1.505, [ADR 0187](../../decisions/0187-walls-that-touch-all-round-shut-a-floor-under-a-question.md)). Where the outside walls do not meet end to end, and [their bodies touch all the way round](bim-model-inside.md#a-ring-by-bodies), the floor is closed, its two outside lengths are assumed, and one question a floor (`ring_bodies`) marks each place where only the bodies meet.

```mermaid
flowchart LR
    q["do they meet at the<br/>places marked?"] -- "yes" --> y["the lengths stand,<br/>on that word"]
    q -- "don't know,<br/>or no answer" --> d["in doubt"]
    q -- "no" --> n["held again, open: one length,<br/>added up, in doubt; nothing<br/>more is asked of it"]
```

- **A yes is for the places that were shown.** The question's place holds them, to 0.1 m: joined elsewhere by a later reading, it is asked again.
- **It names every outside wall left out** of the way round, with its length: a dormer's piece, a wall round a pocket. The length lines themselves name them too, whatever is answered: after a yes the question is gone, and no length may stand sure with a wall missing and no word of it.
- **One plain question, here and for an open ring**: "Do the walls meet where the rings are?" The picture has a ring at each such place, and marks no wall but those the question names (`pictures.only_rings`); with no place to ring, it marks the walls. Where an answer cannot settle the length, "Your answers" says why: it is only walls added up.
- **An outside wall that runs on into the house**, as a spine wall read as outside: that stretch is an inside wall, and in no length. It is told (`runs_in`), never asked, and the inside walls' lengths and areas of that floor stay in doubt: no answer adds it.
- **A second shut space beside the house**, such as a porch, is a question of its own (`beside`), and its walls are in no length. Where we hold it as a room, the question says that it is counted, and no answer takes it off yet: the floor stays in doubt.
- **The floor check runs on such a floor**, and says so if the rooms do not fill it. If they do, the floor and ceiling totals still rest on this one question, until a yes (the architect): a room and its outside walls may both be unread, the walls that were read touch without them, and the rooms fill what is left.

**An answer settles only what its question said.** Two doubts at one place in other words are two places: the first keeps the name, the next has its words
added, and is asked by itself. Doors that differ between the readings are named last, so they never take the place of a doubt asked there before. Sizes, ids held and
counts in the words do not make them other words: they move with the answers. The page says so where a door's size is held as a guess. Known limits: P326.

`questions.ASKED`: each question in plain words, two to four choices, and always "I don't know". Each choice has one of these effects, and the person
reads it in the same words (`THEN`):

| Effect | What the code does |
|---|---|
| `settles` | the doubt goes. The line is "said by the estimator", never better, and still "read by eye" if it was |
| `drops` | the door or open way goes from both readings: count and skirting are worked out again. A door with no wall held (W1.377) goes from the count alone |
| `two` | the count takes two doors at that place: [above](#one-door-or-two) |
| `adds` | a door drawn in front of an opening is held and counted: [below](#a-door-is-there) |
| `other` | the second reading's number is taken, for each line of that room |
| `shorter` | the length beside the hole comes off the skirting |
| `less` | the walls named come off the outside length, where it is a sum of walls; an inside wall comes off its length and its areas |
| `names` | the room gets its name; no number changes |
| `no wall` | the wall goes from both readings, where both have that shape, and the rooms beside it are found again: [below](#a-wall-that-is-none) |
| `one space` | two spaces with no wall between them become one line, the m2 once: [below](#one-space) |
| `slopes`, `slopes in part` | the ceiling keeps the area of the plan under it, and stays in doubt: [below](#it-slopes) |
| `kept` | written down, on the line too: "(written down, and not worked into a number yet)". **The number stays in doubt**, and the question is closed: not asked again, not listed as open. One exception: "some of it is there already" marks no line yet, and the first sheet says it. The single run hands on no such answer: there every line and total of a job that is not all new [is in doubt](run.md#which-doubts) |

<a id="what-each-answer-does"></a>

### What each answer does (W1.478)

In a trial three answers were taken and then lost. So: **every answer changes the draft as it says, or the draft says in plain words what it did with it; and nothing answered is asked again or listed as open** ([ADR 0222](../../decisions/0222-an-answer-is-worked-into-the-bim-model-or-said-to-be-only-written-down.md)).

```mermaid
flowchart TD
    a["an answer"] --> k{"can the code<br/>work it in?"}
    k -- "it settles" --> s["the doubt goes:<br/>'By your answer'"]
    k -- "it changes a room,<br/>a wall or a door" --> r["the saved reading without it,<br/>or with it: the BIM model<br/>built again, through the validator"]
    r --> n["the numbers read from there;<br/>what was asked of a part<br/>holds for the whole"]
    k -- "not yet" --> w["written down: the number<br/>stays 'In doubt', its line says<br/>what you said"]
    k -- "I don't know" --> o["nothing changes:<br/>still an open question,<br/>not asked again"]
    s & n & w --> y["the draft's sheet<br/>'Your answers'"]
```

The questions this was built on. A test gives each of their choices once, on a drawn house. Every other choice settles, changes the list or is written down as its effect above says; the table of them all is the second part of W1.478, not built.

| Kind | Settles | Changes the list | Written down |
|---|---|---|---|
| `status` | "yes, all new": closed, and the first sheet says it | | "some of it is there already": the first sheet says it |
| `joined` | "yes, about there" | "they are one space": `one space` | "the line is somewhere else" |
| `ceiling`, `drop` | "flat", "the rest is flat" | "it slopes or steps": `slopes`; of `ceiling` also "only a part of it": `slopes in part`. The ceiling keeps its m2; the walls of that room go, as their height is not known | |
| `not_new` | "yes, it is a wall" | "no": `no wall` | |
| `door_before_way`, `door_in_front` | "no door", "one door" | "there is one", "two doors": [a door is there](#a-door-is-there) | the same, where the BIM model refuses the door |
| `reader` | "yes": [the room, not its walls](#a-room-not-its-walls) | | "something is wrong" |
| `walked`, `void_in`, `lift_in`, `stair_in`, `stair_beside`, `stair_more`, `all_hole` | the floor runs on, or is all open, as asked | "some of it", **with how many m2**: [no floor there](#no-floor-there) | "some of it", with no m2 |

**What was answered of the parts holds for the whole** (`questions.asked_before`, `answers._carried`). Two rooms that became one, by `one space` or `no wall`, have new names, and so every question on them would be new. An earlier answer stands for it only where it names a part of each thing the new question names, and nothing else.
It holds where every part that was asked has an answer: a line of ours on the side of one part was asked of that part alone, and that is enough. **Of "is the ceiling flat?" and of the names in a space (`ceiling`, `open_plan`) every part must have one**, else the whole is asked; a drop seen in one part alone (`drop`) is of that part, and its answer holds. If the answers differ, the one that settles least goes first. **A slope said of any part makes the whole slope**, also where nobody spoke of the other. A wall that starts to wait for a height asks whether walls stop at the ceiling in other words (`wall_wait` for `wall_head`): it takes the answer given.

<a id="one-space"></a>

**They are one space** (`one space`). Our line between them leaves the saved reading (`no_wall.without`), as [a wall that is none](#a-wall-that-is-none) does, and the space is found again by the same code. The BIM model is built again.

- The m2, the ceiling and the skirting are of the one outline. It has both names; one name where one had none.
- A question of the reading that asks if the two are one is gone. One about something in a part stays, with its answer.
- An answer about something that is gone now, as the name of a part, or about one part where the whole is now asked, is on the sheet "Your answers" as "not used any more" (`answers._needless`).
- **A doubt on the size of a part goes only where the whole is held against the prints**: the one print, where the space has one name; or the sum, where every part has a print. If that fits, the size is measured; if not, the whole is asked about, with the prints named. Where the whole can be held against nothing (two names and one print), the doubt stays, now on the whole and on the walls it named. The same holds for a wall that is none.
- An area printed for one part, which that part has, says nothing of the whole.
- **What was said of the walls beside a part** (`size_walls`): a "no" holds for the whole; a "yes" only where every part has one, else the walls of the whole are asked about. Where the prints now fit and nothing more is asked, a "no" stays on the walls it was about, in doubt; a "yes" is on "Your answers" as "not used any more" (`answers._walls_needless`).
- **All that the question names are joined, or none.** Of two readings the first decides, as the list shows its numbers: where it cannot join them, the answer is only written down.
- **No line of ours between them** (each stands in walls of its own): nothing is joined, both lines say so, and it is written down.

<a id="it-slopes"></a>

**It slopes, in a part or all over** (`slopes`, `slopes in part`; W1.522, [ADR 0251](../../decisions/0251-a-ceiling-that-slopes-is-at-least-the-plan-under-it.md)).

```mermaid
flowchart LR
    s["read off a sheet:<br/>sloping or stepped"] --> k
    p["a person: 'only a part<br/>of it slopes or steps'"] --> k
    a["a person: 'it slopes<br/>or steps all over'"] --> k
    k["one rule: the area of the plan<br/>under it, 'In doubt', and<br/>the slope adds to it"] --> t{"may another open question<br/>make it smaller, as a hole<br/>that is not taken off?"}
    t -- "no" --> l["'at least this much'"]
    t -- "yes" --> m["not said"]
```

- A sloping ceiling is never smaller than the plan under it, so that area is a floor under the number and no guess. The line, and the totals with it, say that the slope adds to it: "a part of it slopes or steps", or "it slopes or steps, and how steep was not read" (`lines._more`).
- **"At least this much"** is said only where no other open question may make the ceiling smaller (`Line.is_least`), on a line and on a total. Else the slope and the other question stand side by side.
- Whoever saw the slope, the line says the same. Before, a person's answer took the whole ceiling away, and one read off a sheet stayed.
- Where a person said that one part of a space slopes, and not the other, the space slopes in a part. Where a sheet shows it of one part only, the space is asked about, as before.
- A room's walls up to such a ceiling have no area, as their height is not known; the wall beside it goes by [the wall rule](quantities.md#wall-areas). "Not measured" names them.

<a id="no-floor-there"></a>

### No floor there: how many m2 (W1.498)

To "some of it is stair", or open, or a hole, a person may add **how many m2 have no floor**. One way for the stair, the lift and the void ([ADR 0233](../../decisions/0233-a-person-says-how-much-of-a-room-has-no-floor.md)).

```mermaid
flowchart TD
    q["a question on a room,<br/>or on several: m2 for each<br/>(Choice.takes_m2)"] --> a{"m2 given?"}
    a -- no --> doubt["written down,<br/>in doubt, as before"]
    a -- "yes (Answer.m2)" --> r{"no_floor.refused:<br/>can it be taken?"}
    r -- "too much, or one number<br/>for several rooms" --> ask["refused at once, with the reason;<br/>the question stays open"]
    r -- yes --> f["no_floor.py: floor =<br/>what is free now - the m2"]
    f --> v{"validator: say_floor"}
    v -- "refused: there is less<br/>floor by now" --> why["written down with the reason;<br/>the line stays in doubt"]
    v -- held --> line["the floor line and its total<br/>read it: 'By your answer'"]
    v -- held --> round["the room's skirting, walls and<br/>ceiling, and the ceiling below:<br/>in doubt, not worked out"]
```

- **The m2 are what has no floor beside what is off already.** A stair or a void held in that floor came off before, so the most a person can say is the rest (`most_m2`), and nothing comes off twice.
- **`all_hole`** is the one question about a hole we hold over the whole floor. The answer is about that hole itself, so there the m2 are all that has no floor, up to the room's size.
- **0**: all that is free is floor, and the line says "nothing comes off this room, as you said". **All of it**: no floor line; the total and "Not measured" say that it is by your answer.
- **Where in the room it lies nobody said.** So the number of the room's ceiling, skirting and walls does not move, and they stay in doubt; and so does the ceiling of the room below, but where it carries its own question "is it open to the floor above?". Where the two floors do not line up, every ceiling below is in doubt (`Held.note_below`, one rule for a stair and for this).
- **Several rooms at one place**, as one stair drawn over a hall and a landing: the person gives the m2 **room by room**, in the one answer, each held against what is free in that room. A room left out keeps its doubt, and is not asked again. One number for all of them is refused at once, with the rooms named: code never shares m2 out among rooms.
- **A second number for one room**, from another question, is not worked in, and said (P1286). Two rooms of one answer that a person says are one space have both numbers together.
- **Nothing comes off twice.** An answer remembers what was off when it was asked. Where another answer makes us take more off there ourselves, as a stair over two rooms that are one now, the m2 are written down and not taken off. It remembers this within a run only: an answers file kept by hand does not say what was off (P1287).
- **A space that a person parted in two** takes no m2: its parts have one name, so no number could say which it is of (P1289).
- **What a person is asked** names what is off already, else they give the whole stair and it comes off twice: "How many m2 have no floor beside the 2.70 m2 already taken off?" Of `all_hole`: "We took all 30.00 m2 of this floor off. How many m2 have no floor in truth?"
- **For the stops**: `Choice.takes_m2`; at a place of one room `Spot.ask_m2`, its words, and `Spot.most_m2`, the most; at a place of several `Spot.rooms_m2`: each room's lasting name (`room`), what it is called, its most and its words. Neither: it takes no m2. `no_floor.refused` says in a plain sentence why an answer cannot be taken, before anything of it is kept. The answer is `4.2`, or `{"R1": 3.0, "R3": 1.2}` by those names. The third stop of the single run [asks for it](run.md#how-many-m2-have-no-floor-w1508).

<a id="a-door-as-drawn"></a>
### A door as drawn is no question (W1.532)

```mermaid
flowchart LR
    d["an inside door"] --> w{"is 'no printed size read'<br/>all there is to say?"}
    w -- "no" --> q["in doubt,<br/>and asked"]
    w -- "yes" --> b{"its width scaled<br/>off the plan?"}
    b -- "no" --> q
    b -- "yes" --> c["no doubt, no question:<br/>the line says how the<br/>width is known"] --> f["once on the<br/>draft's first sheet:<br/>how many"]
```

- **Why**: a width scaled off the plan is known as well as the length of every wall, and no wall is in doubt because its length is not printed. So the floor in the doorway, the skirting and the walls beside it are in no doubt for it either.
- **By the reason, never by the kind.** On 20 known houses 197 inside doors had this reason alone, and none was wrong, by eye. 30 had a further one ("no swing is drawn and no tag stands by it", "the drawing does not show clearly what stands here"), and two of those are not there: all 30 stay in doubt. For a new house, 0 of 197 means at most about 2 in 100.
- **Words**: "width as drawn, no printed size read". Never that the sheet prints none: we may not have read it (W1.308).
- **Two readings**: a door clear in one and in doubt in the other is one door, and its line is in doubt. They are paired by `Line.key`, where both words are one name.
- A line that holds more such doors stays one line, in doubt while one of them has a further reason. Code: `_not_sure` and `_noted` in `bim/joblist/held/doors.py`, `_doors` in `lines.py`, `as_drawn` in `bim/run/listing.py`.

<a id="a-door-is-there"></a>

### A door is there (W1.507)

A door drawn in front of an opening we hold is not counted, but asked about. "Yes, there is one", or "No, there are two doors", adds it.

```mermaid
flowchart LR
    q["the question on<br/>the opening"] -- "yes, or two doors" --> d["the door as the reading<br/>that asked has it:<br/>place, width off the drawing"]
    d --> v{"add_lone_door,<br/>in each reading"}
    v -- held --> one["counted once, a line<br/>'By your answer'; the question<br/>leaves the other doors"]
    v -- "a wall along it, or a door or an<br/>opening in a wall within 0.3 m" --> no["not counted: said why,<br/>and it stays in doubt"]
    v -- "a door with no wall<br/>within 0.3 m" --> had["on the list already: said,<br/>and the question is closed"]
```

- **Both readings are offered the door**, also where only one saw it (`door_said.py`). Else they would differ, and the same door would be asked about again.
- **It is held as [a door by itself](bim-model.md#a-door-by-itself)**: it comes off no wall and no skirting. Its width stays assumed, and its line says so.
- **Two doors in front of one opening** are two questions, told apart by their places: a yes is for one of them.
- **Beside another door with no wall and the same width that is still in question**, the two share a line, and that line stays in doubt.

<a id="a-wall-that-is-none"></a>

**A wall that is none** (W1.299, W1.319, [ADR 0142](../../decisions/0142-a-wall-said-to-be-none-is-left-out-and-the-storey-built-again.md)). "Is it a wall?" is asked of a thin outside wall (W1.578) and of a wall thicker than a new one
can be. "All new" does not answer it: that question is on the house, this one on the wall. A lining on a thicker wall is a wall too, and its thickness is not to be trusted: the question says so; an answer "a lining" is not built (P1469). "No" takes it out. Nothing held is edited: `no_wall.without` leaves the wall out of the saved reading, and the BIM model is built again.

```mermaid
flowchart TD
    no["'No, that is no wall'"] --> out["the wall leaves<br/>the saved reading"]
    out --> find["the spaces that touched it are<br/>found again between the walls left;<br/>all others stay as read"]
    find --> n{"what stands<br/>there now?"}
    n -- "one old room, bigger" --> one["the same room:<br/>it keeps its name"]
    n -- "two old rooms, together" --> two["one space by walls,<br/>with both names"]
    n -- "open to the outside" --> lost["not held: listed as found,<br/>not closed, and asked about"]
    one --> v["the BIM model again,<br/>through the validator"]
    two --> v
    lost --> v
    v --> list["the whole list again"]
```

- **What two rooms agree on stays; the rest is open again**: one flat and one not said is not said. An area printed for one of two names says nothing of both. An answer about one part is not about the whole; [when it is](#what-each-answer-does).
- **A printed area is checked against the new outline**, 5% as for any room. A side that was a guess only because the size did not fit is a guess no more [where the whole is held against the prints](#one-space); so is one that was a guess only because of a line between two rooms that are now one.
- **A stair or a void that runs into the space** makes the whole space a question: it is counted as floor, and how much is stair is not known. A false wall inside a stair changes no floor.
- **Doors in it** are not counted, and are asked about: they stand in what is no wall.
- **Questions follow**: those on the wall, on a line that ended on it, on a size it spoiled or on a space it hid are gone. A wall that ended on it has an open end now, and that is asked.
- **It is said** on every line of the rooms found again: "you said that this is no wall".
- **Only the shape asked about goes.** It leaves the other reading too where that has the same shape, sharing over half of each. A wall of another shape there, as a real thin one inside the thick one, stays, and the
  two readings differ: asked, never lost in silence (`answers._taken_out`, W1.327).
- **Taken back**, the first list is there again, byte for byte.

**Known limits.** Only a wall over 600 mm, or an outside one under 100, is asked about: any other false one cannot be said to be none (P420). A real wall that ended on the false one is not run on to the next: the two rooms beside it run together (P421).

<a id="does-not-come-back"></a>

**What an answer took out of one reading does not come back from the other** (W1.426). The two readings are compared again after an answer, and there the one thing looks as if one reading had never had it.
So each door that went, by itself or with its wall, is kept with its storey, tag and place (`Held.taken`, filled by `answers._doors_out`), and the steps that compare ask that list:

```mermaid
flowchart LR
    no["'no door there', or<br/>'that is no wall'"] --> t["the doors that went:<br/>storey, tag, place"]
    t --> tag["its tag at no opening:<br/>not asked about<br/>(`openings.py`)"]
    t --> door["went with its wall, and the other<br/>reading holds a door there:<br/>not 'did not find it'<br/>(`compare.doors_apart`)"]
```

- **No doubt is lost.** A door said not to be there has its answer. One that went with its wall is still asked about, by the reading it stood in, and one the first reading still holds stays in doubt, in words that say why.
- A door that went with its wall is the one the other reading holds within 300 mm of it and half that wall's thickness: a thin true wall may stand anywhere in a thick false one. With another tag it is another door, and is asked about.

"I don't know" changes nothing and is not asked again. An answer that names no question, no place or no choice that was ever offered stops the run and says
which, but for one to [a tag that stands at two doors](#one-thing); one that a later answer made needless is read, and does nothing. So is one about a stair, a lift, a void or an open ceiling whose outline is known by now (`answers._outlined`, W1.313). What the first sheet warns of is a column of the table (`doubts.Kind.warns`), read after the answers. Questions written by hand for one job (`asks.py`) take part
in the same order.

## What it changed, and stopping sooner

`play` runs the list after each answer and keeps the lines whose number or state changed, before and after, with the seconds it took. **Never who.**
`replay` sets the list after 0, 5, 10 ... answers, the rest on our guesses, against the list with all of them: lines nothing speaks against, lines
off by up to 10, 25, 50% and more, the line furthest off. **All the answers are the measure here, not the truth.**

## The page

`proto/w1272/page.py` makes one HTML file from a job's settings, and `page.html` is its shell. It holds the firm's drawing, so it is made outside git and
never published. No server, no outside link (the page's own rule forbids any), no model.

- One question at a time, one place at a time: the plan cut round the place, the place marked, a ring where it is too small to see. Two readings to choose
  between are blue and red. The choices are big buttons, each with what the code does with it, and always "I don't know".
- It works nothing out. Which choice makes which other place needless is worked out before, by a run for each choice alone, and the page only skips. A question
  that comes up because of an answer is on the next page made, with `ANSWERS.json` given.
- It keeps the seconds of each question while it is on screen, and no name. What is begun is kept in the browser, for that very page only.
- At the end, or at any stop: a file to save, or the same text to copy. The answers given to an earlier page are in it, first, so one file always holds all.

## Tests

`tests/test_joblist_page.py`: a house drawn by code; every open question and place is on the page, nothing is loaded from outside, and the page's own script,
run without a browser, gives a file that `house.py` reads. How it looks was checked by eye at phone and PC width.
`tests/test_joblist_answers.py`: each effect on a house drawn by code; houses drawn at random, asked until nothing is open: no place twice, none
that is settled, no answer lost, no other door moved, nothing changed by "I don't know", the replay of all answers is the full list, of none today's.
`tests/test_answers_change_the_draft.py`: each choice of the questions it was built on, once, to the draft; a yes on a room and its walls; one space, each sum by hand; the three answers of the trial through the run. `tests/test_answers_from_drawings.py`: the same three from drawn PDFs to the workbook.
`tests/test_joblist_windows.py`: windows, their names in both readings and what an answer does to them.
`tests/test_joblist_no_wall.py`: a false wall across a room, beside a stair, between two named rooms, and one whose removal opens the house, each sum by hand; houses drawn at random with a false wall
in them, taken out, are the same as the house drawn without.

## Code map

| File | What |
|---|---|
| `bim/joblist/questions.py` | the words, the choices, the lasting name of a place |
| `bim/joblist/no_wall.py` | the saved reading without a wall that is none, or a line between spaces that are one |
| `bim/joblist/answers/` | `work.py`: one run; `state.py`: `Work.open`, its questions and places; `said.py`: what an answer says; `names.py`, `places.py`, `walls.py`: where it lands; `steps.py`: `play`, `replay` |
| `proto/w1272/house.py`, `workbook.py` | scratch: the answers file, the sheets "Questions" and "Your answers"; each storey read from its own sheet and page (W1.294) |
| `proto/w1272/page.py`, `page.html` | scratch: the page |
