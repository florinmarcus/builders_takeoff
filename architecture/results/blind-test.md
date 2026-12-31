# Results: the first blind test, eight new houses nobody had opened (W1.321, 29 Dec 2026)

**Verdict, by the rule fixed before any house was opened: the drawing reader is fitted to the houses we know.** Rooms right: 38% on eight new houses, 68% on five known ones.

> Where am I: [architecture](../ARCHITECTURE.md) → [evals](../design/evals.md#which-jobs-may-we-tune-on) → **this page**. Code tested: `proto/w1232/` with `bim/reader/`, at commit 61a885a4, unchanged throughout.

```mermaid
flowchart LR
    d["eight new houses,<br/>eight architects,<br/>public planning drawings"] --> t["a measurer (AI)<br/>measures every room;<br/>sealed first"]
    d --> r["the drawing reader,<br/>two readings,<br/>code frozen"]
    t --> s["score: name right AND<br/>area within 5%"]
    r --> s
    s --> v{"the rule, fixed before"}
    k["five known houses,<br/>scored the same way"] --> v
    v --> o["overfitted:<br/>29 points below;<br/>8 of 8 under the<br/>known middle house"]
```

## The rule

- Overfitted: 15 points or more below the known houses, and at least 7 of 8 houses under the known middle house (75%).
- Not overfitted: within 10 points, and no house under 50%. Else: not decided.
- One clause said "thinner drawings, not overfitted" if the new plans hold much less detail. It named no number, so the manager ruled that it does not apply: the zeros below come from how a scale is printed.

## The score

A room is right when its name is right and its area, by the reader's own outline, is within 5%. The worse of two readings.

| | Rooms | Found | Named right | Area within 5% | Area within 10% | **Right** | Wrong, silent |
|---|---|---|---|---|---|---|---|
| F-005 | 30 | 26 | 19 | 17 | 20 | 12 | 1 |
| F-007 | 21 | 21 | 19 | 18 | 18 | 16 | 1 |
| F-009 | 36 | 34 | 32 | 27 | 29 | 27 | 1 |
| F-011 | 27 | 26 | 22 | 19 | 19 | 18 | 3 |
| F-012 | 25 | 24 | 23 | 21 | 24 | 21 | 1 |
| **Known** | **139** | 94% | 83% | 73% | 79% | **94 (68%)** | 7 |
| P-003 | 35 | 35 | 27 | 28 | 29 | 23 | 0 |
| P-009 | 10 | 10 | 9 | 5 | 7 | 5 | 1 |
| P-011 | 13 | 11 | 11 | 6 | 10 | 6 | 1 |
| P-012 | 9 | 9 | 9 | 5 | 6 | 5 | 0 |
| P-010, P-014, P-017: stopped, and said so | 25 | 0 | 0 | 0 | 0 | 0 | 0 |
| P-015: read at a wrong scale | 10 | 0 | 0 | 0 | 0 | 0 | 1 |
| **New** | **102** | 64% | 55% | 43% | 51% | **39 (38%)** | 3 |

**The four new houses it could read: 39 of 67 (58%); found 97%, named 84%, within 5% 66%, within 10% 78%.** That is no verdict: the rule asks for six houses, and leaving out the four that failed is a
choice made after the results. The columns between "rooms" and "right" were added after the results too.

## In square metres

Added after the results, to [the way we score now](../design/evals-standard.md#what-we-measure); it changes no verdict. The worse reading; names left out; only rooms that are scored.

| | True m2 | Over | Under | Missed | **Net** | **Gross** |
|---|---|---|---|---|---|---|
| F-005 | 570.2 | 29.4 | 70.9 | 0 | -7% | 18% |
| F-007 | 205.5 | 11.9 | 0 | 0 | +6% | 6% |
| F-009 | 880.3 | 10.7 | 23.8 | 0 | -1% | 4% |
| F-011 | 428.2 | 20.9 | 5.0 | 0 | +4% | 6% |
| F-012 | 423.9 | 3.4 | 4.3 | 18.1 | -5% | 6% |
| **Known, five** | **2,508.1** | 76.3 | 104.0 | 18.1 | **-2%** | **8%** |
| P-003 | 312.0 | 8.4 | 3.5 | 0 | +2% | 4% |
| P-009 | 74.7 | 2.6 | 4.0 | 0 | -2% | 9% |
| P-011 | 221.6 | 1.9 | 5.0 | 32.0 | -16% | 18% |
| P-012 | 88.5 | 8.0 | 1.4 | 0 | +7% | 11% |
| **New, the four read** | **696.8** | 20.8 | 13.8 | 32.0 | **-4%** | **10%** |
| P-010, P-014, P-015, P-017 | 471.1 | 0 | 0 | 471.1 | -100% | 100% |
| **New, all eight** | **1,167.9** | 20.8 | 13.8 | 503.1 | **-42%** | **46%** |

- Where the scale is read, a house's total is close, and its rooms less so: over and under cancel.
- On known houses nearly all the floor that is short stands in another room of ours (98.6 of 104.0 m2): divided wrongly, not lost.
- What is lost on new houses is lost whole: four houses, and two rooms behind one refused wall.

## The causes

| Cause | Rooms | Houses | Who is on it |
|---|---|---|---|
| **The scale.** Every known sheet prints one. Two new ones print several, one prints "1/100": it stops. One took the location plan's 1:1250 for a 1:50 plan and went on, with no question about the scale (`bim/reader/scale.py`) | 35 | 4 new | W1.335 |
| The room's edge in the wrong place at an open line | 15 | 3 known, 2 new | W1.336 |
| Two spaces run together | 11 | 4 known | W1.336 |
| Stair counted as floor | 10 | 3 known, 2 new | W1.326 |
| The print differs from the drawing, and ours fits the drawing: bays, head height, rounding | 15 | 1 known, 4 new | mostly not the reader's fault |
| Name not read, area right | 8 | 3 known | W1.337 |
| A whole home's label taken as a room's name and area: 985 m2 of named floor against 312 | 8 | 1 new | W1.337 |
| A wall refused, and its rooms lost: one for 11 mm of uneven thickness | 3 | 1 known, 1 new | W1.337 |
| Boxing, or a dormer recess, counted as floor | 3 | 2 known | none yet |

One main cause a room, by the scorer from the outlines and the notes, not from a look at each room.

<a id="after-w1337"></a>

## After the names piece (W1.337, 29 Dec 2026): not proven on area; names better on nine known houses

The nine houses that can be read, all known by now: nothing here is a blind result. Main's code of the day against commit 822ca0b, fresh readings for both, two each; the worse one counts. Scored by the
session that ran the blind test, which did not write the code. The rule was fixed before: rooms with an area within 5%. What changed: [room names](../design/bim-reader-job.md#room-names).

| Before > after | Rooms | Area within 5% | Within 10% | Net | Gross | Wrong, silent | Named right | Name and area right |
|---|---|---|---|---|---|---|---|---|
| F-005 | 30 | 17 > 17 | 20 > 20 | -7% > -7% | 18% > 18% | 1 > 1 | 19 > 26 | 12 > 17 |
| F-007 | 21 | 18 > 18 | 18 > 18 | +6% > +6% | 6% > 6% | 1 > 1 | 19 > 21 | 16 > 18 |
| F-009 | 36 | 27 > 27 | 29 > 29 | -1% > -2% | 4% > 4% | 1 > 1 | 32 > 32 | 27 > 27 |
| **F-011** | 27 | 19 > 19 | 19 > 19 | +4% > -2% | **6% > 11%** | 3 > 2 | 22 > 23 | 18 > 19 |
| **F-012** | 25 | 21 > 21 | 24 > 23 | -5% > -4% | 6% > 6% | 1 > 0 | **23 > 21** | **21 > 20** |
| P-003 | 35 | 27 > 27 | 28 > 28 | -1% > -1% | 6% > 6% | 0 > 0 | 27 > 34 | 23 > 27 |
| P-009 | 10 | 5 > 5 | 7 > 7 | -2% > -2% | 9% > 9% | 1 > 1 | 9 > 9 | 5 > 5 |
| P-011 | 13 | 6 > 6 | 10 > 10 | -16% > -16% | 18% > 18% | 1 > 0 | 11 > 11 | 6 > 6 |
| P-012 | 9 | 5 > 5 | 6 > 6 | +7% > +7% | 11% > 11% | 0 > 0 | 9 > 9 | 5 > 5 |
| **All nine** | **206** | **145 > 145** | 161 > 160 | -2% > -3% | 8% > 9% | 9 > 6 | **171 > 186** | **133 > 144** |

- **Scored at 822ca0b; two later commits of code, output identical on all 44.** They keep a home's area ("GIA 91.5 m2") off the room printed above it. None of these sheets prints one. Shown by the author, on the author's own
  44 saved readings, not the scorer's.
  With W1.331 (outside walls) merged in after that: 41 of the 44 hold the same rooms and names, and every floor to within 0.001 m2; the other 3 cannot be built again on main's own code either, as a space the AI had labelled has moved.
- **Verdict, by the rule: not proven.** As many rooms are within 5% as before; no more were expected, as the change is about names.
- **Names: 171 > 186 of 206** (the mark was 185). On the same traces, with only the last build step run by both codes, the areas are identical and names go 168 > 186. So the gain in names is the code's.
- **Worse: the floor that is off, 270.7 > 293.0 m2,** nearly all on F-011. The scorer settled it from the saved runs: the AI's answer about one gap, not this change.
- **Worse: F-012 lost two names** in the worse reading. On the author's own two saved readings of that house, old and new code give the same names. So most likely the traces as well: not proven.
- Questions: 268 > 247. Cost of the 44 readings: $72.4 > $80.7, of which $8.6 is the new names step.

**The same traces and gap answers through both codes** (the scorer, after the verdict, which it does not change; the nine known houses, both readings):

| | Before | After |
|---|---|---|
| Wrong names with no question | 0 | **0** |
| Spaces held at more than their floor because of a print | 20 | **12** |
| Rooms right before and not after, reading 1 / 2 | | **0 / 1**, and the one asks |
| Rooms that become right, reading 1 / 2 | | 12 / 12 |

**The brief's marks, each by itself** ([W1.337](../../requirements/briefs/W1.337.md)):

| Mark | Result |
|---|---|
| a) at least 185 of 206 named right | **met**: 186 |
| b) no wrong name without a question | **met**: 0 |
| c) no room larger than its space without a question | **met, by the letter**: the 12 left are assumed, and the BIM model takes no assumed number without a question. In the author's own readings a few such rooms (under 2 m2 each) keep a sure number, and their question is about the room's edge or its names, not always its area |
| c) no storey's named floor over 5% above its spaces | **met in the author's own 44 readings**: 4.8% at most. The scorer did not report it |
| e) no room right today is lost | **missed**: one room in one reading, and it asks. In the fresh readings F-012 also has one room fewer right by name and area |

