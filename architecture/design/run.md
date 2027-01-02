# The single run: from a job's drawings to a draft, stopping only where a person decides (W1.451)

**What this page is for:** the one command that joins the pieces, and its three human gates. **Built (W1.451), run on houses drawn by code and on two real ones** (P-011, P-012). Why: [ADR 0212](../../decisions/0212-one-run-with-human-gates-before-more-reading-rules.md).

> Where am I: [architecture](../ARCHITECTURE.md) → [the route](bim.md) → **this page**. The first gate's scope: [discovery](discovery.md). The questions: [questions](questions.md). The end: [the draft](draft.md).

```mermaid
flowchart LR
    pdf[("the job's PDFs")] --> g0{"GATE 1, first<br/>is this the job?"} --> g1{"GATE 1, then<br/>right sheets?<br/>which work is yours?"}
    g1 --> sc["code proves the scale,<br/>finds walls and rooms"] --> g2{"GATE 2, a floor at a time<br/>right scale?<br/>right outline?"}
    g2 --> bim[("BIM model,<br/>quantities")] --> g3{"GATE 3<br/>the biggest doubts,<br/>ten a job at most"}
    g3 --> out["draft take-off,<br/>the rest marked on it"] --> est(["the estimator<br/>checks it"])
    g0 & g1 & g2 & g3 -.-> clock[("minutes a person<br/>spent, by gate")]
```

## What each gate shows and takes

A gate is our word, and that of the files. A person is told "the first stop", "the second stop", "the third stop" (`gates.STOP`, W1.537).

