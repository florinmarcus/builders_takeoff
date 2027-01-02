# The BIM model viewer's file: what the run writes, and what turns red (W1.570)

**Purpose:** one file from which the BIM model viewer draws the house as it was read, and a test that stops a change of the BIM model that the viewer does not know of.

> Where am I: [architecture](../ARCHITECTURE.md) → [the run](run.md) → [the draft](draft.md) → **this page**. Code: `bim/viewer/`. The contract, whole: [issue 549, first comment](https://github.com/florinmarcus/builders_takeoff/issues/549#issuecomment-8280349966).

```mermaid
flowchart LR
    m["BIM model,<br/>as held"] --> w["bim/viewer/scene.py"]
    d["the finished draft,<br/>after all answers"] --> w
    w --> f["viewer/house.3.js<br/>in the run's folder"] --> v["the viewer: draws,<br/>works nothing out"]
    c["a developer changes<br/>the BIM model"] --> t{"is each field on the<br/>writer's list?"}
    t -- yes --> ok["green"]
    t -- no --> r["red: put it in the contract,<br/>or write why not, and<br/>tell the product owner"]
```

Principles 1, 2 and 4. Nothing in `bim/bimmodel/`, `bim/joblist/` or `bim/draft/` imports it.

## On disk

The run writes it last, after the workbook (`bim/run/view.py`).

| | |
|---|---|
| Where | `viewer/house.3.js` in the run's folder, one for each draft, never written twice. Beside `draft/` and not in it: each start of the run moves `draft/` aside, and an open page would lose its file |
| What a person opens | `viewer/index.html`: the run copies the page beside its file |
| What a page opens | `viewer/the-house.js`, the newest, put in place whole by a rename, last, when the page is there; two starts at the same moment do not meet (`bim/run/whole.py`). `now.js` takes its place with [#552](https://github.com/florinmarcus/builders_takeoff/issues/552) |
| Its form | JSON inside one call, `house({...})`, as a page opened from a folder may load a script and no data. Every "<" is `\u003c`, so that it may stand inside a page too |
| Edition | one more than the drafts made before and the files there. The draft's first sheet and the file say the same |
| A fault in it | told at the terminal and in the status file, by its kind alone. The draft stands: it is written before |

**It is the firm's**, as the draft is: never in git. It holds the plans and the rooms' names.

## What it holds

Each field and its meaning: `bim/viewer/house.schema.json`. What the page cannot see by itself:

- **Each number of the draft is a line, copied.** The writer adds up nothing. A size of one thing is no quantity; that of a space that is not counted is what a person has to measure.
- **How sure we are of a thing** is worked out from the doubts about that thing, and not from its line. A line of eleven walls is in doubt for one of them, and ten would be shown so for nothing. So on a line of many things a doubt counts for a thing that it names, and for all of them where it names none. A room's lines are its own: every doubt on them is its doubt.
- **A question about a whole floor**, as "no stair was found on this storey", is named by each thing of that floor that it may be about, and makes none of them less sure. A question about the whole job is named by none.
- **A thing's own doubts, and its floor's** (W1.591). On the first real house all 285 things counted were in doubt, so the mark said nothing. So each thing has, beside all its `questions`, its own `doubts`: a question and this thing's own case, in the few words that the draft's line says it with. A question is the floor's and nobody's own where it names none of a kind of thing there, or says the very same of every one that is counted, of three or more (`MANY`, our own judgement). Then it stands once, under `whole` of the question, with the floor, the kind and what it says. Where one of them has a case of its own, as another size, each keeps its line. `sure` stays as the draft has it; `floor_only` is true where the thing would be in no doubt without the questions of its floor, which the writer finds by the draft's own rule.
- **A door has two sizes**, that of the hole and that of the leaf, each by its name. Its line goes by the leaf.
- **Counted** means that a line of the draft has it. An open way and a hole have no line of their own: they are counted where they come off one.
- **Not counted**, with the reason: a stair or a void, a scrap, a space in no room, a room that is not their work, one whose lines all stay as they are ([old work](old-work.md)), and every kind that the draft does not cover, such as windows and outside doors today.
- **Thrown out**: a room the BIM model refused, and what a person said is not there. Other refusals leave only a sentence, so the file says that they are missing ([#546](https://github.com/florinmarcus/builders_takeoff/issues/546)).
- **A height that nobody read is null**, and so is that of a sloping ceiling. A floor's height stands on an outside wall with none of its own.
- **How a floor lies over the one below**: by the corners of their outside walls, as the code that opens a ceiling under a stair does it (`bim/joblist/places.py`).
- **The colour of a room** by whole words of its name (`bim/viewer/use.json`). No number hangs on it.
- **Not worked out yet, and it says so**: the gaps, what changed since the edition before, where a thing was first seen.

### New, or there already

Each metre of a wall has one word (`states.py`, W1.591), and the page one colour for it. It is read from the finished draft's own lines, so the two never say two things of one wall. The first of these that speaks counts:

```mermaid
flowchart LR
    w["a metre of wall"] --> a{"did a person call it<br/>a screen, or standing?"}
    a -- yes --> s["screen,<br/>stands already"]
    a -- no --> b{"is it in the draft's total<br/>of new inside walls?"}
    b -- yes --> n["new"]
    b -- no --> c{"did a person say<br/>that all is new?"}
    c -- yes --> n
    c -- no --> d{"does an old plan<br/>fit on this floor?"}
    d -- yes --> o["new, stands already,<br/>or not clear"]
    d -- no --> k["not known"]
```

- Each part says who says so, as "by the old plan". Where the draft counts a wall as new and the old plan says that it stands, the part is new and says both.
- So the new metres in colour are the draft's own total, floor by floor; the standing and the glazed ones are its lines of each.
- Of an outside wall a person is not asked, so only the old plan or "all is new" tells. Most jobs have neither today.
- **A glass screen that the AI found** is no wall and no thing of the BIM model. It stands in the file as not counted, from end to end as it was read, and is drawn thin in the screen's blue, 1 m high.

## The page

`bim/viewer/page/`, made by the designer: plain files, no build, no server. A person opens `index.html`; it loads its scripts and then `the-house.js`, all from its own folder. How it looks and what it says: [the look](viewer-look.md).

```mermaid
flowchart LR
    h["the-house.js<br/>calls house({...})"] --> d["read.js, the one door:<br/>a newer contract? no file?<br/>every word made safe"] --> p["draw.js: the house"] & u["ui.js, page.js:<br/>the tour, the numbers, the cards"]
    d -- "not ours, or newer" --> no["says so, and<br/>draws nothing"]
```

- **A card is short** (W1.591): a thing's own doubts, one line each, six in sight, the rest behind "And 4 more", and 120 letters a line; then how many questions are about its whole floor. What a person said stands under "By your answer", what is open never does; what makes the thing no less sure stands apart, "To note". A click on a line opens the question in full, with all that it is about and a way back; a click on the last one opens the floor's card, where the floor's questions stand once, each with its first line whole and then what it is about; they stand at the floor's first stop of the walk too. Only a thing with a doubt of its own has the "?"; a floor that is asked about has it on its own label. A thing that is in doubt with its whole floor says so, "In doubt only as its whole floor is", and never "No doubt found".
- **A wall has the colour of its word, part by part**: new, stands already, screen, and one grey for not clear and not known, which its card tells apart. The key names only what is on the picture: no kinds of room where the rooms are hidden, no walls where they are. A house that says nothing of new or old keeps the two browns.
- **What is not counted is one stop a floor** (W1.591), which counts the things and shows each with its size and why. It was one stop a thing: 25 of 37 on the first real house.
- **It works nothing out.** Each number is a line or a size of the file, with the two decimals that the draft's own cells show. Null reads "not known". The one thing that it counts is the rooms of a floor, as a person lays them beside the drawing.
- **Nothing of a file runs.** A room's name comes off a drawing, so it may be anything. `read.js` turns every sign that means something to a browser into plain text, once, in names of fields too; a picture passes only as a PNG inside the file. And the page's own first line lets it run its own files alone and ask the network for nothing (a content policy: it holds from a folder too, tried in Chrome).
- **Tested in a real browser** that Python starts itself, with the page walked through as a person would. Where there is no browser the test is red.
- **The drawing is tested too**: from above, floor by floor, each colour has as much of the picture as its rooms have of the floor; with our colours faded the sheet is under them. In the test a frame is a timer, as none comes under the browser's own clock; and the browser draws with no graphics card.
- **three.js** 0.188.0 (MIT, its licence on top) is one file, `three.js`, with only what the page uses. It is made by a fixed recipe, `tools/three/`, from the npm registry, with the versions and hashes of its lock file; its own hash stands in the test, so nobody changes it by hand. Nothing of the recipe is needed to run or test the viewer. Made anew only when the page uses more of it, or for a newer version.
- **A hole in a floor or a ceiling** has a tick and a label of its own. "Other things" is for a kind that the page does not know.
- **Not tried:** other browsers, Windows, a real phone.

## What turns red

| A change | Test |
|---|---|
| a field of a storey, room, wall, opening, lone door or hole comes or goes | `bim/viewer/fields.py` lists each: where it goes in the file, or "left out, because". One that is not listed is red, and the message says whom to tell |
| the BIM model takes a new kind of thing | red, with the same message |
| the writer puts out a field the contract does not know, or leaves one out | the file of each drawn house is held to the schema |
| a field of the contract goes, or is renamed or changed | the made-up example of the contract (`tests/data/viewer/house.json`) must fit as long as the first number of `contract` is 1. Then that number goes up, the page is mended in the same PR, and the example is made anew. A field more: the second number |
| the file and the draft, or the BIM model, go apart | on houses drawn at random: every line of the draft once, same number, unit, words and state; every thing held once, its outline the BIM model's own to the mm |

**What no test sees:** a field that keeps its name and changes its meaning.

**Built.** The file was written on 27 real jobs (1 Jan 2027, #599); the page was tried on drawn houses alone.

**Code:** `bim/viewer/`, `bim/run/view.py`; the picture of a floor: `proto/w1451/pictures.py`. **Tests:** `tests/test_viewer_fields.py`, `test_viewer_scene.py`, `test_viewer_on_disk.py`, `test_viewer_page.py`.
