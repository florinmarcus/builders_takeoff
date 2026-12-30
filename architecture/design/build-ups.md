# What a floor is made of: its build-up, off the job's own words (W1.333)

**Purpose:** a floor's layers, as the job's sheets and documents print them, tied to the floor they are of. "42 m2 of floor" is no use to an estimator without its layers.
**Built: floors.** Walls and ceilings are designed to go the same way, and are not built.

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → **this page**. Code: `bim/reader/job/floor_notes.py`, `note_sheet.py`, `build_up_offer.py`;
> `bim/bimmodel/build_up_rules.py`, `build_up_add.py` (the checks in order); the step: `proto/w1232/build_ups.py`. Where the adds land: [bim model](bim-model.md). Why: [ADR 0148](../../decisions/0148-a-floors-layers-are-printed-words.md).

```mermaid
flowchart TD
    f[("the job's sheets<br/>and documents")] --> n["code: printed notes that name<br/>two materials, or two sizes in mm,<br/>cut into pieces with ids;<br/>the rest are counted"]
    n --> a1{"the AI, words only:<br/>each piece, by id: a heading,<br/>starts a layer, goes on, other"}
    a1 --> b["code: one build-up under<br/>each heading"]
    b --> a2{"the AI, with pictures, by id:<br/>a floor? which storeys? the whole<br/>or a part? named by which line?"}
    a2 -- "not a floor" --> x["listed in the run, not held"]
    a2 -- "a floor" --> c["code: copies the words and the sizes;<br/>a heading that names another<br/>storey is a doubt; a size away from<br/>its material, or a label printed<br/>apart, is asked about, not held"]
    c --> g["code: the notes of one storey<br/>against each other"]
    g --> q["at most ONE question<br/>a storey's floor"]
    q --> v{"add_build_up"} --> m[("BIM model")]
```

[Principles](../ARCHITECTURE.md#principles) 1, 3, 4, 5 and 7. No NRM section is named here: it follows from the material, later.

## Interface

| Object | Fields | Notes |
|---|---|---|
| `BuildUpIn` (id `B1` ...) | `storeys`: one or more; `part`: the printed words that name a part of the floor, or none for the whole; `layers`, in the printed order; `source`; `question` | one printed note may be the floor of two storeys |
| `Layer` | `words`: as printed; `thickness`: a `Value` in metres, or none | none: the words print no one thickness. That is no question: the words are there to read |

## Rules

| Id | Refuses |
|---|---|
| `bad-build-up` | no storey, one named twice; no layer; a layer or a part with no words |
| `layer-printed` | a thickness that is not `dimensioned`, or whose millimetres do not stand in the layer's own words |
| `part-unplaced` | a part with no question: nobody has said which rooms it is |
| `build-up-twice` | a second build-up of the whole floor of a storey, unless both carry one and the same question |

Also `source-missing`, `storey-unknown`, `basis-unanswered`, as on every add. A closed storey takes build-ups: they move no wall.

## How the reader works

1. **Notes** (`floor_notes.notes`). Lines of one size, one under the other, with no more than a line's gap, are one paragraph; paragraphs in one column, a blank line between them, are one note. So a
   section of a typed specification is one note, and a line in larger letters starts the next. The AI is asked about it when it names two materials or more of
   `floor_words.json` (plain materials, never a maker's name), or prints two sizes in mm. So the word list helps to offer a note and never rules one out as a floor: the notes not asked about are
   counted in the run (`not_asked`): those with one known material, and those with one size and no known material. The same page met twice in the files is read once.
2. **Pieces.** A line is cut before a size in mm, after a full stop and at "+" and ";", and before a joining word (on, with, and) that has a
   different material on each side, since one line may print two layers. Too many cuts do no harm: the AI joins them.
3. **First look, words only.** The AI says what each piece is, and whether the note speaks of a floor.
4. **Second look, with pictures**, for those that may be a floor: the page, and the note's own surroundings, the note in red with its id. "Cannot tell" is allowed at each step.
   It also names, by id, the labels that may print one more layer of the same floor apart from its list (a void, a suspended ceiling). They are **asked about and not held**.
5. **A thickness** (`floor_notes.thickness`) is the one plain size in mm in the layer's words, **where it stands beside a material word**: only words that describe it, six at
   most, between the two, and no comma and no word such as "on", "with" or "of". Any other size (a lap, a bearing, a depth laid at a time) is asked about, and the layer is held without a thickness. Not a size such as 50 x 100; not one of two, nor a range; not a spacing, a width, a lap or a pipe.
6. **Two notes for one floor** (`build_up_offer.holds`). One holds the other when each layer of the other has its match, in the same order or the reverse: a material in common, and no size the first does not
   print. Then the fuller one is held, and its source names the other. Else both are held, under a question that names both sheets.

7. **A part is never folded into another part**: carpeted rooms and tiled rooms each keep their own, however alike.
8. **One layer is no build-up.** It is not held. Where a floor has nothing else, its question names it.
9. **Structure only is not the whole floor.** A note that names only joists, a deck, a slab, a void and the like is held under a question: what lies on it?

**One question a storey's floor, at most.** It says all that is open there: nothing printed; notes that differ; which rooms a part is; a floor note the AI could not tie; a size away from its material; a label printed apart; structure only. Nothing printed is never filled in.

**Known limits.** Notes that are pictures, or typed up the sheet, are not read. A maker's name with no material word beside it is not found. Two notes that say the same in other words are asked about. Which rooms
a part covers is not read from the plans (P480). Walls and ceilings: P481.

## Results (W1.333, known houses only: F-005, F-007, F-009, F-011, F-012)

Against a list made by eye and sealed first: 17 floors with a printed build-up, 124 layers. F-009 prints none: three questions, nothing held. The last two readings gave the same marks.

| Mark | First try | After the first mend | After the second mend (as built) | |
|---|---|---|---|---|
| a) right floor, every printed layer held, at least 85% of the floors | 7 of 17 | 16 of 17 | **10 of 17**; 15 when a layer asked about counts too. By layer: 113 of 124 held, 6 asked about, 5 neither | **missed** |
| b) wrong thicknesses held: 0 | not counted | 3 | 0 | holds |
| b) things held as a floor layer that are none: 0 | not counted | at least 3 and 4 | 1 (a floor's edge insulation) | **missed** |
| c) wrong floor with no question: 0 | - | 0 | 0 | holds |
| d) at most one question a floor | - | holds | holds, but one can run to some 2,800 letters | holds |

One layer worded in another way on a second sheet counts as neither here; the first two columns count it as held.

**Not proven, and stopped.** What fooled us, and what a next try must know:

- The mends were made looking at these same houses, and `floor_words.json` was written after reading them. No number here says anything of a fresh house.
- 249 of the jobs' files were left out by their names. A floor note in one of them is missed by the code and by the list made by eye alike.
- What is held as a layer rests on the AI's word for each piece, and code has no check on it (P482).

## Tests

`tests/test_build_ups.py`: each rule and its must-refuse case; notes, pieces and sizes in made-up words; a drawn page from its lines to the BIM model.
