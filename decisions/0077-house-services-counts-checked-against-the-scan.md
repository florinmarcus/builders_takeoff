# 0077. House services counts are checked against the scan: fix turns, then questions

Date: 2026-12-15. Status: **proposed** (Florin approved the work item, 15 Dec; the manager reviews). Item W1.55.
Builds on ADR 0064 (a model task is a function, fixes in its own session), ADR 0066 (every golden bug gets a tech
golden case) and ADR 0068 (the house's validator layer). NRM 1 sections: 5.1, 5.6, 5.8.

## Context

- F-007 deep dive (key set v3, 15 Dec; numbers only): the house counted 4 wet rooms where the room list shows 5.
  The firm's 5.1.1, 5.1.2 and 5.6.1 lines are 5 nr (one per wet room); ours 4 each: 3 firm lines at 10 to 25% that
  would be within 10%.
- 5.8.3 electrical symbols: ours 37 against the firm's 29 (other switch kinds counted into the switch entry), 8
  against 4, and an `other` item 2 against 1.
- The scan already holds what each needs: the room list (room sizes `RS-`, else the symbol counts' rooms) and the
  symbol counts by legend kind (`SYM-`). No rule compared the house's counts with them.

## Decision

```mermaid
flowchart LR
    ans["svc call answer"] --> c{"services check<br/>measurement/services.py"}
    c -- "none" --> ok["answer stands"]
    c -- "doubts" --> fix["fix turn, same session<br/>(at most 2, with the errors)"] --> c
    fix -- "still there after 2" --> q["count question by code<br/>(house8.services_questions)"]
    q --> h["house.json (valid)"]
```

1. **Two checks, one module** (`extract/measurement/services.py`, one job: compare, never count):
   a. **Wet rooms**: every room the room list names as a wet room (bath, shower, WC, toilet, en suite, utility,
      kitchen, wet room) is named by a 5.1 or 5.6 count (its room, or its basis) or by a question. Two rooms of one
      name need two. Applies only where the house counts (nr) in 5.1 or 5.6.
   b. **Symbols**: an entry with legend items whose counts cite a `SYM-` sheet counts no more than the symbols of
      its own legend kinds on those sheets, and its basis names no other legend kind of those sheets (two kinds
      merged). An entry whose legend matches no kind of the sheet is left alone.
2. **Soft, not hard.** A finding is a doubt (`run_task(soft=...)`): sent back in the fix turns with the errors,
   never a `ModelAnswerError`. Still there after the last fix, the call's answer stands and code adds a count
   question naming the room or both numbers (`by: code-services`). Never a number added by code (rule 4).
3. **Not a refusal of the house.** The house validator's refusals (W1.36) are for a broken house (a quantity on no
   entry, a lost group). A count off by a room or a symbol kind is a measurement doubt for the estimator: refusing
   the house would lose every good line with it. `validate_house` is unchanged.
4. A stored answer (replay, cache) is judged by its errors only: doubts never make a replay ask the model again.

## Consequences

- Tech golden T-L3S (`tests/test_tech_golden_l3s.py`): 5 wet rooms, the answer counts 4 and merges two switch kinds;
  the old rules pass it, the new check sends it back and asks if it stays.
- More fix turns on jobs with services sheets (cost: at most 2 per svc call). Watch `_meta.calls` on the next rung.
- The wet room words and the merge test are guesses (rules register); a rung on F-007 tests them.
