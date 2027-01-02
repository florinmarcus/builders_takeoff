# Two sheets that disagree

> Where am I: [architecture](../ARCHITECTURE.md) → [discovery](discovery.md) → [notes that point to another sheet](sheet-pointers.md) → **this page**. **Designed, not built.** Ticket [#642](https://github.com/florinmarcus/builders_takeoff/issues/642). Why: [ADR 0280](../../decisions/0280-a-note-that-points-to-another-sheet-is-followed-to-its-end.md).

**Purpose.** The plan says 2.4 m, the section says 2.7 m. Nobody would toss a coin, and nobody would always trust the section. A good estimator finds out: is it the same thing, which one is newer, which was drawn to say this, does one of them not fit? The tool does the same, says what it found, and asks only what the drawings cannot tell.

```mermaid
flowchart TD
    c["two statements on<br/>one thing of the building"] --> same{"1. the same thing,<br/>measured the same way?"}
    same -- "no: only alike" --> both["both stand, each<br/>for its own thing"]
    same -- "one of them<br/>says nothing" --> one["the one that speaks"]
    same -- "yes, and they agree" --> ok["known twice:<br/>more sure"]
    same -- "yes, and they differ" --> fit{"2. can both be?<br/>each is offered to<br/>the BIM model"}
    fit -- "one is refused" --> a["the other, with<br/>the reason"]
    fit -- "both fit" --> w["3. witnesses:<br/>what speaks for each?"]
    w --> d{"4. do they settle it?"}
    d -- "a proof, or two<br/>against none" --> a
    d -- "no, or they<br/>pull both ways" --> q["5. asked once, both<br/>drawings side by side,<br/>with what each choice changes"]
```

## A statement

What a sheet says of one thing. The readers give them; this page only compares.

| Field | Example |
|---|---|
| the thing, by its anchor | the ceiling of a room; a wall from here to there; the floor under a stair |
| the subject | height, type, size, how far it runs |
| what exactly it measures | floor finish to ceiling; slab to slab; the leaf; the hole; a closed list |
| the value, and how exact it can be | 2.40 m, as printed; or 2.37 m, scaled, within 20 mm |
| how it is known | printed; scaled; in a table; by a general note |
| the sheet, its place, and the way it came | from the [register](sheet-pointers.md#the-register) |

## 1. Is it the same thing?

Most "disagreements" are none. Code looks, in this order:

- **The same place?** The anchor is the same wall, room or door on the same floor of the same building, and both new or both old.
- **The same measure?** A door's leaf and its hole differ by the frame. Floor finish to ceiling and slab to slab differ by the floor and the ceiling. Where the step between them is printed, one is turned into the other and they are compared. Where it is not, they are not the same thing.
- **Does one say nothing?** A plan cuts a stair at the break line, and shows nothing behind it. **Not shown is not "ends here".** A line that stops at a break line, at a match line or at the edge of a drawing makes no statement about what lies beyond it. Then there is no disagreement: the sheet that shows it, tells it.
- **Are they equal within what each can be exact?** Then they agree, and the thing is known twice.

Where code cannot tell which measure a printed number is, the AI picks it from the closed list, by the number's id, in two looks that do not see each other. They differ: "not told".

## 2. Can both be?

Each value is offered in turn to a copy of the BIM model. Its validator refuses what cannot stand, as it does for every other thing ([bim-model.md](bim-model.md)): a door higher than its wall, a ceiling above the floor over it, a wall thicker than the gap between two rooms, a stair whose steps do not add up to the height of the storey. One refused and one not: that is a **proof** only where all else that the refusal stands on is sure: printed, or said by a person, and itself in no doubt and in no dispute. The refusal's words are then the reason.

Where it stands on something unsure, **that may be the wrong one**: a storey read as 2.4 m refuses a wall of 2.7 m, and it is the storey that is misread. Then it is no proof and no witness: it is asked, and the value that the refusal rests on is shown beside the two. Both refused: the same.

No new rule of what a building can be stands here. A rule that is missing goes into the validator, and everybody has it.

## 3. Witnesses

Each is one small function in one list: it gets the two statements and the register, and says "for the first", "for the second" or nothing, with its words and the sheet it stands on. It never sees what the others say.

| Witness | Speaks for | Weight |
|---|---|---|
| **The papers say which holds**: "superseded by", "as amended, rev D", "the structural engineer's drawing governs" | the one they name | proof |
| **An older issue of the same sheet** | the newer one | proof |
| **The note sends us there for this subject**: "for heights see 210" | the sheet it names | witness |
| **Made for it**: a stair drawing for a stair, a schedule for a door, a key for a wall type, a section for a height | that sheet | witness |
| **For this very thing**, against a general note or "typical" | the particular one | witness |
| **Printed**, against scaled off | the printed one | witness |
| **Larger scale** of the same thing | the larger | witness |
| **A third sheet** says one of the two; a copy of one of them is no third | the one it says | witness |
| **Our own measuring** on a drawing at a proved scale comes out at one of them, and not at the other | that one | witness |
| **The neighbours**: a sum of printed lengths, the same height in the rooms round it | the one that closes | witness |
| **A later date**, on two different sheets | the later | told, never counted: a new date does not mean that this was looked at |
| **For building**, against for planning or comment | for building | witness |

- **Two that stand on one fact are one.** The larger scale of a stair drawing and "made for it" are both there because it is the stair drawing. Witnesses are put in families, one voice a family: what the sheet **is**, what the **papers say**, what **other sheets** say, what we **measured**.
- **No sum of points.** Nobody could say where the points come from. How often each witness was right is counted on real jobs, and stands in the [rules register](rules-register.md). One that is right less than nine times in ten becomes "told, never counted".

## 4. When it is settled

| What speaks | Result | The line says |
|---|---|---|
| a proof for one, none against | settled | the value, and the reason |
| witnesses of two families or more for one, none for the other | settled, and listed for a look | the value, the other value, both reasons |
| one family only | asked; the draft has that one's value till then, in doubt | both |
| both have witnesses, or a proof on each side | asked; the draft keeps the number it had, in doubt | both, and why it cannot be told |

"Two families" is a guess to begin with, marked so, and the count decides it before it is built.

**One cause, one question.** The same two sheets with the same two values in twelve rooms is one disagreement. Where two sheets differ on many things at once, the cause is a sheet, not a number: "sheet 210 looks older than the plans: is it the right issue?" That is asked first, and may settle all.

## 5. What the person sees

Both pieces of drawing side by side, the two values marked, what spoke for each in a line, and what hangs on it: "the walls of six rooms: 31.2 m2 more with 2.7 m". The dearest first.

| The person says | For this | For all the rest |
|---|---|---|
| the first, or the second | it holds, "said by you" | the other rooms with the same pair of sheets and values go with it; each says so |
| "neither: it is 2.55" | that, "said by you" | as above |
| "they are two different things" | both stand, each for its own | the pair is not asked again |
| "this sheet is out of date" | the sheet gives no value any more | every statement of that sheet is looked at anew; what falls away is told |
| "I don't know", or nothing | as in the table above, in doubt | nothing is lost |

The draft has a sheet "Where your drawings disagree": each one, what was used, why, and what the other would change. Settled ones stand on it as well: **nothing is settled out of sight**, and any can be turned round.

## An example, drawn, with invented values

A plan shows a store under a stair and stops at the break line. A section through the stair shows a stud wall across, further back.

1. The plan makes no statement beyond the break line. So nobody is contradicted: the section tells how far the store runs.
2. The section has to be laid on the plan. Its cut line on the plan gives the direction; the step numbers, printed on both, give the place. Two step numbers that agree are needed; else it is asked.
3. From the last of them to the stud wall is measured on the section, at its own proved scale.
4. The store gets its length by the section, and the line says so: "the plan stops at the break line; the section shows the wall".

Had the plan drawn a wall at the break line, it would be a true disagreement: "made for it" and "larger scale" speak for the section, but they are one family, so it is asked.

## Who does what

| Code | The AI, by id | The person |
|---|---|---|
| compares, turns one measure into another, tries each in the BIM model, calls the witnesses, groups, sums what hangs on it | which measure a printed number is; which words on a sheet speak of which sheet holds. **It never says which of two is right** | what the drawings do not tell |

The code: `bim/reader/pointers/` gives the statements; a module of its own, `bim/reader/agree/`, compares them: `same.py`, `fits.py`, one list of witnesses with a file each, `settle.py`. To add a witness is one file and one line.

## How it is proved

- **A count first**, on the open jobs: how often two sheets of one job disagree on something we measure, on what, how many m or m2 hang on it, how many were only alike, and what would have settled each. It sets the order of the witnesses, and says whether "two families" is right.
- **The truth** of each found: by a person who sees both sheets, without knowing what the tool says.
- **Marks**, fixed before the code: settled wrongly, not one by a proof, and no more than one in twenty by witnesses; the share that is asked, told; only alike and called a disagreement, told. Gross of the quantities that hang on it, before and after, by house.
- **Drawn cases**: every row of every table on this page; a storey height misread, that refuses the right wall; twelve rooms with one cause; a copy that plays the third sheet; the same answer in any order of sheets and witnesses.
- Jobs of more than one architect, and the rates told for known and fresh jobs apart.

## Limits we know

- Two sheets that both have it wrong agree. Nothing here sees that.
- A scanned sheet makes no statement.
- What a specification says is not read, unless a drawing prints it.
