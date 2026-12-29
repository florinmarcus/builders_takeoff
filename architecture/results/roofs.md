# Results: a roof's slopes read by line id (W1.330, 29 Dec 2026): two of four marks missed

**Nobody has to read this page.** It keeps what was found, as measured; no rule lives only here. The design: [the reader, roofs](../design/bim-reader-job.md#roofs), [roofs in the BIM model](../design/bim-model-roof.md).
What is open: the [parking lot](../../requirements/parking-lot.md), P354, P355, P450 to P457 and P600.

**In short, and it holds for all below:**

- **Marks b) and c) were missed.** The step is held as a prototype.
- **The prompt and the scorer were mended after the seals were opened**, on the same six houses.
- **Nothing is proven on a new house.**
- **The scorer's "0 silent" does not mean mark b) held.** It comes only from every roof being asked about.
- **Taking a person's yes is not built** (P457): till then every roof the AI picked stays `assumed`.

**Known houses only.** Six roofs the reader was built on. The mend and the second prompt were written after the first round was scored on the same six. So this proves nothing on a new house.
The truth is an AI's measure by hand, sealed with its hash before the code ran; no person has checked it.

```mermaid
flowchart LR
    t["6 roofs by hand,<br/>sealed"] --> r1["round 1: two readings<br/>area 4 of 6, lengths 2 of 6"] --> m["one mend, allowed<br/>by the brief"] --> r2["round 2: two fresh readings<br/>area 5 of 6, lengths 3 of 6,<br/>3 small slopes silent"] --> s["the AI's picks are a guess<br/>until a person says yes,<br/>or picks the sides"]
```

**Before the build:** on 6 of 6 roof plans every side is there as a drawn line once pieces are joined (543 to 7036 drawn pieces are 141 to 393 lines in round 2). In use, a few short ends still had no id: the readers of F-005 and F-008 say so.

## The marks

A house counts only when both its readings hold.

| Mark | Needed | Round 1 | Round 2, after the mend |
|---|---|---|---|
| a) true slope area within 10% | 5 of 6 | 4 of 6: missed | **5 of 6: holds** |
| b) slopes over 10% out, or pitch over 2 degrees out, with no question | 0 | 0 | **3, in one reading of F-007: missed** |
| c) ridge, hip, valley, eaves and verge each within 10% | 4 of 6 | 2 of 6: missed | **3 of 6: missed** |
| d) questions beside the pitch | 2 a roof at most | 1 at most | **1 at most: holds** |

## Round 2, house by house

"a / b" is the first and the second reading. Area is off the truth, in per cent.

| House | Area off | Lengths | Silent | Questions: shape / pitch | Why a mark is missed |
|---|---|---|---|---|---|
| F-005 | 0 / 0 | hold / miss | 0 / 0 | 1, 0 / 0, 0 | one reading calls 2.2 m of a slope's end against a flat a verge; the truth has no verge |
| F-007 | 0 / -1 | hold / hold | 0 / **3** | 0, 0 / 0, 0 | one reading drew a bay's roof too short, outline and slopes alike: 18%, 30% and 30% of three slopes, 0.4 m2 of 186 in all |
| F-008 | 0 / 0 | miss / miss | 0 / 0 | 1, 0 / 0, 0 | verge 12% over: 2.6 m is "other" in the truth |
| F-009 | none / none | miss / miss | 0 / 0 | 0, 0 / 1, 1 | the garage roof's pitch is on a shaded picture only, so there is no total. The main roof's four slopes are within 1% |
| F-011 | 0 / 0 | hold / hold | 0 / 0 | 0, 0 / 1, 1 | the pitch question is a false alarm, over a hip 0.2 m long on plan |
| F-012 | 0 / 0 | hold / hold | 0 / 0 | 1, 1 / 0, 0 | holds; a slope of 0.5 m2 is refused, and asked about ([P450](../../requirements/parking-lot.md)) |

- **Every pitch that was read is within 1 degree of the truth**, in both rounds, where no question stood on it.
- **The two causes of the earlier stops are mended on these six:** in round 2 every outline and all but one slope closed (P354), and the pitch was read off a section or an elevation on F-005, F-008 and F-009's main roof (P355).
- **What the mend changed:** a hip runs on under a chimney; two corners drawn 0.12 m apart stay two; one line can be a ridge and then a flat's edge; the AI can say "missing"; the prompt's words for eaves, verge and other are now the hand measure's.
  The last one is a change of words to fit how the truth was measured. It moved the lengths, not the areas.

## What went wrong in the work

- **A wrong page.** F-009's first readings were given a site plan as its elevations. The two readers mended their pitches with the right page, before any seal was opened.
- **The scorer was mended after the seals were open:** it read the truth's scale as a number, and it paired a dormer's slope with the main slope under it. The marks stayed. Before the second mend it showed four false misses a reading on F-012. Both rounds above are scored with the mended one.
- **Small slips on what an agent may see.** One hand measurer printed stray lines of the design pages in a wide text search; one reader's wildcard opened two other houses' answers without showing them; one printed two other houses' lists of printed pitches;
  others listed file names. None saw a sealed file or another reading of its own house.

## What it means

The rule was fixed before: a mark missed after one mend, and the roof is drawn round by a person. The manager then settled what the code does with the AI's picks: all that rests on them is `assumed`,
with one question a roof, "Is this the roof?", until a person says yes or picks the sides. The BIM model's checks, slope areas and lengths are the same for a person's picks.

**Played again with that rule** (the twelve saved answers of round 2, no new reading): no number moved at all. Only how sure it is changed: no roof is `calculated` any more, before it was so in 4 readings of 12.
There is one question a roof beside the pitch. **Marks b) and c) stay missed.** The scorer now counts 0 silent slopes, but only because every roof is asked about: the reading finds a short roof no better than before.

**Played again after a mend in the code** (W1.341, the same twelve answers): a side marked `missing` no longer keeps the checks of the whole roof from running. No held number, basis or question moved in 12 of 12, and nothing new is said back.
It shows the mend breaks nothing here, not that it helps: 2 of the 12 have a side marked `missing` (F-005 and F-008, one reading each, on flats), and neither has a slope left out. That is proven on drawn roofs only.
F-012 took a way that was still open then, in both readings: a part is refused, and the rest of the roof was not checked. W1.347 mends that in the code, proven on drawn roofs.
