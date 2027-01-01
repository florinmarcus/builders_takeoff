# The scale of a drawing (the drawing reader, a whole job)

**What this page is for:** which scale a drawing is measured at, how it is proved, and when it is asked about.

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → [drawing reader](bim-reader.md) → [a whole job](bim-reader-job.md) → **this page**.

## 2. The scale of every drawing

**Purpose:** never measure on a drawing whose scale is only what the sheet says. Seen: elevation sheets that state
one scale and are drawn at twice that size.

Built for one drawing in its box (W1.335); three of its marks were missed, (a), (b) and (e): [how, and what is still asked about](#page-scale).

How a drawing's scale is known is one of six words, kept in its row (built: `checked`, `by the bar only`, `given`, `stated`, `none`):

| How known | When | What is measured on it | The drawing's question |
|---|---|---|---|
| `checked` | 3 or more printed dimensions on either axis, or 2 long ones where the sheet prints several scales, or a scale bar in or under the drawing, measured on its marks, agree with a printed or given scale; or none is printed, and the proof is a usual scale. A proof over 2% off every voice is `none`: one question naming both, nothing measured | `scaled` | none |
| `by the bar only` | a scale bar that stands away from the drawing, such as the title block's, agrees; no dimension does (W1.335) | `scaled` | none; the list's first page says so |
| `given` | the scale is in a hand-given drawing list (build steps 1 to 8), or an estimator answered the job's question below | `scaled` | none |
| `stated` | one scale is printed, no dimension or scale bar proves it, and nothing speaks against it; or what does is up to 2% off | `scaled` | none; the list's first page says so |
| `from the plan` | no scale is printed that code can read (lettering drawn as outlines, a picture). The building's overall width on this drawing, in paper mm, against the same width on a plan whose scale is `checked` or `given`. Accepted only when the ratio lands on a standard scale (1:20, 1:25, 1:50, 1:100, 1:200) within 2% | `scaled` | one: "scale taken from the plan's width" |
| `none` | none of the above | nothing: what the drawing would give is `missing` | one |

A `stated` scale is the weak one: it is what failed on the work jobs. A drawing that could be checked and was not is a fault.

- **A job where no plan has a scale** (every plan's lettering drawn as outlines, or picture pages): every drawing
  is `none` and nothing is measured. The job gets one question that an estimator can answer in a minute: "give one
  known dimension on drawing D". With it, that drawing's scale is `given` and the rest follows.
- **Plans at different scales** (a ground plan at 1:50, an upper plan at 1:100) are no trouble: everything after
  this step is in sheet metres.

Before the scale, `bim/reader/floor/find.py` asks whether the page can be read at all; if not, the run stops: [built, and not supported](bim-reader.md#not-supported) (W1.312).

<a id="page-scale"></a>
### A scale is a drawing's, and is proved on its lines (W1.335)

What a sheet prints, and what the settings say, are voices. The drawing's own lines decide. Code: `bim/reader/scale.py` (`printed_scales`: every printed scale, its id, place and
paper) and `bim/reader/job/scale_check.py` (`drawing_scale`, `decide`).

```mermaid
flowchart TD
    v["voices: the scale by the drawing's title,<br/>else every scale on the sheet; the settings"] --> tw{"drawings of two scales<br/>in the box, and nobody<br/>has answered?"}
    tw -- yes --> id
    tw -- no --> ex["the box; where it proves nothing,<br/>the drawing's own extent"]
    ex -. "two scales in the extent" .-> id
    ok1{"do other lengths on the<br/>page, or a bar on its marks,<br/>say that something is off<br/>its printed scale?"}
    q["no scale: one question,<br/>naming both"]
    ex --> d{"3 or more printed dimensions<br/>fit one scale, twice as many<br/>as fit the next? Or 2 long ones<br/>one of several printed scales?"}
    d -- "yes, and a voice agrees,<br/>or nobody says" --> ok["used: checked"]
    d -- "yes, over 1% off<br/>every voice" --> far{"how far off the<br/>one printed scale?"}
    far -- "up to 2%, and no door<br/>or size against it" --> near["used: not checked,<br/>and how far off is said"]
    far -- "up to 10%" --> copy["one question: a better copy,<br/>or go on with it?"]
    far -- "more" --> q
    d -- no --> p{"a pasted picture?"}
    p -- yes --> qp["one question: its scale,<br/>given in the settings"]
    p -- no --> b{"a scale bar, measured<br/>on its drawn marks?"}
    b -- "in the drawing<br/>or just under it" --> ok
    b -- "away from it, one scale<br/>on the sheet" --> ok1
    ok1 -- yes --> far
    ok1 -- "no, by the bar" --> bo["used: by the bar only,<br/>said so"]
    b -- "against the voices" --> far
    b -- "only by its numbers" --> bn{"do they say about<br/>the printed scale?"}
    bn -- "yes: it proves nothing" --> n
    bn -- "no, or none is printed" --> q
    b -- no --> n{"one scale left?"}
    n -- "several" --> id["one question: which id?<br/>scale_id in the settings"]
    n -- "one, and a house's size" --> ok1
    ok1 -- "no, by the print" --> st["used: not checked, said so"]
    n -- "one, no house's size, no person's<br/>doors, or only round furniture" --> q
    q & qp & id & copy --> a["a person answers:<br/>scale or scale_id"]
    a -- "nothing against it,<br/>or only its doors" --> g["used: given,<br/>the doubt beside it"]
    a -- "more against it:<br/>the table below" --> o["asked once more"]
    o -- "scale_sure" --> g2["used: given, with all<br/>that speaks against it"]
```

- **First, where to look** (W1.374): a box that holds drawings of two scales asks, though one of them has more dimensions. A box that proves nothing is looked past, to [the drawing's own extent](reader-walls.md#drawings-extent); all below
  then holds for that.
- **Dimensions** come from the level finders' `dimension_marks`, in paper mm. **How many:** three or more, of two lengths or more, each within 1% of its line (or 0.15 mm), and at least twice as many as fit
  any other scale. One typed-over or rounded number does not count against the rest. All short by one same piece (arrow heads, up to 5 mm) still count.
  A length written "10.5m" counts too, within its rounding, from 2 m on; and a line with an arrow head at both ends is measured between the heads' tips, whatever crosses it, such as a gate's swing;
  where three so measured prove nothing, the lines are measured as they are drawn, as before.
  The level finders do neither (W1.360).
- **A sheet a little off its printed scale is never taken in silence** (W1.480, [ADR 0224](../../decisions/0224-a-sheet-a-little-off-its-scale-is-never-taken-in-silence.md)). Two scales are one within 1%, and the scale the lengths give is kept: 1:98.7 is not
  rounded to 1:100. A length near a usual scale votes for that scale and for its own; the usual one wins where as many fit it.

| How far what is measured lies from the printed scale | The run (W1.502, [ADR 0238](../../decisions/0238-the-printed-scale-is-used-where-it-nearly-fits.md)) |
|---|---|
| up to 1% | the printed scale: `checked`, where the drawing itself proves it |
| over 1%, up to 2% | the printed scale, `stated`, and one sentence on the draft's first page: "the sheet says 1:100, and by what we could measure its written sizes are about 1.3% off that, so areas may be up to about 3% off" |
| over 2%, up to 10% | asks what a builder can answer: is there a better copy of this sheet, or shall we go on with 1:100? No odd scale is named, and the printed one, given once, is enough |
| further off, half or twice | asks, naming both |

- **Measured by any of them**: the drawing's own lengths, its bar, both where they do not agree, or, where nothing in the drawing proves its scale, the rest of the page. The worst counts, and is named.
- **What is a little off never counts for more than what fits exactly** (`_a_little_off`). A floor that proves nothing itself says so. Doors or a house's size against it: it asks; round furniture only where nothing of the drawing's own proves the scale.
- **A scale the sheet does not print is never used unasked** ([ADR 0224](../../decisions/0224-a-sheet-a-little-off-its-scale-is-never-taken-in-silence.md)); a person may give it. Two printed scales may be meant: asked. None printed: "Its written sizes are close to 1:100. What is its scale?".
- **Arrow heads look like a sheet that is off:** 0.6 mm missing on every line of 20 to 36 mm reads as 1:102 for 1:100, and nearly all agree. So with 8 lengths or more the scale is also read from how much longer the longer lengths are drawn (a line fitted through them), which what every line lacks
  alike does not change. Where that is over 1% off a usual scale, the usual one is not called `checked`: the table above applies.
- **Another drawing never gives a floor another scale than the printed one** (the architect, 31 Dec 2026): code cannot tell "the page is off" from "that drawing is off". Where nothing in a drawing measures its scale, the rest of the page speaks by the table above: 3 or more of its lengths that agree, of 2 sizes or more, all together or in one drawing, or a bar on its marks.
  On a page of several printed scales each length is laid beside the one it is nearest, within 10%.
- **Two lengths** are enough only to pick among the scales the sheet prints, where it prints several: each 2 m or more and 20 mm or more of paper, of different lengths, both fitting one printed scale, and no
  length, short ones too, fitting another alone. One never picks. The drawing's own box speaks first. Up to 15 mm outside it a length may be the next drawing's, so there the two must run one each way. It says "by 2 printed dimensions alone" (ADR 0165).
- **A scale bar is measured on its drawn marks** (W1.480), not between the middles of its numbers.

```mermaid
flowchart LR
    n["numbers in a row<br/>from 0"] --> m["drawn marks within 5 mm:<br/>ticks, sides of blocks,<br/>ends of strokes"]
    m --> f{"one mark for each number,<br/>as far along as it says,<br/>and as near as a number<br/>beside its mark?"}
    f -- "yes, one scale" --> s["the bar's own length:<br/>held to 1%"]
    f -- "no, or two scales fit,<br/>as in hatching" --> o["the middles of its numbers:<br/>may stop, never prove"]
```

- **The middles of the numbers may stop the run, never prove a scale** (the architect, [#420](https://github.com/florinmarcus/builders_takeoff/issues/420)). The marks are looked for near the numbers, never at the printed scale.

| The bar | Agrees with the printed scale | Speaks against it | No scale printed |
|---|---|---|---|
| its marks found | `checked` | the table above | used, if a usual scale |
| only the middles of its numbers | used, but `stated`, "not checked" (within 3.5%) | the table above | asks, naming them |

- **A scale bar proves only the drawing it stands in or under** (30 mm). One elsewhere on the sheet is `by the bar only`. It says nothing where the sheet prints several scales, or where the drawing has dimensions.
- **A pasted picture** (pictures over half of the drawing, holding more of its marks than its lines do) may stand at any scale, so neither its sheet's words nor a bar prove it: a question. Its few lines are not the drawing, so they
  say nothing of its size. On a page read whole, as the pixel
  finder's pages are, the one printed scale is used and marked "the drawing is a picture, not checked" (P505).
- **The weak witnesses** only rule out: the longest side 3 to 60 m, a section or elevation at most 20 m high, door leaves 0.6 to 1.0 m. They never pick. They speak against a scale bar too.
- **Round furniture is no door** (W1.480): straight sides run on from both ends of its curve, and no line runs from the curve's middle to one of its ends. It tells no scale. Where the drawing's lengths, or its own bar on its marks, prove the scale, it
  raises no doubt. Where nothing does, the sheet still asks, and says why: "nothing in the drawing proves it".
- **A bare "1:100" on a drawing** is no title: it may be a fall. "Falls 1:50" is one, and so is "1:100FALLS" with no space, a gradient, a slope, a crossfall or a ramp: never offered, never counted
  as one of several scales (W1.350). "Pitched roof plan 1:100" is a title.
- **The paper:** a scale holds for the paper printed with it, each side within 5%. On another page code works out the page's scale; it is used when the drawing's lines or the settings say the same,
  else it is a question. No paper size printed: "paper size not checked", unless a witness proves the scale.
- **The settings** are proved too, and never overrule a printed scale without a witness, but for a pasted picture, or where a person was asked and is sure (`scale_sure`, W1.350). They answer every other question: which of two witnesses is right, what is printed against a bar,
  or the scale where the drawing's size denies what is printed. Such a scale is `given`, and says it is not checked. HOUSE.json's scale is laid beside the reading's by `proto/w1272/house.py`.
- **A person's answer wins** (`scale` or `scale_id`, W1.350) over the doors: it is used, `given`, with their doubt beside it ("but at 1:100 its 7 doors would be half as wide as a door"). Where something
  stronger speaks against it, it is asked about once more, and the question says how to end it: `"scale_sure": true`. Then it is used too, with everything that speaks against it. Dimensions or a bar that agree
  with it make it `checked` or `by the bar only`, as they do a printed scale.

| Against the person's scale | What happens |
|---|---|
| its doors only | used, the doubt beside it |
| a size no house has, on a floor, a roof, a section or an elevation | asked once more |
| the drawing's own dimensions over 10% off it, and no bar of its own for it | asked once more |
| sizes elsewhere on the page over 10% off it | used, the doubt beside it |
| anything measured, up to 10% off it | used, how far off beside it |
| dimensions and a bar that disagree, one of them for it | used, the disagreement beside it |
| a bar away from the drawing, on a sheet of several scales | used, the doubt beside it: such a bar is no proof, and may be another drawing's |
| a lone scale bar that the drawing's size or doors deny, and nothing doubts the person's | used, with why the bar is denied beside it |
| any other scale bar only | used where the sheet prints the person's scale, or prints none and the bar stands away from the drawing; else asked once more |
| the printed scale only | asked once more, but used where the drawing denies the printed one and nothing doubts the person's |

- **Where a person sees it:** what is not `checked` stands after "; " in `scale_how`; `proto/w1272/house.py` puts it on the first page of the list and of the draft, storey by storey.
- **A page read whole** (no box) has no size to check, as its frame and title block are in it: only its doors speak, and a scale used says so (P505). `candidates_of` measures nothing on a page whose scale
  nobody proved.
- **Who calls it:** `bim/reader/floor/find.py` and `proto/w1330/roof.py` with the plan's box; `proto/w1228/measure.py`, `proto/w1232/doors.py` (a second sheet) and the first reader (`proved`) on the whole page.
- **Slow** on sheets thick with hatch: up to a minute and a half, in the door finder, which the weak check runs at three scales (P502).

**Result, 29 Dec 2026** (the brief allows one mend, and the work stopped after it; the manager then allowed mend 2, for the wrong scale only; Florin decides the merge), 255 drawings of 14 jobs, all known now, so it proves nothing on a new house. Scales measured by fresh sub-agents and sealed before the code ran. "Right": within 1.5%.

| Mark | Needed | First try | After mend 1 | After mend 2 |
|---|---|---|---|---|
| (a) floor plans right | 95% | 54 of 59 | 56 of 59, 94.9% | 56 of 59, 94.9%: **missed** |
| (b) sections and elevations right | 85% | 121 of 145 | 123 of 145, 84.8% | 115 of 145, 79.3%: **missed** |
| (c) a wrong scale used | 0 | 11 | 1 | 0: met |
| (d) the 34 firm floor plans keep their scale | all | | 34 | 34: met |
| (e) at most one question a sheet | all | | all | **missed** on 1 of the 16 sheets that ask: two (P504) |

Every drawing not right is asked about. Mend 2 (pasted pictures; a bar proves only its own drawing) took the last wrong scale away, and asks about 8 elevations of one job that were right by luck: they are pasted
pictures too. How the 213 scales used are known: 104 checked, 63 by the bar only, 46 not checked. What is still asked about: P500, P501, P503.