- The 8 spaces mended held about 666 m2 of floor that is not there, all on one house. The 12 left are about 9 m2 in all, and are now marked as assumed.

<a id="after-w1346"></a>

## After the uneven wall piece (W1.346, 29 Dec 2026): two rooms back on one house; not scored

Known houses only. Run by the author on saved readings of ten houses, not by the scorer, and no rule for "better" was fixed on these: it is what changes. The rule: [a slightly uneven wall](../design/bim-model.md#a-slightly-uneven-wall).

| Where | The wall as measured | Held now | Do the rooms come back |
|---|---|---|---|
| P-011 first, side wall | 294 to 305 mm | yes, at 299 mm | **yes: Master Bedroom and Family Bathroom**, both readings. No claim on their areas |
| P-011 first, rear wall | 352 to 375 mm | yes, **at 364 mm, and it is drawn 300 mm** | no room needed it |
| P-014, two bay fronts | 335 to 343 mm | yes, at 339 mm | **no: neither bedroom** |
| F-005 first, two places | 184 to 191, 320 to 330 mm | yes, at 188 and 325 mm | one door comes back; two rooms that ran together are likely apart, not proven |

- **One wall is held wrong.** P-011's rear wall has its outer face on the site boundary line, drawn slantwise just outside it. The check refused it before. Now it is held as assumed and asked about (P590).
- **P-014 needs more than this.** The slanted sides of its bays are what stands open: some are refused at 0.53 degrees or have no drawn line found along a face, and the ends of others miss the walls beside them. In one of two readings
  the old code held both fronts already, and the bedrooms were missing there too (P591). It was run on top of W1.335, which reads its scale.
- On the other houses nothing changes: F-007, F-009, F-011, F-012, P-003, P-009, P-012.

<a id="after-w1354"></a>

## After the thin wall piece (W1.354, 29 Dec 2026): one study back; not scored

Known houses only; run by the author on 46 saved readings of ten houses (23 floors, twice), old code against new. The rule: [inside the drawing's own noise](../design/bim-model.md#inside-the-drawings-own-noise).

- **P-009 first**, both readings: the wall beside the stair, measured 49.74 mm, is held as assumed. The space of 9.56 m2 named STUDY and LANDING is now two: **STUDY, 4.24 m2 by our outline**, and LANDING, 5.22 m2.
- **P-009 ground**, one reading of two: a wall of the same thickness is held; HALL goes from 6.57 to 6.51 m2 and becomes assumed.
- Nothing else changes: the other 43 readings are identical, wall for wall and room for room.

## What it cannot show

- **No person has checked the true areas.** They are printed areas, or an AI measurer's.
- Planning drawings hold about a third of the detail of building drawings. A good score here would say that the reader is not fitted to certain houses, not that it reads a firm's drawings as well.
- Doors, windows, walls and money were not scored. All eight houses print some room areas; none prints none.
- The scorer saw the printed areas on the plans while setting the plan boxes, and for the first six houses had read the measurers' reports before the reader ran.
- One more house was left out before the test: its text layer is scrambled, so no name could be read (P530).

## What follows

- The eight are known houses now. After the scale is mended the four are run again, as known.
- **The second blind test is done** (W1.475, 31 Dec 2026), on eight more houses nobody had opened, judged in m2, net and gross, not by this page's rule: **"Not decided"**, by its own rule and by this page's. Gross 18.3% on the new houses, 3.5% on the eight here, run the same way.
  Two of the new ones stopped for want of a scale. [The results](blind-test-2.md); [the brief](../../requirements/briefs/W1.475.md).
