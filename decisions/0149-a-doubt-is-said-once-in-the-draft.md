# 0149. A doubt is said once in the draft, with a number

Date: 2026-12-29. Status: **proposed**, by the manager's brief.
Brief: [W1.334](../requirements/briefs/W1.334.md). Design: [the draft take-off](../architecture/design/draft.md#questions).

```mermaid
flowchart LR
    l["a line:<br/>'Q4: the ceiling is taken as flat.'"] -- "number" --> q["the sheet 'Questions':<br/>Q4 in full, who can answer,<br/>what hangs on it"]
    q -- "refs" --> l
```

## Context

The draft ran on six real houses: 1,345 lines, no doubt lost. A house has 22 to 34 causes, and each stood in full on every line it reaches, one of them 446 times. Up to 32 rows of a house were cut off at the 409 points a workbook allows. Nobody can work from that.

## Decision

1. Each question stands in full once, on a sheet "Questions", numbered by what hangs on it. A line gives its number and a few words. The question names its lines, so each is found from the other.
2. One question is one kind of doubt. What one line alone has (a door's fault, the two readings' numbers) stays on that line in full. Longer cases that lines share stand under their question, with a number each: Q6.2.
3. The sheet says how much hangs on a question, by unit. That is a sum for ranking and no quantity.
4. Words too long for one row go on in the next. Nothing is cut off.
5. Building [ADR 0134](0134-a-do-not-scale-note-does-not-stop-us-measuring.md): the kinds of question about a "do not scale" note are gone from the list. An old answer to one is read, said to be needless, and changes nothing, also a "no".
6. **For the manager and Florin, not built**: a state of its own for a line that rests only on an assumption the whole house shares ([the numbers](../architecture/design/draft.md#what-in-doubt-means-to-a-person)).

## Consequences

- "Asked of the job" is no sheet any more: those questions are on "Questions", with no line.
- A new kind of doubt needs its few words in `causes.SHORT`; a test fails until it has them.
- The number of a question lasts for one draft only, as a ref does.
- No quantity changes. A line whose only doubt was the note is no longer in doubt.
