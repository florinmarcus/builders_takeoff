# 0044: The ruler: the house may use room spans read off the drawing by scale

Date: 9 Dec 2026. Status: proposed (Florin, 9 Dec 2026: build it test first, on real sheets). Changes the house step of
ADR 0028 (point 3, "transcribe, do not measure") for rooms with no printed dimensions. Work item W1.34. Keeps rule 4.

## Context

The totals gap (W1.33) does not move. The largest real loss is partial measuring: the house measures only rooms and
walls with printed dimensions and leaves the rest as a balance (F-009 246 m2 of floor, F-011 72 m2; up to about
5,150 m2 in 8 elements on F-009, F-011, F-012, P119). CAD lengths cannot fill it (P121 step 7b). The draft skill
already allows a `scaled` basis on a sheet whose scale is checked; the house route never used it.

Two probes on 9 Dec (W1.33 brief) read spans off a 1 m grid drawn at the sheet scale, with the printed figures hidden:

| Sheet | Spans | Answer from | Median error | Within 5% |
|---|---|---|---|---|
| F-009 ground floor, dimension lines | 27 | printed figures | 0.4% | 26 |
| F-009 first floor, wall face to wall face, rooms the house left unmeasured | 12 | printed figures (10), wall lines (2) | about 1% | 10 |

Misses: a label read against the wrong dimension line (-67%); a room with a recess, read to the wrong wall (+14%);
a store of odd shape (-9%). Where the printed figure and the PDF's thick-pen wall lines both exist, they agree to the
centimetre (5 of 5).

## Decision

```mermaid
flowchart LR
    s["sheet with a stated scale"] --> c{"code: scale bar<br/>agrees with the<br/>stated scale?"}
    c -- no, or no bar --> q["question, no number<br/>(rule 4)"]
    c -- yes --> g["code: crop of the room<br/>with a 1 m grid"]
    g --> r["Claude reads the two<br/>wall faces on the grid"]
    r --> k{"code: where the PDF has<br/>wall lines, do the faces<br/>sit on them?"}
    k -- no --> f["flagged: not used,<br/>a question"]
    k -- "yes, or no lines" --> h["house: span in m,<br/>basis scaled, sheet, crop"]
```

1. **Only rooms the house could not measure from printed figures.** A printed figure always wins over a reading.
2. **Scale checked by code first.** The sheet's printed scale bar must agree with its stated scale and paper size.
   No bar, or no agreement: a question, no number.
3. **Claude reads, code counts.** Code draws the crop and the grid and turns the reading into metres. Claude names
   the two wall faces on the grid; it does no arithmetic (ADR 0028: quantities computed in code).
4. **Cross-check where the PDF has wall lines.** A reading whose faces do not sit on the sheet's wall lines is
   flagged and becomes a question.
5. **Marked.** Every ruled span has basis `scaled`, the sheet and the crop, so the estimator can check it.
6. **Tested on real sheets.** Fixed cases from golden jobs (positions and answers as numbers, ADR 0034; drawings
   outside git), opt-in tests marked `golden`. Pass mark for the reading: median error 2% or less, 90% within 5%,
   no unflagged gross miss. Kept in the draft only if `evals.compare` says better (ADR 0033, 0036).

## Options considered

1. **Leave the rooms unmeasured.** The gap stays; rejected by the measurement above.
2. **CAD lines only.** No gain (P121 7b), and many sheets have no layers.
3. **Ask the estimator every room size.** Kept as the fallback (point 2, 4), not the default: many questions per job.
4. **This decision.**

## Consequences

- One more Claude call per unmeasured room, on the laptop or the firm's side, like transcribe (ADR 0042: no model
  call from our servers).
- The house carries scaled values beside printed ones; the draft and the review file show the basis.
- The 8 hard first-floor spans become the first failing test for the wall finder (external walls share a pen with
  furniture; spans that cross openings).

## Update, 9 Dec 2026 evening (still proposed): outlines, not spans

Built as `extract/roomsize.py` (step 5b). Changed from the decision above, after tests on two CAD jobs whose room
areas are known (W1.33 brief, items 4 to 9; drawings and answers outside git):
1. Claude traces the room's whole outline on the grid (corners in metres), not two wall faces. Code snaps each
   corner to the sheet's own lines (0.05 m) and computes area and perimeter.
2. The reader is Opus. Sonnet 81%, Haiku 71%, Opus 95% on the same 38 rooms (seen rooms); a panel of three readers
   that must agree kept only a fifth to a third of the floor.
3. Rule B: open-plan names (living, kitchen, hall, landing, corridor, lobby ...) are questions; a reading with
   another room's name inside its outline is a question; rooms under 8 m2 are questions. On a second job, rooms
   never read before: 24 of 25 within 10%. Without the open-plan rule the same job failed (77%).
4. Point 4 above (faces on wall lines) is replaced by the name checks: a wrong outline usually takes in a
   neighbour's name or misses its own.

## Open

- Florin: accept or change.
- Other jobs and worse sheets: picture-only sheets (no wall lines to cross-check) need their own cases.
