# Heights and roofs (the drawing reader, a whole job)

**What this page is for:** levels and heights read off elevations and sections, and roofs.

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → [drawing reader](bim-reader.md) → [a whole job](bim-reader-job.md) → **this page**.

## 5. Heights

**Purpose:** floor levels, storey heights and wall heads for each part, from the elevations and sections. With only
the ground plan and one section, 20 to 28 walls a run took a stand-in height (over 310 m2). With every elevation and
section read, 40 of 61 heights were printed numbers that code confirmed in the page's own text, and none was a
stand-in.

**Built (W1.332): each room's ceiling height, and storey levels, from printed numbers: [heights.md](heights.md).** The rest of this section, wall heads by part and heights measured at the
scale, is designed only.

This shows how one height gets into the BIM model.

```mermaid
flowchart LR
    sheet["an elevation or section drawing<br/>(any scale from step 2 but none)"] --> lf["level finders (code, plug-ins):<br/>level marks L (a number text on a level line),<br/>vertical dimensions V,<br/>long level lines H (ground, floors, eaves, parapet)"]
    lf --> side["code: which side S of the building<br/>this drawing shows, and so which part<br/>each stretch of it lies in front of"]
    side --> pick{"the drawing expert picks by id,<br/>for each part and storey:<br/>floor, wall head, foot"}
    pick -- "a level mark or a dimension" --> pr["the number is the text item's,<br/>parsed by code: dimensioned"]
    pick -- "two level lines, nothing printed" --> sc["code measures between the lines<br/>at the drawing's scale: scaled"]
    pick -- "none here" --> none["missing, with a question"]
    pr --> agree{"code: the same height from<br/>two drawings agrees (10 mm)?"}
    sc --> agree
    agree -- "yes" --> st["StoreyIn (per part): floor_level, height;<br/>WallIn: height, foot_below"]
    agree -- "no" --> q["a question; which value is used,<br/>or none: the table below"]
```

- **Candidates come from code.** A level mark is a text item that parses as a level, tied to its line. A vertical
  dimension is a dimension mark turned upright (it needs the mark finders of step 2). A level line is a long line
  across the building's outline. Each has an id.
- **The AI picks ids.** For each part and storey it names which candidate is the floor, which is the wall head
  (eaves, wall plate or parapet) and, on a lowest storey, which is the wall's foot. It never reads a number out. In
  the prototype the AI read the number and code looked for it in the text; that check passed a small number such as
  0 too easily. Here the number is the text item's own.
