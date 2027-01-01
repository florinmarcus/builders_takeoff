# Our jobs, and how right we are on each kind (W1.542)

**Purpose:** one page that says how many jobs we have, how many of them we may use, how many drawings they hold, and how right the tool was on each
kind of job. Ids, kinds and counts only: no name, no address, no quantity of a firm.

> Where am I: [architecture](../ARCHITECTURE.md) → [evals](../design/evals.md#which-jobs-may-we-tune-on) → **this page**. Kept by the product owner, after every
> scored run. Which job is shut is ruled by `SHUT` in `evals/keep.py`, not here.

```mermaid
flowchart LR
    all["62 jobs"] --> may["37 we may open"]
    all --> shut["18 locked<br/>for a test"]
    all --> none["7 never used"]
    may --> run["25 run, and can<br/>be played again"]
    may --> wait["12 not in that set"]
```

Counted on 1 Jan 2027.

## How many jobs

| From | All | May be opened | Locked for a test | Never used |
|---|---|---|---|---|
| First firm, whole buildings (F) | 11 | 8 | 3 | 0 |
| Second firm, dry lining (B) | 4 | 2 | 2 | 0 |
| Public, first batch (P-001 to P-029) | 27 | 17 | 3 | 7 |
| Public, second batch (P-030 to P-049) | 20 | 10 | 10 | 0 |
| **All** | **62** | **37** | **18** | **7** |

- Nothing is stored under P-016 and P-018. The seven never used are P-002, P-004 to P-008 and P-013: stored, and nobody here knows why they were left.
- **Two blind tests so far**, eight new houses each: [the first](blind-test.md), [the second](blind-test-2.md). A house is blind once; then it is known.
- **The 25 that can be played again:** P-003, P-009 to P-012, P-014, P-015, P-017, P-019 to P-026; F-005, F-007, F-009, F-011, F-012; P-030, P-036, P-039, P-040.
- **Measured and waiting for their first run:** P-031, P-032, P-034, P-038, P-046, P-049.

## By kind of job

| Kind | May be opened | Locked | Run, and can be played again |
|---|---|---|---|
| New house | 22: F-005, F-007, F-009, F-011, F-012, P-001, and the 16 P houses up to P-026 in the list above | 3: P-027 to P-029 | 21 |
| Refurbishment or conversion | 5: P-031, P-032, P-036, P-040, B-002 | 5 | 2 |
| Extension | 4: P-030, P-034, P-038, and F-002, whose outside walls are an extension's | 2 | 1 |
| Fit-out | 2: P-039, P-049 | 3 | 1 |
| Flats | 3: F-008 (with a workshop), P-046, B-004 (with offices) | 2 | 0 |
| Kind not on our pages | 1: F-013 | 3: F-003, F-006, F-010 | 0 |
| **All** | **37** | **18** | **25** |

B-002 is a refurbishment and a fit-out, and stands once. Whoever stored the first P batch left no list of kinds; our own pages call them new houses.

## How many drawings

Pages and files are not the same thing, so they are never added up.

| From | What was counted | Count |
|---|---|---|
| F, the eight we may open | drawing pages, copies left out ([survey](../design/drawing-survey.md)) | 436: F-002 5, F-005 219, F-007 7, F-008 38, F-009 8, F-011 82, F-012 14, F-013 63 |
| F, the three locked | not counted, locked | not known |
| B, all four | drawing pages, older revisions too ([split](../design/second-firm-split.md)) | 2,305: B-001 19, B-002 12, B-003 334, B-004 1,940 |
| P, first batch | PDF files, forms and statements too | 318: 220 may be opened, 28 locked, 70 never used |
| P, second batch | PDF files, forms and statements too | 220: 151 may be opened, 69 locked |

Beside the PDFs: CAD drawings (DWG) for B-003 (18) and B-004 (279), and a BIM model for B-004. We know of none for any other job.

## How right we are, by kind

Rooms: floor area within 10% of our own measure, which an AI made and no person has checked. Net says which way we lean, gross how much is off in all.

| Kind | Jobs scored | Rooms right | Net | Gross | Which run |
|---|---|---|---|---|---|
| New house, known to us | 14 | 189 of 221 (86%) | +2.0% | 3.5% | 31 Dec 2026, version 5b81f681, first reading |
| New house, never seen before | 8 | 74 of 117 (63%) by a stricter rule: the name too, and within 5% | -13.6% | 18.3% | the second blind test, 31 Dec 2026; two houses stopped and count as lost |
| Refurbishment | 2 | 57 of 65 (88%) | +3.7% and +2.8% | 6.1% and 2.9% | P-036 and P-040, 1 Jan 2027, version 26eacdf9 |
| Extension | 1 | 6 of 9 | -31.4% | 42.7% | P-030, the same run; its lost room came back later that day |
| Fit-out | 1 | 6 of 12 | -6.5% | 12.2% | P-039, the same run |
| Flats | 0 | not known | | | |

| Other than rooms | What we know | Jobs |
|---|---|---|
| Outside walls, in metres | 98% right on 712 m; the worst house 93.5% | F-005, F-007, F-009, F-011, F-012, 1 Jan 2027 |
| Length round the house | within 3% on 13 of 14 floors whose outline closed by itself; within 3% on 9 of 9 that close since 1 Jan 2027 and have a clear measure | new houses, known to us |
| Inside walls, in metres | within 10% on 12 of 12 floors by the first reading and 11 of 12 by the second; on B-004, 5 of 5. [The table](inside.md#result-of-the-walls) | the six F jobs F-005, F-007, F-008, F-009, F-011, F-012, and B-004; floors known to us; 27 Dec 2026, **not scored since** |
| Inside doors | 67% and 63% found in the right wall, by two readings; [the table](inside.md#result-of-the-second-fresh-run) | six floors not read before; 27 Dec 2026, **not scored since** |
| Ceilings | **not scored** | 0 |
| Old walls from new | 98.7% right of the metres it dared to call; 31% of all metres were left "not clear" | 4: P-030, P-036, P-039, P-040 |

**Measured by us and not scored yet:** P-031, P-032, P-034, P-038, P-046, P-049 and B-002 (rooms, outside walls, and more); the inside walls of the new jobs are measured on P-036, P-039 and B-002 only, and there only the new ones.

**How to read it**
- The refurbishments, the extension and the fit-out were chosen, not drawn by lot. One or two jobs say little about the next.
- The two rules for rooms differ, so 86% and 63% are not to be set side by side.
- On every refurbishment old floor is still counted as new work. No row above shows it.
- A lean is told to a builder only from five jobs of a kind on (ticket 539).
