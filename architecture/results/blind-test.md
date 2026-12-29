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

## What it cannot show

- **No person has checked the true areas.** They are printed areas, or an AI measurer's.
- Planning drawings hold about a third of the detail of building drawings. A good score here would say that the reader is not fitted to certain houses, not that it reads a firm's drawings as well.
- Doors, windows, walls and money were not scored. All eight houses print some room areas; none prints none.
- The scorer saw the printed areas on the plans while setting the plan boxes, and for the first six houses had read the measurers' reports before the reader ran.
- One more house was left out before the test: its text layer is scrambled, so no name could be read (P530).

## What follows

- The eight are known houses now. After the scale is mended the four are run again, as known.
- **A second blind test, on eight houses nobody has opened,** by the same rule, once W1.335 to W1.337 are in. Before it: a number for "much thinner", and what is true where a print stops at 1.5 m head
  height or is rounded to whole metres.