| Gate | A person sees | A person answers | With no answer |
|---|---|---|---|
| 1, first. [What the job is](#what-the-job-is-w1479) | the kind of job in a sentence, with the words of the papers, their file and page; which pages show the old house; what is not in the draft. The picture: those pages, a red box round the words alone, line by line | yes; or "put right", with the kind, and the old pages where they are wrong | the run waits; with `--no-answer` it goes on, and the draft's first sheet says "not confirmed" |
| 1, then. Sheets and scope | every page of the folder on one picture, numbered; each page large by itself, under a grid of its mm of paper (`pages/01.png`), to read a box off; the kinds of work | which page is which floor, lowest first, and the box round its plan; which work is **not** theirs | the run waits |
| 2. Scale and outline | one picture a floor: the outline over the plan, a space that is not counted in grey, named in the question with its m2, and the longest printed size [that proves the scale](#what-the-picture-of-gate-2-may-claim) beside what we measure for it. Where no scale is known: the plan alone | yes, and with it [how much of each space not counted is floor](#a-space-that-is-not-counted-w1470); ["nearly"](#nearly-right-w1593), with what is wrong; another scale; "outline wrong", with the place; or leave the floor out | the run waits; with `--no-answer` that floor is not measured, and the draft says so |
| 3. Biggest doubts | one doubt at a time, on a picture, the most money first; big and medium ones only, never a small one to fill up the ten | one of its choices, or "I don't know"; to "some of it is stair", or open, or a hole, also [how many m2 have no floor](#how-many-m2-have-no-floor-w1508) | the run waits; with `--no-answer` it stays a mark on its line |

A file name too long for its page at gate 1, on the picture of the job and on that of the sheets, loses first the words that all the files share, then those that most share, till it fits. So "existing", "proposed" and the floor stay where they tell two sheets apart.

### What the job is (W1.479)

In the trial nobody said what the job was: a new house in place of an old one. The papers said it on their first page. So the run says it first, before any floor ([ADR 0223](../../decisions/0223-the-run-says-what-the-job-is-first.md)), and asks "What is the job?" only where the answer changes the draft ([ADR 0239](../../decisions/0239-which-kind-of-new-house-is-no-question.md)).

```mermaid
flowchart TD
    pdf[("all pages")] --> w["code finds the pages that speak of the<br/>job, and numbers their sentences;<br/>on drawings: the words that may"]
    w -- "none" --> ask
    w --> ai["two blind looks: the AI gives ids<br/>what they say, from a closed list"]
    ai -- "no answer, twice" --> ask
    ai --> n{"do the papers say that a new<br/>house is built, and does nothing<br/>say that one is altered?"}
    n -- "yes, and which<br/>kind is sure" --> say
    n -- "yes, but not which" --> some["'a new house' is offered,<br/>with what is not known"] --> p
    n -- no --> k{"do the papers' facts<br/>make one kind?"}
    k -- "no: nothing, a part,<br/>or two things" --> ask["no kind is offered:<br/>what was found is shown,<br/>and a person says it"]
    k -- "yes" --> r{"does a drawing, or a sentence<br/>the looks differ on,<br/>say another thing?"}
    r -- yes --> ask
    r -- no --> say["the kind is offered,<br/>with its sentences"]
    say & ask --> p{"a person: yes,<br/>or put right"} --> j[("the job")] --> d["the draft's first sheet"]
    j -- "a new house" --> l["the list: 'is all<br/>of this new work?'<br/>is answered: all new"]
```

| The facts of the papers | The kind |
|---|---|
| a new house is built; nothing stands on the plot | a new house on a clear plot |
| a new house is built; the old house is pulled down | a new house in place of an old one |
| a new house is built; the old house stays | a new house beside one that stays |
| a house that stays is made larger | an extension |
| a house that stays is altered or done up | a refurbishment |
| both of the last two | a mix |
| a new house is built, alone or with any of: nothing stands on the plot, the old house or a part of it is pulled down, the old house stays; and they do not settle which of the three it is | a new house, which is not known |
| anything else, such as a new house and a house that is made larger | none: asked |

A part or an outbuilding that is pulled down changes no kind, but it speaks against a clear plot. What the papers say is pulled down, the old house or a part, stands on the draft's first sheet as not in it, whatever kind a person chose.

All that is said or done differently for a kind is one row of one table (`KINDS` in `bim/run/job.py`): its words, whether all of it is new work, whether the site is taken as cleared, what the old house is called, and whether a real house has had that kind. Of an old building that is altered, and of a new house, the draft's first sheet says on how many real jobs this was run, that amounts on them were checked against our own measure alone, and that no estimator has checked one yet (`OLD_BUILDINGS` and `NEW_HOUSES`, a line each, from the scorer's record of the day named there; W1.592). It says "new houses", never "on a clear plot", as that is what was counted. With no count, or 0, and of a new house of a kind not known, which no real run was called, it says "tried on drawn papers only". Another kind is another row.

- **The AI gives no word of its own**: it points at ids. Code copies the sentence, its file and its page ([principle 3](../ARCHITECTURE.md#principles)), and the table above gives the kind.
- **The three kinds of new house give the same numbers**, so a doubt among them is no question (W1.503). "A new house" is offered, a person says yes, and the draft's first sheet says that nobody knows whether an old house stands there, and whether it goes or stays; or, where the papers say that the old one is pulled down, what else we read that does not go with that. Whether it is a new house at all, or one that stays, is still asked.
- **Another scheme on the same land**: a line that the AI says is about one, or about an earlier permission, counts for nothing, whatever else it says. Where only one of the two looks says so, the line is one they differ on.
- **A sentence is shown short**: up to 40 words, cut at its own commas and stops, from the first piece that speaks of a house or of building work. The red box on the page shows all of it.
- **A drawing may raise the question, never answer it.** What it says never makes the kind; where it says that a house is made larger or altered and the papers do not, nothing is offered. An old house on a drawing speaks against a clear plot: then it is "a new house". A page is a drawing where it prints a scale and holds few letters, or holds much line work, or has no words at all (a scan): [rules register](rules-register.md#the-single-run). So a paper that is a scan is not read, and the question says how many pages have no words.
- **The old lines**: the words on a drawing, or its file name, may say that it shows the old house. A new plan with the old house's outline laid on it is told apart: that drawing is measured, the outline is no part of the work, and the draft's first sheet says to look that no wall was made of it. A drawing of the old house, sure in both looks: the page is named "by its title", "only to compare", and the question says what is and what is not measured, by the kind of job; for one in place of an old house: "We measure the new house. We do not measure the old one." Where a line on the page is the title of a new plan, elevation or section too, it "shows both", and is not said to be left unmeasured. The job's own name ("Proposed extension") is no such title; not sure, the page stays an old one. Only the title of a new floor plan lets a floor be read off such a page: with new elevations or a new site plan beside it, the floor plan there is still the old one. Not sure: "may show". **A title can be wrong**, so a yes is to the kind of job, and the question says so. A floor that is then to be read off a page that shows the old house, or that a look of the AI doubts, and that has no title of a new floor plan, stops the run at the sheets question, before anything is read: "Which page is the new ground floor?". So does a ceiling plan, a schedule or another plan given on a page confirmed as the old house. A person who stays with that page puts the job right. A floor read off any of the others, or with one of them beside its plan, is told on the draft's first sheet, also after a "yes". Pages that a person names as the old house take the place of the sure ones and of those that "may". A page that "shows both", or has the outline, still warns, but for those they named.
- **A page that was used is named as used**, on the first sheet, once, with all it was used for: under CHECK where it shows or may show the old house, both, or its outline (the outline is only to compare, the sheet itself was measured); a ceiling plan, a schedule or another plan with nothing against it under "Also read". The list "not measured" holds only pages that no floor was read with.
- **Not in the draft**: demolition. For a new house on a clear plot, or in place of an old one, the site is taken as cleared; beside one that stays it is not, and that house is not measured; the same for "a new house" of a kind not known. Said here, and on the first sheet.
- **What is never read**: a file named in `never_open.txt` beside it, by [the schedule finder's rule](reader-windows.md#which-sheets-print-the-sizes). The whole run leaves it alone: it is not opened, drawn, offered as a sheet or in the job's mark, and the draft's first sheet says how many there are. And a page with a pound sign on it, by the same finder's rule: the question counts them. A schedule listed by hand at gate 1 is still read whole (P1284).
- **How much is read**: the pages of papers that speak of a house or of building work, the first such page of each file before the second, up to a length that one look takes in. More than that: the question says how many pages were not read.
- **Which drawings have a title of a plan, a section or an elevation** is kept too, by file and page alone (`Found.drawn`, W1.588): it says nothing of the job, and the draft names [the unused ones](draft.md#pages-not-used) by it.
- **No word of the papers is kept**, as papers name people ([ADR 0223](../../decisions/0223-the-run-says-what-the-job-is-first.md)). The AI's raw answers to this question, a refused one too, are kept beside the used ones (`look_1_raw.json`): in them any text that is no id and no word of our lists is left out, and its length is told. `question.json` and the AI's saved answers hold the file, the page, the place on it, ids, and words of our own lists. Each time the question is shown, the sentences are read off the PDF again, the command prints them, and its picture is drawn among the machine's passing files. Each start has a folder of its own there, its owner's alone, as two starts may be at work at once; `shown.txt` beside the question keeps where. All of a run's go once the question is answered or the run is over. **What a killed run leaves, open to its owner alone, stands until the job's first start a day or more later, and for good if that job is never started again** (P1220): a start takes away this job's folders older than a day, never a younger one, and stops for none it may not touch. This is true of text: `gate1/` keeps every page of the folder as a picture, papers too, as it did before. The AI's calls leave no record on the machine (`--no-session-persistence`). The draft's first sheet names the paper and the page.
- **It is asked for these files.** Its folder, `job/<mark>/`, stands on the bytes of all PDFs: a new paper asks again. Answered, it is not worked out again, and what was shown stays what was answered. It is in no floor's mark: a changed answer reads no floor again. A run begun before this is asked once more, and keeps its readings.

### What the picture of gate 2 may claim

The first real run showed a note's number as if it were a printed size, on two floors whose scale was right (W1.460). A person who trusts that gives another scale, and the whole floor goes wrong "by your answer".

```mermaid
flowchart TD
    n["a number by a line"] --> p{"did printed dimensions<br/>prove this scale to<br/>the scale finder?"}
    p -- "no, and nothing is<br/>said to be a little off" --> none["no pair of numbers:<br/>'No printed size checks this scale.'"]
    p -- "no: they, or a scale bar,<br/>are a little off it" --> off["no pair of numbers: 'The printed<br/>sizes are a little off this scale'"]
    p -- yes --> f{"does this one fit<br/>the scale, by the<br/>finder's own rule?"}
    f -- "no: a note, a level, a step" --> skip["left out"]
    f -- yes --> show["the longest of them:<br/>'printed ..., we measure ...'"]
```

- The question says the same as the picture (`scale_check`). By a scale bar, or by nothing: no printed size checks it. Where the scale's own words say that the printed sizes, or a scale bar, are a little off it, the picture says that too, and never that no size checks it (W1.510).
- A [wall our code could not finish](reader-left-out.md) is on it where it was read, in the orange of a thing in doubt, with "wall not held" (W1.558).
- **Green is a room on the list.** A stair, a void or a scrap under 0.25 m2 is on no line: grey, with "not counted". The question names each with its m2, and a room that the BIM model refused, which has no colour at all; "yes" goes on without them, and the draft names them in the same words, by [one rule](quantities.md#spaces-left-out): the largest first, scraps as one count, and what to do if one should count (W1.461). A space with a letter on it is one a person may [say more of](#a-space-that-is-not-counted-w1470).
- **A space between walls that is in no room** has a ring at its place and its words beside it, "about 18.0 m2, in no room" (W1.492): no outline was read, so none is
  drawn and nothing is coloured. Where [the walls do not show that it is inside](quantities.md#is-it-inside) the words end "a room, or outside?". They give way to what is
  written there already. A place outside the plan's box has no ring and no words on the picture, and the question says "beyond the edge of this picture": pushed onto the page, its words
  would name another room. A floor with none has the picture and the question it had.
- **"The longest we could read"**, not "the longest": a longer size may be printed that no code read (W1.465).
- **The words are those the answer takes.** The scale finder speaks of a settings file ("scale_sure"); the question says "sure". At gate 3 a question whose answer a floor plan cannot show says where to look, as for a flat ceiling the section.

### A space that is not counted (W1.470)

The AI may take a hall or a landing for a stair. A person at gate 2 sees it, and may say how much of it is floor.

```mermaid
flowchart LR
    s["a space on no floor line,<br/>with a letter on the picture"] --> a{"a person says"}
    a -- "nothing" --> n["as today: named,<br/>the totals in doubt"]
    a -- "none" --> z["no floor, by a person:<br/>off the list and<br/>out of the doubt"]
    a -- "all, or a number of m2" --> f["on the floor line,<br/>'by your answer'"]
    f --> c{"has it a ceiling?"}
    c -- "yes" --> cy["the same m2 on the ceiling<br/>line, less what is open<br/>to the floor above"]
    c -- "no" --> cn["no ceiling line"]
    c -- "not said" --> cq["no ceiling line, and the<br/>ceiling total in doubt"]
```

- **Asked as to a person** (W1.472): "The grey space A (Stairs) is 30.00 m2. How much of it is floor: none, all, or how many m2? And has that floor a ceiling?" How to write the answer down stands apart in the question file (`how_to_answer`), for whoever shows the question; it is not read out.
- **The letter** is large and stands where the space is widest, so it is not read as the drawn void or stair alone. It is seen through: the name printed under it can still be read. "grey with a letter: not counted" stands once, in the corner.
- **One answer file a floor, as before**: "yes" may hold `spaces`. The question's `spaces` lists each with its letter, its name, `most_m2`, and `space`: its size and where it lies. The answer names it by `space`, never by the letter, so it cannot move to another space. Any other words there are refused.
- **The most** is the space less what another room or hole held there covers. More is refused in a plain sentence; so is 0 (that is "none"), and a ceiling with no floor.
- **A help, no more**: where [the stairs step](#the-stairs-step-w1463) measured a stair drawn in the space, its m2 stand beside it (`stair_m2`). No split is worked out from it, and nothing is filled in.
- **It counts for the reading it was given on.** A floor read again has a question of its own. Where the space is not there any more, as when a later rule holds it as a room, the old answer is not used and the draft's first sheet says so.
- **What is kept**: the m2, the gate, the date and the time. So `answered` is needed here, with its time and offset. Nothing about who answered.
- **Not asked**: a scrap, and a room that the BIM model refused, as that one may lie over a room we hold.
- What the lines and totals then say: [floor that a person gave](quantities.md#floor-that-a-person-gave).

### Nearly right (W1.593)

A floor with one wrong corner was measured with no mark, or lost whole.

```mermaid
flowchart LR
    p["a person looks at<br/>the outline"] --> y["yes"] --> m["measured"]
    p --> n["nearly, and what is wrong,<br/>in the person's words"] --> d["measured as it stands;<br/>one doubt on the floor"]
    p --> w["outline wrong,<br/>or leave it out"] --> o["in no number"]
```

- **"Nearly" holds all that a "yes" may**, and `where`: what is wrong, and about how much if the person knows. Without it, it is refused.
- **No number of ours is made from it.** One doubt (`nearly`, in `doubts.KINDS`) is held with the floor's others: its rooms, its walls, the floor in its doorways and every total they stand in are "In doubt". Doors and windows are not. No stop asks it again.
- **The first sheet** says it with the person's words, and so does "Questions".
- **The question says what each answer does** (`run._answers`): for the floor left out, with the m2 of floor as read (`floor_m2`), so that nobody loses a floor by one word unawares. The first sheet has them too, beside "NOT MEASURED". Of a floor that is [not supported](#not-supported) it says only that, as a "yes" measures nothing there.

The estimator's check of the draft is not a gate of the run: the draft is the end of it, always a draft.

## The rules

1. **Stop and go on.** The run writes a gate's question to a file and stops. The answer is a file too. Started again, it goes on from there and repeats nothing: no AI call and no question twice.
2. **A changed answer reruns what stands on it, and only that.**
3. **A person's scale is a number with a basis**: "given by a person", with the gate ([principle 4](../ARCHITECTURE.md#principles)). Its lines and their totals are "by your answer", never "no doubt found"; a count needs no scale. An outline is never drawn by the AI. A person who says it is wrong names the place. In the first version nothing mends it (P1133): that floor is not measured, and the draft says why and where.
4. **Never silent.** A floor that fails, a kind of work ruled out and one we do not cover each stand in the draft with the reason.
5. **The clock** counts from a question shown to its answer, by gate and floor, and apart from it the time a person spends on set-up by hand. Whoever shows the question (today the Claude session) writes both times, `shown` and `answered`, in the
   answer file; the time a question file was written is never used. A break is written as a pause and taken off. Times put right in the same answer take the place of the old ones; another answer adds its own. A time that is missing is "not timed", counted and shown as such, never taken as zero. No name of a person is kept.
6. **No firm is named in the code**, and the run knows no single job: what is true of one job stands in its own files, outside git.
7. **A screen never touches the run.** The run only adds facts to [one status file](#the-status-file). It never waits for a reader, reads nothing back from it and imports nothing of a screen. Where the file cannot be written, the run goes on, gives the same draft and says so at the end.

## How it runs

```mermaid
flowchart TD
    start["the command, each time"] --> q0{"gate 1: is the kind<br/>of job answered?"}
    q0 -- "no" --> stop
    q0 -- "yes, or --no-answer" --> q1{"gate 1: are the<br/>sheets answered?"}
    q1 -- no --> stop["writes question.json and<br/>picture.png, and stops<br/>(of what the job is: no<br/>picture and no words kept)"]
    q1 -- yes --> f["each floor: is this sheet, box<br/>and scale read already?"]
    f -- "no" --> read["read it, step by step;<br/>a step done is not done again"]
    f -- "yes: 0 AI calls" --> q2
    read -- "a step refused twice,<br/>but not the stairs" --> out["not measured,<br/>with the reason"]
    read --> q2{"gate 2<br/>answered?"}
    q2 -- "no" --> stop
    q2 -- "another scale" --> f
    q2 -- "outline wrong, left out" --> out
    q2 -- "yes, or nearly" --> l["the list, with the<br/>answers so far"]
    l --> q3{"a big or medium doubt<br/>left, and fewer than<br/>ten asked?"}
    q3 -- "yes, no answer yet" --> stop
    q3 -- "answered" --> l
    q3 -- "no" --> d["the draft"]
    out --> d
```

- **Nothing is remembered but files**, each written whole by one helper (`whole.py`), so that two starts at once do not break each other, [UTF-8 on every machine](code-guidelines.md#4a-text-files). Every start goes through all the steps again and finds what is done. A floor's reading is kept under a mark of all it stands on: its sheets' bytes, its box, its name, its scale. A changed scale is another mark, so that floor alone is read again; the
  old answer put back finds the old reading. Two floors are read at the same time.
- **An earlier draft is moved, never deleted** (`earlier/`), at every start: it never stands beside answers it was not made from.
- **Gate 2 asks all floors that are read at once**, each in a file of its own, to be shown one at a time.
- **Gate 3 asks one doubt at a time**, as an answer may settle the next one. An answer counts for the readings it was given on: ids are named by a reading, and another reading may give one to another door. So after a floor is read again its old answers are not used, and the run says so.
- **Ten is ten put to a person**, those no longer used too.
- **A step that asks the AI and is refused twice is not run a third time**: that floor is not measured, with the reason; [the stairs](#the-stairs-step-w1463) alone do not stop a floor. `--read-again FLOOR` goes on from the step that failed, for a call that failed because the line was down; the terminal gives the whole command to type; the draft and the status file say `--read-again` and the floor, with no path, as a path may hold a person's name (W1.463). The reason tells an AI that refused, which `--read-again` may cure, from [a fault of ours](faults.md), which it does not: that page says what is told of it, and where. A floor that was read whole is read anew, [once](#a-large-part-is-missing-w1519).

### A large part is missing (W1.519)

A space in no room was named, but not how much it weighs, so a draft with most of a floor missing read like any other.

```mermaid
flowchart LR
    r["a floor, read"] --> q{"in no room: over a<br/>quarter of the floor<br/>that is listed?"}
    q -- "no" --> n["nothing new is said"]
    q -- "yes" --> s["stop 2: not supported;<br/>both m2, and that it can<br/>be read again, once"]
    s -- "yes, and no more" --> o["the floor is in<br/>no number"]
    s -- "the person brings<br/>it back" --> d["the draft's first note<br/>says both m2"]
    s -- "--read-again FLOOR" --> t["the floor is read anew;<br/>the first reading is kept"]
    t --> w{"stop 2 names both<br/>readings by m2:<br/>which one stands?"}
    w -- "yes" --> two["the second"]
    w -- "the first reading" --> one["the first, with all<br/>that was said of it"]
```

- **Since W1.579 such a floor is [not supported](#not-supported)**: what follows here is said of one that a person brought back.
- **The words**: "Ground floor: about 80.0 m2 is in no room, and the list has 9.60 m2 of floor there. It is in no number." Where the walls do not show that it is inside: "These may be rooms, or outside the house: look at the picture", and only then the way on. Where the stop's picture does not mark each of them, and on the draft, which has no picture, it says "the plan". First of all notes on the draft's first sheet. Two such spaces are named by their two sizes, never as a sum, as both are rough. No number of the draft moves. The quarter is [a guess](rules-register.md#the-single-run).
- **It is the same space that [is named as in no room](quantities.md#spaces-left-out)**: what is not named there is not weighed here.
- **A person may bring it back or have it read again.** Stop 2 says that the floor can be read again: "it may or may not find it". The question file says how (`read_again`).
- **Only that floor is read anew**, under a mark of its own and at the scale a person gave for the first; the other floors and their answers stay. Its stop 2 is asked again. An answer of gate 3 that stood on the first reading is not used for the second, and one given for several floors at once stands on the others; the draft names it, and says that what is still in doubt was asked again or is marked in the list.
- **Once a reading.** Beside the folder of a floor's readings, `read again.txt` names the one that was read anew, and `stands.txt` the one that stop 2 showed last, which is the one `--read-again` takes; other papers or another scale make another reading. A second try is refused in a sentence. Where the stairs failed, `--read-again` mends them first, and nothing else is offered till then.
- **Which one stands** is the person's word, and the draft's first sheet says that the floor was read twice and which reading it stands on. Where the second did not end, the first stands and the draft says why.
- A space's name in the middle of a question's few words is written out on the first sheet, never as three dots.

<a id="not-supported"></a>
### Not supported (W1.579)

What we do not cover is refused, not listed with a warning ([ADR 0274](../../decisions/0274-a-floor-we-do-not-support-is-in-no-number.md)). `refusals.REFUSALS` is one list, a line for each kind: its name, as [the reader's list](bim-reader.md#built-and-not-supported-w1312) has it, what it sees in a floor that was read, and why in words. One line today: a large part in no room.

```mermaid
flowchart TD
    r["a floor, read"] --> l{"is it one of<br/>the list?"}
    l -- no --> s["the second stop,<br/>as for any floor"]
    l -- yes --> q["the second stop says it first:<br/>not supported, why, that it can be read<br/>again, and how to bring it back"]
    q -- "yes, and no more" --> out["in no number; 'Not measured'<br/>says why, and what may be done"]
    q -- "yes, and 'outside the house'<br/>or 'count the rest'" --> in["every line as before; the first<br/>sheet says who brought it back"]
    q -- "nobody answers" --> out2["not measured,<br/>as any floor"]
```

- **"Yes" alone does not bring it back**, and the stop says so first of all: "This floor is not supported, and will be in no number, unless you say one of the two things below."
- **Two ways**, in the answer file `"not_supported"`: "outside the house", where what is in no room is no part of it, or not of this job, as where an office floor goes on past the edge of the job; "count the rest", where the person adds what is missing. Neither makes m2 out of a rough size, and what is asked about those spaces stays as it is.
- **The other floors** hear of it as of any floor that is not measured: a total of the house is without it, and says so.
- **The status file** has its name in the list and its numbers (`not_supported`), and [`evals/refused.py`](evals-by-house.md#what-was-refused) counts them over many jobs.
- A new kind is a line in that list, and no branch in the run: `tests/test_refusals.py` proves it with one that only the test knows.

### A wall far off the plan (W1.554)

One wall line read as running far away makes a floor that no check can lay out. So after a "yes" at the second stop a floor whose walls span over 10,000 m2 of ground ([why](rules-register.md#the-single-run)) is not measured. The draft says why, and names the wall: its kind, its length, the room beside it (`far_off.why_not`). It says that the fault is ours if the scale is right, and that the status file has it, and that another reading may come out the same (W1.584).

### The stairs step (W1.463)

```mermaid
flowchart LR
    d["the rooms and doors<br/>of a floor, read"] --> f["code finds each place<br/>that looks like steps"] --> a["two blind AI looks<br/>a place"] --> m["code measures"] --> l{"sure, and it<br/>arrives here or is cut<br/>at its break line?"}
    l -- yes --> off["its area comes off the<br/>room it is drawn in,<br/>assumed and asked"]
    l -- no --> q["nothing comes off,<br/>and it is asked"]
```

- The last three steps of a floor: `stairs.py` finds, asks and measures ([stairs](reader-rooms.md#stairs)). The list takes it from there ([a stair drawn in a room](quantities.md#stair-opening)); the run adds no rule. A floor with no such place costs no AI call.
- **What it costs**: on the 14 known floors of W1.326 there were 20 places, so 40 looks a reading: about 3 a floor, some 15 seconds each. Counted there, not on a run.
- Its settings are a file of its own (`stairs/settings.json`): the scale there is the one found, and in `config.json` a scale is one that a person gave.
- A run begun before this step does it at its next start, also for a floor already answered at gate 2.
- **When it fails, the floor is still listed** (W1.468): its rooms and doors were read. Any other failed step stops the floor.

```mermaid
flowchart LR
    s["the stairs step<br/>of a floor"] -- "fails" --> l["the floor is listed,<br/>no stair taken off"] --> t["its rooms' floor and ceiling,<br/>and the totals: in doubt"] --> n["'Not measured' says why,<br/>and how to go on"]
    n -- "--read-again FLOOR" --> s
    s -- "done" --> ok["the list with its stairs,<br/>the doubt gone"]
```

- The floor and the ceiling of each room there and those two totals say "the stairs could not be read, no stair is taken off this floor"; the house's totals say that the floor's total "is a question of its own" (W1.512): any of the rooms may hold the stair and be too big. It is one doubt, a mark: gate 3 does not ask it. Not on a space given as floor at gate 2, nor on the floor of a room where a person said how many m2 are stair; the m2 of a lift, a void or another hole say nothing of a stair, so there it stays (W1.511). A room answered "no stair here" keeps it (P1352). Walls, doors and skirting do not get it. The ceilings of the floor below say that the floor above may be open, as a stair that nobody read may come up through it (W1.574).
- `--read-again` does the stairs alone. Gate 2 is not asked again, and an answer of gate 3 counts where its question is still asked in the same words.

## The status file

```mermaid
flowchart LR
    run["the run"] -- "only adds facts" --> s[("status.jsonl")]
    run --> r[("saved results:<br/>gates, readings,<br/>list, draft")]
    s & r -. "read only" .-> scr["a screen: progress,<br/>later a 3D house<br/>(not built)"]
```

`status.jsonl` in the run's folder, one fact a line. Built (W1.451); no screen is.

| Word | What it holds |
|---|---|
| `time` | when it was written, with its offset. The program's time, never a person's minutes: those are the clock's |
| `floor` | the floor's name; empty for the whole job |
| `step` | "run", "papers" (what the job is), "reading" (a whole floor), a step of the reading ("01 find"), a gate, or "draft" |
| `state` | "started", "done", "failed" or "waiting" (at a gate; a reading with no known scale waits for gate 2) |
| `at` | where its result stands in the run's folder: a reading, a gate's question, the draft |
| `why` | why it failed, or waits |
| `fault` | of what failed: [its kind and where](faults.md) |
| `left_out`, `tries` | beside "done" of a step that did without [walls our code could not finish](reader-left-out.md): their ids, and how many tries it took; `fault` is then what tripped |

- **Only the facts after the last "run started" count**, and among them the last one of a floor and a step. So a gate answered since, or a draft moved to `earlier/`, is not shown as if it still held. Each start tells "reading" again for every floor, also one read before; a step inside a
  reading is told only by the start that does it.
- **A floor that ends up not measured is "reading failed"**, with why: also one a person left out or whose outline is wrong.
- **"Run done" means that this start is over**: it waits at a gate, or there is a draft. A run that was killed says neither "done" nor "failed".
- A line that is no fact is one cut short when a run was stopped: a reader passes over it.
- It names a job's floors and files, so it stays outside git with the rest.

## Minutes and calls (W1.514)

```mermaid
flowchart LR
    c[("clock.json: each start<br/>of the run, its begin<br/>and its end")] --> h["the house took<br/>52 minutes, waiting at<br/>the stops left out"]
    l[("ai.jsonl of each<br/>reading")] --> f["the AI worked 47 minutes<br/>on this floor, and was<br/>asked 12 times"]
    h & f --> s["the draft's<br/>first sheet"]
```

- **Two times, each with its name.** The AI's on a floor is the seconds of its calls, at every scale the floor was read at, without the waits for a busy AI. The house's is the time that passed from each start of the run to its stop, the waits in it. Floors are read side by side, so the two never add up.
- **A person's minutes are never in either**: the stops fall between two starts. They stay in the clock, in lines of their own.
- **The house counts every question put**, also on a floor that had another name then or is left out now, and on earlier papers. Such a floor has no line of its own.
- **One line more** where the house's answers came through two or more versions of the `claude` program, which names them ([the record](model-calls.md#the-record)). An answer whose version is not told gives no line.
- **Not kept is said, never a zero.** A start that was killed has a begin and no end: "at least". Where not one question was kept there is no line on the house, as the minutes of a later start would pass for all of it (W1.592). So a run or a floor begun before this was kept. Files: `bim/run/worked.py`, `clock.py`, [`asked.py`](model-calls.md#the-record).

## An answer

One JSON file, `answer.json`, beside its question. The question says what it may hold. All have `shown` and `answered` (date, time and offset) and `pauses` (`[{"from", "to"}]`). An answer that cannot be used stops the run with the reason; a word it does not know, a name of a person among them, is refused.

| Gate | It holds |
|---|---|
| 1, what the job is | `says`: "yes", only where a kind is offered; or "put right", with `kind`: "new", "in place of old", "beside one that stays", "new house" (which of the three is not known), "extension", "refurbishment" or "mix", and where they are wrong `old`: the pages that show the old house, `[{"file", "page"}]`. Its date, time and offset are needed: they stand in the draft |
| 1, the sheets | `floors`, lowest first: `name` (two that differ in signs alone, "Level -1" and "Level 1", are refused: a name is a folder too), `file`, `page`, `box_mm`, `number` (the sheet's own), and where there is one `scale`, `sure`, `ceilings`, `schedules`, `plans`, and on an altered house [`old`](bim-model-old-walls.md#in-the-run-and-the-draft), its plan as it is now: `{"file", "page", "box_mm"}`, with its `scale` if another; `not_yours`: kinds of work; [`by_type`](wall-types.md): true where inside walls are priced by type; [`only_a_part`](part-of-a-job.md#the-questions-at-the-stops): true where not all of it is theirs, and then `not_my_floors`, by name; `set_up`: the time spent on boxes and scales, `{"shown", "answered", "pauses"}` |
| 2 | `says`: "yes", with `spaces` where there are any (`{"<space>": {"floor": "none", "all" or m2, "ceiling": true or false}}`) and [`height`](run-questions.md#how-high-the-ceiling-is-w1518) and [`shared`](run-questions.md#a-wall-shared-with-a-neighbour-w1531), which holds [what is not of this home](run-questions.md#what-is-not-of-this-home-w1571) too, and [`types`](wall-types.md) and [`not_mine`](part-of-a-job.md#the-questions-at-the-stops) and, where the job is not all new, [`old_work`](old-work.md#the-question); or "another scale" with `scale` (and `sure`, where the drawing speaks against it), "nearly" with `where` and all that a "yes" may hold, "outline wrong" with `where`, "leave it out" |
| 3 | `choice`, for all its places; or `places`: a choice for each. Where the question has `m2`, the answer may hold `m2` too: by place a number, or a number for each of its `rooms` ([how many m2 have no floor](#how-many-m2-have-no-floor-w1508)) |

### How high the ceiling is (W1.518)

Asked at the second stop, once a floor: [the questions of the second stop](run-questions.md#how-high-the-ceiling-is-w1518).

### How high the doors are (W1.534)

The same question takes one line more, once for the house: how high the inside doors are, as no sheet gives it for most. The rule, its words and what takes no such height: [the height of the doors](run-door-height.md).

### A wall shared with a neighbour (W1.531)

Asked at the second stop, on each floor by itself: [the questions of the second stop](run-questions.md#a-wall-shared-with-a-neighbour-w1531).

### How many m2 have no floor (W1.508)

A stair or a hole counted as floor was in 10 of the 16 houses of the blind test, 44 m2. The list takes the number ([no floor there](questions.md#no-floor-there)); here the third stop asks for it.

```mermaid
flowchart LR
    q["the question, and<br/>'if you say yes: how many<br/>m2 have no floor?',<br/>room by room"] --> a{"the answer"}
    a -- "yes, no number" --> d["written down,<br/>in doubt"]
    a -- "yes, with m2" --> r{"no_floor.refused:<br/>can it be taken?"}
    r -- "no" --> s["refused in a plain sentence;<br/>nothing is kept,<br/>the stop stays open"]
    r -- "yes" --> l["listing.works: the floor<br/>line and its total,<br/>'By your answer'"]
```

- **What a person reads** (`how_many.words`): for each room what is off already and the most there can be. "If you say "Yes, there is more": How many m2 have no floor beside the 2.70 m2 already taken off? Do not count those again. At most 27.30 m2. Leave out what you do not know."
- **What the answer file holds** (`how_many.asked`, `how_to_answer`): the question's `m2` lists by place the most, or its rooms with the name each goes by. One form for all: `"m2": {"<place>": 4.2}`, or `{"<place>": {"R1": 3.0, "R3": 1.2}}`.
- **0** is an answer: nothing comes off, and the line says so in words.
- **A question that takes no m2 is as it was**, and so is a draft with none given.
- It goes with its answer: where the floor is read again, both are not used, and the first sheet says so. Where an earlier answer is changed by hand and less floor is left, the number may be refused then, and is to be given again.

## Which doubts

`bim/run/money.py`, by the table of [biggest money first](questions.md#biggest-money-first): each kind of doubt is big, medium or small. Inside one size, a question with an answer the code can use comes before one whose answers are only written down; then goes the share of the measured work it can change. A stair taken off a floor (`stair_off`, `stair_more`) is medium, as one that was not. A space counted though our reading took it for a stair, a void or a lift (`walked`, [the rule](quantities.md#walked-into), W1.462) is medium too.

```mermaid
flowchart TD
    d["an open doubt"] --> w{"is it all<br/>new work?"}
    w -- "yes, that one" --> one["not asked: what the<br/>job is answers it"]
    w -- "another" --> m{"does it make a number of<br/>this draft a guess?"}
    m -- "no, and big<br/>or medium" --> c["'To confirm', on the<br/>first sheet, once;<br/>none of the ten"]
    m -- "yes" --> s{"does another question<br/>ask the same fact?"}
    s -- "yes" --> f["not asked: it takes<br/>the other one's answer"]
    s -- "no" --> t{"small?"}
    t -- "yes" --> mark["a mark on its line"]
    t -- "no" --> ten["one of the ten,<br/>biggest money first"]
```

- **Only what can change a number of this draft** (W1.471, [ADR 0219](../../decisions/0219-ten-questions-that-each-change-something-each-once.md)): at one of its places at least, it stands on a line or a total whose number it makes a guess (`Spot.moves`), of a kind we measure and that is the person's work. The code finds this from the list, never from a list of question names. It counts also where our code cannot work the true answer in yet: the line then stays in doubt.
- **"Is all of this new work?" is not asked here** (W1.479): [what the job is](#what-the-job-is-w1479) comes first. **Only a new house answers it**, with "all new". An extension, a refurbishment or a mix hands on no answer, and the question is not asked again either: "some of it is there already" would take a doubt off. Instead **every line and every total of such a job is in doubt** (`listing._some_stays`), but for each floor and ceiling of which [a person said what their work there is](old-work.md) (W1.569), and for a length of walls that [the old plan](bim-model-old-walls.md#in-the-run-and-the-draft) parts with nothing unclear, on a floor that has a new wall (W1.529): "some of this may be there already, and all of it is counted as new". It is that one open question on "Questions", never a second, and no number moves. The draft's first sheet says that old and new are not told apart; or, with an old plan, for which lengths they are, and that every number still counts all as new. Which part is old nobody has read (P1217); the second part of #422 brings a doubt of its own in place of this one. An answer to it from a run begun before is not used, and the first sheet says so. Nothing in the run reads off a sheet which walls, rooms or doors are there already. With `--no-answer`, and nobody to say what the job is, the first sheet says that some of it may be existing or to be demolished.
- **A big or medium one that moves none is "To confirm"** (`money.to_confirm`): what we take for granted, in plain words, each once a job, on the draft's first sheet, such as "no floor, wall or ceiling finish is named". Its question stays on the sheet "Questions".
- **One fact is asked once** ([how it is known](questions.md#one-fact)). A question that sets the same two sizes of the same room side by side in other words takes the answer of the one asked, so no line says yes and no, and the draft's first sheet says which answer went where. The flat ceiling is one question for all floors, floor by floor on one picture. It says that it takes one answer for all, or one for each room, so a loft that slopes is told apart from flat floors below; a room's answer moves nothing on another floor. A stair is asked on each floor.
- **An inside door with no printed size is no question for that alone** (W1.532): the first sheet says once how many there are, and that their widths are as drawn (`listing.as_drawn`; [the rule](questions.md#a-door-as-drawn)).
- **One answer for all, or one a place** (W1.478). Where an answer changes a room ("it slopes", "they are one space") and more places than one are marked, the question says so on one floor too (`money.EACH_PLACE`). It stays one question.
- **Every answer ends in the draft** (W1.478, [what each does](questions.md#what-each-answer-does)): the sheet "Your answers" lists each with what we did. A question whose places became one, as by "they are one space", is not asked again where each part was answered.
- **Places with the same words on one storey are one doubt**, with one picture, where no answer to it can take anything off. Else each place is one ([one thing](questions.md#one-thing)).
- **A medium doubt about cupboards alone is small**: rooms under 2 m2 (a guess, [rules register](rules-register.md#the-single-run)).

## Where the pieces do not fit by themselves

| What | What the run does |
|---|---|
| `proto/w1272/house.py` lays two readings side by side; the run makes one | It is given the same one twice. That finds no difference **and proves nothing**, so the draft's first sheet says that each floor stands on one reading, and the workbook "two readings agree" and the marked plans are not made |
| The list takes each storey as standing on the one before it. With a floor out in the middle, a void upstairs would come off the wrong ceiling | The floors on each side of a gap are listed apart, and their totals added up after |
| A floor under one that is not measured: nobody can say what a stair or a void takes off its ceiling | Its ceilings are "in doubt", with that question; so is the ceiling a stair or shaft of the floor beside the gap opens. These are marks: gate 3 does not ask them (P1135) |
| A floor left alone by a gap passes for a house of one floor, which needs no stair | The list's own rule is asked where the stair may be, as in a taller house, and those lines are "in doubt" (a mark too) |
| The list says "nothing was found" of a kind of work that is not on it | For a kind the run does not cover it says so instead |

## Gate 1 to come (not built)

Florin's two points, 30 Dec 2026 ([ADR 0215](../../decisions/0215-a-screen-only-reads-and-gate-1-becomes-the-big-picture.md), proposed). [What the job is](#what-the-job-is-w1479) is built. The rest needs the [front door](discovery.md#what-exists-and-how-it-is-tested); until it is back, the page and the box given by hand stay.

```mermaid
flowchart LR
    pdf[("the job's PDFs")] --> door["the front door finds<br/>the sheets"] --> big["how many floors, what was<br/>found, what is missing"] --> g1{"GATE 1:<br/>is that right, and is<br/>all of it your work?"}
    door --> which{"one sheet<br/>for each floor?"}
    which -- "yes: shown" --> big
    which -- "two fit, or none" --> ask["asked"] --> big
```

1. **The rest of the big picture**: how many floors, which drawings were found, what is missing, what we can measure.
2. **Which sheet is which floor is shown, not asked.** The run stops for it only when two sheets fit one floor, or none does. A person can correct one at any time; rule 2 covers that: only what stands on that sheet is read again.

## The first version

- Covers floors, ceilings, inside walls and inside doors ([ADR 0212](../../decisions/0212-one-run-with-human-gates-before-more-reading-rules.md)), and [the lengths of the outside walls](#outside-walls-in-the-draft). Windows, the area of the outside walls, outside doors, skirting, roofs, stairs and heights: "not measured". The list still works some of them out (`list/`), and the draft leaves them out by name. A stair has no line of its own, but [its step runs](#the-stairs-step-w1463): the area of a sure one comes off the floor of its room, assumed and asked.
- Sheet, plan box and scale may be given by hand at gate 1, in one file; the time counts as a person's. The [front door](discovery.md#what-exists-and-how-it-is-tested) that finds them is on a saved branch and comes later.
- The gates are files and pictures, shown to the person by a Claude session. There is no screen yet; [the status file](#the-status-file) is there for one.
- It runs the rooms reading of today (`proto/w1232/`), one reading a floor, as it is. It changes nothing in what is found.

### Outside walls in the draft

W1.516. The list worked them out already (`lines._walls`); the draft takes them over, each floor on its own lines, with no total for the house.

```mermaid
flowchart LR
    w["the outside walls<br/>held on a floor"] --> n{"any?"}
    n -- no --> m["'not measured', by name:<br/>never 0"]
    n -- yes --> c{"do they close<br/>as one ring?"}
    c -- yes --> two["two lines: along the middle,<br/>and round the outside"]
    c -- "only by touching" --> by["the same two lines, assumed, and<br/>one question with the places marked"]
    c -- no --> one["one line: added up as read,<br/>IN DOUBT, how many ends meet<br/>no other, and the widest distance"]
    one --> q["one question for the house, a place<br/>a floor, every such end marked"]
```

- **One question for the house** (`Kind.one_fact`): its open floors are the places, under each other on one picture, with one answer for all or one each.
- **Closed only by touching** (W1.505): in doubt until a person says that the walls [meet at the places marked](questions.md#outside-walls-that-only-touch).
- **Too short or too long, never "at least"**: a wall may be missing, and a yard's wall may be among them. The ends are called ends that meet no other, never gaps: which belongs to which nobody has read (`rules.loose_ends`).
- **No answer makes an open ring sure.** "There is a real gap" and "they meet all round" are both written down, and the line stays "In doubt": neither says how long the walls are.
- **Each says** the thickness as drawn, that openings are not taken off, and that what the wall is made of was not read, so [its section is not settled](draft.md#which-section).
- **Still "not covered"**: the area, and with it the openings in these walls and what they are made of. A kind of work may be covered in part: a need that no item of the list meets stays named (`work.not_measured`).
- **In doubt** also where the job is not all new, where the roof space may be behind a wall, and by [any doubt about an outside wall](questions.md#the-length-round-the-house). A question about a room is none.
- **Known limits.** A line sees only its ring: on known floors a dormer's line was taken on its window's sill, 4 cm out, and a chimney stack was left out, and the list has no word on either (#476). A wall read as inside leaves the ring open; which one it is comes with #479. A wall shared with a neighbour, as in a terrace, is counted as outside wall where it is read so, and as inside wall where it is read so; nothing tells it apart, so each of these lengths says that it may hold one (W1.530), until a person [says which side](#a-wall-shared-with-a-neighbour-w1531) is shared.

## Tests

`tests/test_outside_in_draft.py`: every line the draft had, cell by cell, with the outside walls and without; the lengths against the list; an open ring; the loose ends against the check of the ring; which doubts stand on the lengths.
`tests/test_run.py`, on houses drawn by code (`tests/run_house.py`), the AI's answers saved: the run from a PDF to the draft; a stop at each gate; a changed answer; a refused floor named; every kind of work and floor in the draft or named; the list equal, line by line, to the same steps run by hand; what the first real run found (W1.460), as drawn cases.
`tests/test_run_parts.py`, with no PDF, so CI runs it: every line against a list made by hand; the clock; the ten doubts cut by money; a floor out in the middle; the words of a doubt; what an answer may hold; the status file, and the same draft where it cannot be written; no word or colour of the draft that says two readings agree.

`tests/test_run_job.py`: what the job is. The table of facts and kinds, whole; papers that say nothing, a part or two things; two looks that differ; what a drawing may do; what an answer may hold; and from drawn PDFs, one job of each kind, to its question, its answer and the draft.

**To look at a drawn job**: `uv run --group bim python tests/run_house.py FOLDER` (a new folder outside the repo; half a minute, no AI). It takes two drawn floors through all the gates and names what to look at. Its answers are made up.

## Code map

| File | What |
|---|---|
| `bim/run/run.py` | the order of the steps, what is read already, the stops |
| `bim/run/gates.py` | a question and its answer as files; what an answer may hold |
| `bim/run/job.py` | what the job is: the facts, the kinds, the question in words, what the draft says of it |
| `bim/run/papers.py`, `job_words.json` | which pages speak of the job, and what of them the AI is given |
| `bim/run/ask_job.py`, `prompts/what_is_the_job.v3.md` | the pages' words out of the PDFs; the two blind looks, by [the one version of the AI](model-calls.md#one-version-w1481) that every step asks (`--model` takes a full version only) |
| `bim/run/clock.py` | a person's minutes, by gate and floor; and apart, each start of the run with its begin and end |
| `bim/run/whole.py` | a file written whole or not at all, by a passing file of this start alone |
| `bim/run/worked.py` | [minutes and calls](#minutes-and-calls-w1514) in words, for the draft's first sheet |
| `bim/run/status.py` | the facts of the status file |
| `bim/run/money.py` | which doubt is asked next |
| `bim/run/question.py`, `floor_questions.py` | gate 2: what a question of a floor is, and the list of them ([to add one](run-questions.md#to-add-a-question)) |
| `bim/run/height_on_walls.py` | gate 3: what was said of the height, as the answer to whether the inside walls stop at the ceiling |
| `bim/run/left_pages.py` | the draft: the pages that no floor was read with ([how](draft.md#pages-not-used)) |
| `bim/run/far_off.py` | gate 2: a floor too wide to measure |
| `bim/run/how_high.py` | gate 2: how high the ceiling is, and the doors, asked and taken |
| `bim/run/shared.py`, `bim/joblist/sides.py` | gate 2: which sides join a neighbour's house, asked and taken; the sides, and a length in its two parts |
| `bim/run/by_type.py`, `bim/joblist/wall_types.py` | gates 1 and 2: whether inside walls are priced by type, and the type of each; into the BIM model, and the lines' groups |
| `bim/run/part.py`, `theirs.py` | gates 1 and 2: [only a part is theirs](part-of-a-job.md), asked and taken; what follows from it in the draft |
| `bim/run/how_many.py` | gate 3: how many m2 have no floor, asked and taken |
| `bim/run/large_gap.py` | [a large part is missing](#a-large-part-is-missing-w1519): its sizes, the words of the first sheet and of stop 2 |
| `bim/run/refusals.py` | [not supported](#not-supported): the list, and the two ways to bring a floor back |
| `bim/run/work.py` | the kinds of work: covered, not covered, ruled out |
| `bim/run/on_picture.py` | [the number of a room on the second stop's picture](draft.md#on-the-picture), and the pictures beside the workbook |
| `bim/run/view.py` | [the viewer's file](viewer.md) with its page beside it, and the draft's edition; the command names the page at its end |
| `bim/run/listing.py` | floors to the list, it to the draft, [their part](part-of-a-job.md) cut |
| `proto/w1451/run.py` | the command: `python proto/w1451/run.py FOLDER RUN [--no-answer] [--read-again FLOOR]` |
| `proto/w1451/steps.py`, `pictures.py` | today's scripts of `proto/w1232/` and `proto/w1272/` handed in; the pictures of the gates. Where inside walls are priced by type the second stop has two more: `walls.png`, their numbers, and [`walls as drawn.png`](wall-types.md#a-wall-that-changes-kind-on-its-way), the same in the sheet's own colours |
