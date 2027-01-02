# Discovery: what is in this job, before anything is measured

**What this page is for:** the first stage of the route, at a high level. **Designed, not built**: today the scope of each practice job is set by hand on its job
card. Decisions: [ADR 0130](../../decisions/0130-the-uploader-says-the-scope-and-it-is-saved.md), [ADR 0126](../../decisions/0126-the-job-decides-what-is-read.md),
[ADR 0109](../../decisions/0109-job-discovery-is-the-first-stage.md).

> Where am I: [architecture](../ARCHITECTURE.md) → [the route](bim.md) → **this page**. Next stage: [reading a whole job](bim-reader-job.md).

One product for every firm. **The job decides what runs, not the firm**: a job of inside walls never goes near a roof; a new house runs everything. No code asks which
firm it is.

```mermaid
flowchart LR
    up[("the job's files")] --> list["1. what each sheet is<br/>(code; the AI names<br/>what code cannot)"]
    list -- "notes such as<br/>'by others'" --> scope{"2. for each kind of work:<br/>in this job?"}
    saved[("the saved answer,<br/>firm's storage")] -- "shown; can be<br/>changed for this job" --> scope
    who["the uploader: which<br/>work is yours?"] -- "asked once" --> saved
    scope -- "in" --> run["its sheets are read,<br/>its stages run"]
    scope -- "not sure" --> ask["stays in,<br/>and is asked"] --> run
    scope -- "ruled out" --> shown["shown with the reason;<br/>the estimator can put it back"]
    shown -. "put back" .-> run
    run --> bim["drawing reader, BIM model,<br/>quantities, draft take-off"]
```

**The uploader says the scope, once** ([ADR 0130](../../decisions/0130-the-uploader-says-the-scope-and-it-is-saved.md)). One short question to the person who uploads the job. The answer is
saved in the firm's storage; the next job starts from it and **shows** it, and it can be changed for that job. It is not asked again unless it is changed. It is a default
for a choice, not a rule about the firm: the job still decides. Why ask: in [a count of 28 Dec](../results/fresh-measure.md) no sheet rules out a whole kind of work (0 of 170 cells, ten
jobs by 17 kinds); nine notes rule out parts of one, on 3 jobs.

## What it gives

| What | Used for |
|---|---|
| each sheet: its kind, storey, latest revision | only sheets a stage needs are read |
| each **kind of work**: in, ruled out or not sure, with the answer, the sheet or the words that say so | which stages run, and which lines the draft take-off can have |
| new, altered or left as it is, where the drawings say | work that is not in the job is not counted |

**The closed list of kinds of work**, every row of the [weighing by money](../results/money.md): inside walls and wall finishes; rooms and inside doors; floor
build-ups; windows and outside doors; outside walls; the roof; foundations; kitchens, bathrooms and fittings; services (heating, water, waste, electrics); drains and
outside works; alterations; stairs, steel and trims. A thing on the drawings that fits none of them is said and asked, never dropped.

## The rules

1. **Nothing is ruled out silently.** The draft take-off says what was ruled out and why.
2. **No drawing is not a reason.** A house with no roof plan still has a roof: that is a missing drawing, and a question. A kind of work is ruled out only on something
   that says so: the uploader's answer, the scope of work, a note, or the estimator. A note on a sheet is shown beside the answer.
3. **Not sure means in.** A roof left out by mistake costs far more than some sheets read for nothing ([principle 9](../ARCHITECTURE.md#principles)).
4. **Code first, then the AI by id** ([principle 3](../ARCHITECTURE.md#principles)). The AI picks from the closed list of kinds of work; it gives no number.
5. **It can change later.** An answer, or a sheet read further on, can put a kind of work back; its stages then run.

## What exists, and how it is tested

- Reading what each sheet is ([whole job, step 1](bim-reader-job.md)): not in `main`. A first half is written on a branch of its own (W1.290, W1.291) and has not
  passed its review.
- Not built at all: the scope, the question to the uploader and its saved answer, choosing the stages. They come with the first piece of the [work plan](../../requirements/workplan.md#next) (P244).
- The test: the ten job cards already say what is in each practice job. A kind of work in a card but ruled out here is a fault, however small; one kept for nothing is
  only counted.
- The register of the drawings, those that are missing, and what each note that points to another sheet leads to: [designed](sheet-pointers.md).
