# One answer, more places: what an answer at the third stop may carry

> Where am I: [architecture](../ARCHITECTURE.md) → [the single run](run.md) → **this page**. Why: [ADR 0273](../../decisions/0273-an-answer-may-serve-other-places-and-the-session-says-which.md) (proposed). Built, W1.523; not yet counted with sessions, and not merged before.

A person who answers one question often answers others with it: "flat, and there is no stair in any of them". The session at the stop hears that. Here it can write it down.

## Who does what

```mermaid
flowchart TD
    c1["code: the dearest open question,<br/>and beside it every other<br/>big or medium one: also_open"] --> p["the person answers,<br/>in their own words"]
    p --> s["the session: which of the others<br/>does this answer too, by id,<br/>and why, in a sentence"]
    s --> k{"needs_yes?"}
    k -- "yes" --> y["the person says yes once,<br/>with all of them shown<br/>on a picture a floor"] --> v
    k -- "no" --> v{"code: is it open, is the answer<br/>allowed, is there a reason?"}
    v -- "no" --> r["the run stops with the reason;<br/>nothing of the answer is kept"]
    v -- "yes" --> w["taken as if the person<br/>had answered there"] --> d["the draft: 'as you answered<br/>...: why'"]
```

**Code says which questions are open and what each may be answered with. The session says which are the same. The person says yes to what changes the list.** Code never carries an answer by itself, and holds no table of like causes.

## The question's file

`also_open`, a place each, the dearest first:

| Word | What it is |
|---|---|
| `id` | `a1`, `a2` ...: the name on the picture, and in the answer |
| `place`, `floors`, `question`, `size` | the place under its lasting name, where it is, its kind, big or medium |
| `text`, `says` | the question, and what is said of this place |
| `choices` | its own answers: `key`, `words`, what is done with it (`then`), and `needs_yes`. One that asks "how many m2?" next is left out: such a place is asked itself |
| `stands_on` | the reading of its floor that it was asked on |

`how_to_carry` says in a few lines how the answer is written. `also-1.png` and on show one floor each, every place marked with its id. A question of a whole floor has no place on a plan: it is on the list, and on no picture. Small doubts are on neither.

**`needs_yes`** comes from two facts the code has: the answer takes off, adds or changes a thing (what `questions.THEN` says of it, all but "settles" and "kept"), or the question is big (`money.SIZE`).

## The answer's file

Beside `choice` or `places`, `also`: a list of `{"id", "choice", "why"}`, and `"person_said_yes": true` where it is needed. Which to carry is written for the session in `bim/run/prompts/also.v1.md`; where it is not sure, it asks.

**Refused, in words, and nothing of the whole answer is kept:** an id that is not open beside this question; a place answered before, or twice; an answer that place does not allow; "I don't know", as it answers nothing, here or as the answer to the question itself; no reason; no yes where one is needed. So is a place that a later answer gave by itself: which of the two stands, nobody could say.

**Taken** one after the other, as if each had been asked: the list is worked out after each. So the draft is, line by line, the one that the same answers give one by one. A place that an answer before it closed is not used, and the first sheet says so.

## Taking it back

What was carried stands in the answer it came from, and nowhere else. Taken out of `also`, a place is open again and comes back. One whose own floor is read anew is asked again. With the answer itself taken back, or none of it holding any more, all that it carried is asked again.

## In the draft

- On "Your answers": "No stair here, as you answered "Is the ceiling flat here?" (Ground floor): the person said there is none in any bedroom". On each line it reaches: "by your answer to ..., as ...: you said: no stair here".
- On the first sheet: "N places were answered through another: see 'Your answers'". None of them is one of the ten.

## Not built

| What | Where |
|---|---|
| One question for a kind on a floor, where many are left; what no answer can change told and not asked; the words of "How much ...?" | P1468, after W1.560 |
| The asking ends by what is left in money, and not at ten | P1467 |

## Code

`bim/run/also.py`: `still_open`, `asked`, `draw` for the question; `taken`, `told` for the answer. `bim/run/answers_said.py` puts each answer into the list, with what it carries; `_doubts` in `bim/run/run.py` calls both. Pictures: `still_open` in `proto/w1451/pictures.py`. Tests: `tests/test_run_also.py`.