- **Basis, decided by what `Basis` means** ([bim model](bim-model.md#part-b-additions-basis-and-questions-built-storeys-built-by-w1207-eaves-and-ridge-designed-not-built)):

  | Case | Basis |
  |---|---|
  | a printed level or dimension: a text item of the page | `dimensioned` |
  | a difference of two printed levels | `calculated` |
  | nothing printed; code measures between two lines the AI picked | `scaled`: it is measured off the drawing at its scale. Where that scale came from another drawing, the drawing's own question (step 2) stands beside it |
  | the drawing has no scale, or no candidate exists for this part and storey | `missing`, with a question |

  The reader never sets `assumed` on a height. A height is printed, worked out, measured by code, or missing.
- **Parts and heights in one pass, not a circle.** Step 4 makes the part candidates from the plans alone. Then, once:
  1. The expert picks for every part candidate.
  2. Where it sees two wall heads over one candidate (a one-storey wing taller than the block beside it, both
     under the same storeys), it answers `split at` with one junction id. The junctions are code's: the corners and
     wall ends of that patch.
  3. Code cuts that patch in two at the junction and numbers the two parts.
  4. The expert picks again for those two parts only. Nothing else is asked again.

  A part is split once at most. A second `split at` on the same part is a question.
- **Heights are differences on one drawing.** A storey height is one level less another on the same drawing, or one
  vertical dimension. Levels from two drawings are never mixed: seen, one elevation printing every level to a
  different datum while its storey heights stayed the same.
- **One datum for the BIM model.** `floor_level` is metres above the job's datum, and the BIM model compares it
  across storeys and parts. The datum is the lowest floor of the part with the most storeys: its `floor_level` is
  0.000, by definition. Every other floor level is built from differences, each read on one drawing:
  - a storey above in the same part: the floor below plus the storey height below;
  - another part's lowest floor: 0.000 plus the step between the two floors, read on one drawing that shows both; a
    drawing that shows the two floors on one line gives a step of 0.

  Where no drawing shows a part's floor together with a floor already tied to the datum, that part's `floor_level`
  is `missing`, with a question. Its storey heights and wall heights are still good, so its walls have areas. Its
  storey is still named in `close_storey(..., with_parts)`: the `floor-levels` check compares only levels that have
  numbers, a missing one waits, so the floor closes and the level carries its question. A printed level is never
  copied into `floor_level` as it stands.
- **When two drawings disagree** (beyond 10 mm) on the same height or step:

  | The two values | Used | And |
  |---|---|---|
  | one printed, one measured by code | the printed one | a question |
  | two printed, on drawings of different revisions | the later revision's | a question |
  | two printed, same revision or none stated | none: `missing` | a question naming both drawings and both values |
  | two measured by code | none: `missing` | a question |

  A third drawing does not out-vote: two printed values that differ are a fault on the drawings, for the estimator.
- **Which part a level belongs to.** Code ties each elevation to a side S of the building by its title words and by
  matching its overall width to the footprint's. A stretch of the elevation then lies in front of known walls, so of
  known parts. A tie is a pick for the AI (the elevation's D id names an S id); no match is a question.
- **A side with no elevation** is listed in the run report. Its heights come from the drawings that do show its
  parts; openings on it have no elevation box (step 6).
- **Never a stand-in.** A part with a missing height has walls with no area. They are listed with their length as
  "not measured: no height".
- **The top storey of a part.** A storey's `height` is floor to floor. A part's top storey has no floor above it,
  so the reader gives its `height` as floor to that part's highest wall head (eaves, wall plate or parapet). A
  parapet wall then stands exactly as high as its storey and passes `wall-taller`. No BIM model rule changes.
- **A top storey with a low wall head** (rooms in the roof behind a knee wall). The BIM model accepts a storey
  height of 2.0 to 6.0 m only (`storey-height`). Where the highest wall head is 1.0 m or more and under 2.0 m above
  the floor, the storey is added with its `height` `missing` and one question, and every wall on it carries its own
  `height`. The walls have areas; the checks against the storey's height wait.
- **A storey with no outside wall.** Where the wall head is less than 1.0 m above the floor (a roof storey), no
  outside wall is offered for that part on that storey.
- **A wall's own height.** Where a wall's head is below its storey's top (eaves below a ceiling in the roof; a
  lower wall beside a parapet), the wall carries its own `height`. It is never above its storey's.
- **A wall under a gable.** The wall up to the eaves is that storey's wall, with its own `height` to the eaves. The
  triangle above is the gable.
- **Gables.** The triangle needs the ridge. The picks may name a ridge level, but the BIM model's eaves and ridge
  are designed and not built
  ([bim model](bim-model.md#part-b-additions-basis-and-questions-built-storeys-built-by-w1207-eaves-and-ridge-designed-not-built)).
  Until then every gable is listed as "not measured: gable" with the length of the wall under it. That includes a
  masonry gable that rises through a roof storey where no other outside wall stands. See question 5 for Florin.
- **Chimney stacks.** A chimney breast on a storey is walls like any other (part name `chimney`). The stack above
  the eaves is not measured; it is listed.
- **A foot below the floor.** A garage door or an outside door can stand a small step below the floor. The wall on a
  lowest storey carries `WallIn.foot_below`, picked the same way and with the same basis rules
  ([bim model](bim-model.md#storeys-and-wall-heights-w1207), built by W1.219).

### Level finders as built (W1.230)

**What it does:** takes one elevation or section, its page, its box and its scale, all given by hand, and gives every
printed level, vertical dimension and long level line on it, each with an id. No AI, no picks, no parts, and nothing
goes into the BIM model yet.

```mermaid
flowchart LR
    pdf["one page, one box,<br/>its scale (by hand)"] --> sheet["level_sheet.py<br/>lines, small filled shapes,<br/>text items, page upright"]
    sheet --> L["marks.py: L<br/>a text that prints a level,<br/>on its line"]
    sheet --> V["dimensions.py: V<br/>a line up the drawing, two ends,<br/>a number beside it"]
    sheet --> H["lines.py: H<br/>a long level line,<br/>no number"]
    L --> ids["levels.py find_levels<br/>ids L1, V1, H1 from the top down"]
    V --> ids
    H --> ids
    L --> diff["levels.py differences<br/>L less L, one drawing only: calculated;<br/>marked where the paper distance disagrees"]
    ids -.-> pick["the expert picks by id<br/>(not built)"]
    diff -.-> pick
    classDef todo stroke-dasharray: 5 5
    class pick todo
```

| Candidate | Found by | Its number |
|---|---|---|
| L, level mark | a text that says it is a level (a sign, or a word such as FFL, SSL, datum, or "Level 2:"), or a bare decimal, on, under or at the end of a level line; or a level's name above a line and a bare whole number under it | the text's own, `dimensioned` |
| V, vertical dimension | a line up the drawing with a tick, arrow head or dot at each end of a part, and a number beside that part. A number printed past a part too small for it counts only where the part measures what it says. A number nearer a mark that runs across is a width | the text's own, `dimensioned` |
| H, level line | a level line at least 0.4 of the box wide; evenly spaced patterns (cladding, brick courses) are left out | none: nothing is printed |

- **A bare whole number is never a level by itself.** Only a level's name above it, on the same line, makes it one.
- **A new marking style** is a new pattern in `numbers.py`, a value in `tolerances.json`, or a finder in the registry
  (`level_finders/__init__.py`). The one-sheet core is not touched.
- **A drawing with no text items** gives H lines only, and says so: `LevelSheet.text_readable` is False. That is a
  drawing code cannot read, not one with no heights printed. A drawing with text and no heights says True.

**Tested on drawings made by code** (`bim/upright_sheet.py`): the Duplex as an elevation and a section in 6 marking
styles, with texts that must not be taken (a width, a U-value, a date, a length on the slope). Every drawn level and
vertical dimension found, none invented, numbers exact. The drawing survey read floor plans only, so the first 4
styles are our guess at common ones; the last 2 are copied in shape from work jobs.

**Tested on real drawings** (2 elevations and 1 section a job; the count is an AI's, from the page pictures alone,
frozen before the first run; it is not a person's count):

| Job | Printed levels: found of counted | Vertical dimensions: found of counted | False |
|---|---|---|---|
| F-007 | 12 of 12 | 48 of 49 | 0 |
| F-008 | 13 of 13 | 90 of 90 | 0 |
| F-009 (elevations are pictures with nothing printed) | none printed | 7 of 7 | 0 |
| F-012 | none printed | 39 of 48 | 0 |
| **Readable pages** | **25 of 25** | **184 of 194** | **0** |
| F-013 (lettering drawn as outlines, no text items) | 0 of 13 | 0 of 36 | 0 |

- The first run found 0 of 25 levels and 173 of 194 dimensions, with 3 false. Two rounds of fixes followed, each with a
  failing drawn case first, so **these pages were tuned on**.
- **8 other drawings of F-007, F-008 and F-012, first run after the last fix, nothing changed since:** 29 of 37
  levels (78%), 103 of 110 dimensions (94%), 0 false. Of the 8 misses, 1 is a level mark with a word before "Level"
  and the other 7 are head-room marks (1.0, 1.5, 2.0 m above a floor) that the AI counted as levels.
- **Not found yet** (parking lot P269, P270): a level mark with a word before "Level"; a small dimension whose number is pulled aside on
  a leader; pages with lettering as outlines
  (P271).

**Against the prototype's heights:** of the 35 heights the AI read in the two W1.206 runs (17 or 18 a run), code finds
the same number printed, to the millimetre, or as a difference of two printed levels, for 14: F-007 2 of 4, F-008 8
of 12, F-009 0 of 6, F-012 4 of 7, F-013 0 of 6. The AI itself called 14 of the 35 scaled, so 14 of its 21 printed ones
are confirmed. The same number on the job's sheets is not proof it is the right wall's height: that is the pick's job, not
built. A difference can match by chance: seen once (a scaled height equal to a difference across two buildings),
not counted.

<a id="roofs"></a>
## 7. Roofs (built, W1.330, prototype step)

**The AI's choice of a roof's sides is never sure by itself.** On six known houses it missed two of its four marks ([the numbers](../results/roofs.md)): lengths by kind held on 3 of 6, and one reading drew a small roof short with no question.
So every slope, area and length that rests on its picks is `assumed`, with one question a roof: "Is this the roof?". It becomes sure only by a person's yes, or by the person's own picks (`offer_roof(..., person=True)`). The checks and the measuring are the same either way.

Two earlier tries stopped too ([28 Dec](../results/night-28-dec.md)). Both failed on lines, not on the idea: a side drawn as several short pieces did not close, and a side had no id. This mends those two.

```mermaid
flowchart TD
    rp["roof plan"] --> j["pieces that run on in one another:<br/>one line, one id (L)"]
    j --> c["even rows of tiles or boards:<br/>set apart, still with ids"]
    se["sections, elevations"] --> v["lines at a roof's angle,<br/>measured (V)"]
    all["every sheet given"] --> pr["pitches in print (P)"]
    c --> ai{{"the AI, by id: the outline;<br/>each slope's sides, their kinds,<br/>and the P or V that shows its pitch"}}
    v --> ai
    pr --> ai
    ai --> k["code: a corner is where two sides<br/>cross; corners that are one point<br/>are knitted"]
    k --> p["code: the pitch, printed first,<br/>then measured, then from the<br/>slope across a hip or valley"]
    p --> b[("BIM model:<br/>add_roof, add_roof_part,<br/>close_roof")]
    b -- "Refused: which rule, where<br/>(3 rounds at most)" --> ai
    b --> q["one question a roof:<br/>is this the roof?<br/>and what else is in doubt"]
    q --> h{{"a person: yes,<br/>or their own picks"}}
    h -- "read again, now sure" --> k
```

| Step | Rule | Code |
|---|---|---|
| **One side, one line** | the longest piece leads; others join when both their ends lie on its line and the gap is no more than a dash. Pieces that meet end to end and hardly turn are one line too: a wavy tile edge. A line in an even row is a tile course, unless another way's line ends on its end: the last course is often the eaves | `roof_lines.py` |
| **What the AI may say** | ids, part kinds and side kinds from [the closed sets](bim-model-roof.md#what-it-holds). `L3+L4` is one side: two pieces that run on, or the two edges of a band, whose middle line counts | `roof_sides.py` |
| **Corners** | where two sides in a row cross as whole lines. A line may run on at most 1.5 m past its end to get there; further, or two sides that run the same way: a side is missing, and it is said which. What a chimney or a dormer hides of the way does not count: a hip runs on under it | `roof_sides.py` |
| **A side with no line** | the AI says `missing`, with its kind. Code closes the shape straight across between the free ends beside it; the part is `assumed`, with the question on the shape. Two in a row are said back, never closed. **A missing side hides nothing else** (W1.341): a roof with one is always closed with a question, and such a close runs no check of the cover or the shared sides; so the reader asks both itself, each apart, and says back what they refuse | `roof_sides.py`, `roof_offer.py` |
| **A part that is not held** | it hides nothing else either (W1.347): the reader asks both checks of the whole roof, each apart, also when a part was refused or has no outline. What such a part does to them is [below](#roof-part-not-held) | `roof_offer.py` (`_gap`, `_alone`) |
| **Where the roof is short** | a gap in the cover, its size and place, is said back to the AI and put into the one question on the shape, for the person, on every roof. A trial on a copy finds it first | `roof_offer.py` (`offer_roof`) |
| **Knitting** | hips and a ridge as drawn seldom cross in exactly one point. Corners of different parts within 0.15 m are one, nearest first; a corner that near another part's side is laid on it. Never two corners of one part, and never onto a line the part itself has: what one part shows apart is apart | `roof_sides.py` |
| **Ridge or top** | one drawn line can be a ridge and then the edge of a flat. Code cuts it where another part has a corner on it; a flat across makes the piece `top`, a slope `ridge` | `roof_offer.py` |
| **Pitch** | printed words first (`dimensioned`), else the line measured on a section or an elevation (`scaled`). An angle needs no scale. Two that differ by over 1 degree: `assumed`, one question with both. Neither: worked out over a hip or a valley ([below](#roof-pitch-over-a-hip)); else `missing`, a question. Never a usual pitch. Each slope's source says which, with the sheet | `pitches.py`, `roof_offer.py` |
| **Slopes that do not meet** | two sure pitches that cannot both be right along a shared hip or valley (over 2 degrees): every slope in such a clash is `assumed`, one question. Code cannot tell which is wrong. A pitch worked out from one of them is as doubtful | `roof_offer.py` |
| **What stays in doubt** | one question on the shape, for the whole roof: "Is this the roof?" for the AI's picks, always, naming the parts to look at first; for a person's picks only where a side is missing or a check fails. Where the slopes do not cover the outline it says so, with size and place, and it names every part that is not held. One on dormers whose own roof is not read, or is refused: such a dormer is `assumed`, and so is the slope it takes area off. Then the pitches. Every total that rests on a doubt says `assumed` or `missing` | `roof_offer.py` |
| **What was left out, listed** | every tile course set aside, by id; every line inside a slope that no part uses (`loose_lines`). `check` shows the loose lines to the AI; the courses are in the pictures of `look` (`plan-courses`) and in what `read` writes. They raise no question of their own | `roof_sides.py`, `proto/w1330/roof.py` |

<a id="roof-pitch-over-a-hip"></a>
**A pitch worked out over a hip or a valley.** Two flat slopes rise the same along the line where they meet, so the line's direction on plan and one pitch give the other
([the sum](bim-model-roof.md#roof-checks)). The eaves need not be at one level for that. What it needs is that the drawn line is where the two slopes truly meet. Code takes that as sure (`calculated`)
only where the line starts at the corner of both slopes' eaves, which also puts both eaves at one level there. Anywhere else the pitch is `assumed`, with a question. Worked out from a guess, it is the same guess, also when the doubt is found later.

<a id="roof-part-not-held"></a>
**A part that is not held, and the checks of the whole roof** (W1.347). One fault is said once, and it hides no other.

```mermaid
flowchart LR
    n["a part the AI named<br/>that is not held"] --> o{"has it an outline?"}
    o -- "yes: the BIM model<br/>refused it" --> c["it counts as if it lay there:<br/>its own gap is not said again"]
    o -- "no, or it is said to be on<br/>a dormer it is not on" --> m["the gap is said once:<br/>all or part of this may be S1"]
    c --> k["cover, and shared sides:<br/>what is still wrong is another fault"]
    m --> k
    k --> ai["said back to the AI"]
    k -- "a gap in the cover" --> q["in the person's question"]
    n -- "which part, and its size" --> q
```

- **The person is told of each part that is not held, once**, after any gap: which part, its area on plan if it has an outline, and that it is not held in the roof. A part the gap may be is named there already. The roof held is short by these parts too, and after
  the third round nobody else would say so. To the AI nothing is added: the refusal is said back at the part. Only where a gap counts a refused part do the AI's words say so. A roof where every part is held has neither.
- **Two slopes that do not agree on a side** (`sides-shared`): a side is not said when it is alone only because the slope across it is not held. A wrong side kind, a wrong pitch or a lost line of that slope is said already, at the slope itself, and "give both the same kind" could send the AI to mend its neighbour instead.
  The side is asked about again once the slope is held. A side between two held slopes is always said; so is one beside a slope left out, unless a part with no outline may be that slope. Code stands in, for that one check, a neighbour that agrees; nothing of it enters the BIM model.
- **A part with no outline may not be the whole gap.** Code cannot tell it from a slope left out beside it, so it says "all or part".
- **A loop of the outline that cannot be made:** slopes that then lie outside the outline are said once, with "this may be a loop of the outline that could not be made".
- **Not seen:** a slope left out where a refused part, with a side picked too far, already lies. It shows once that part is right.

- **Known gaps:** a slope whose only level side is a foot on a flat roof is refused, and asked about (P450). An outline and its slopes that are drawn short alike pass every check: nothing sets the outline beside the walls or another sheet yet, so only the person who is asked can see it (P451).
- **The person's yes is not wired:** `roof.py show` draws the picks on the plan, but nothing yet takes the answer or lets a person pick (P457).
- **A curved roof is not measured as curved.** The AI may give it as a flat (a barrel dormer): it is then held with its area on plan, so its area is short. No question of its own says so: the person asked "Is this the roof?" must look for them (P456).
- **An elevation shows a pitch only end on.** Seen from any other side the same slope looks steeper or is not seen as a line at all. Code cannot tell; the AI picks, and `slopes-meet` and the second sheet check it.
- **No digit of the AI's enters.** Its answer is ids and words; the pictures and the check are in `proto/w1330/` (`roof.py`, `prompts/roof.v2.md`, `score.py`).
- **Not read:** picture pages, a roof drawn on an elevation as a shaded picture (its pitch is then a question), altered houses. Dots shorter than 1 mm with no longer piece among them make no line.
- **What the draft needs next** (not built): the slope area, and the lengths by kind, from `roof_totals`; each carries its basis and its question (P455).

Tests: `tests/test_roof_reader.py`, a hipped house drawn by code: sides in 1, 3, 12 and 17 pieces, a wave, a band, tile courses, lines that stop short, hips that miss each other, a hip under a chimney, a missing side alone and with each slope left out, two in a row, the AI's picks beside a person's, a dormer with and without its own slopes, a thin strip beside a ridge, a ridge that becomes a flat's edge, each wrong pick, each way to a pitch; each slope refused in three ways, alone and with each other slope left out; each slope with no outline; a part on a dormer it is not on; a loop of the outline that cannot be made.
