# The AI: small, stateless, typed calls

> Where am I: [architecture](../ARCHITECTURE.md) → **this page**. Decisions: [ADR 0063](../../decisions/0063-model-calls-small-stateless-parallel.md)
> (small, stateless, parallel) and [ADR 0064](../../decisions/0064-model-calls-are-typed-functions.md) (typed functions).

```mermaid
flowchart LR
    in["typed inputs"] --> f["task function<br/>(the caller's module)"] --> r["render prompt vN"]
    r --> c{"answer store:<br/>final answer saved?"}
    c -- yes --> out["typed answer"]
    c -- no --> ask["new session: claude -p<br/>(a slot: BT_CALL_SLOTS)"] --> k{"parse, check<br/>(plain code)"}
    k -- ok --> out
    k -- "errors: fix 1, 2" --> fix["same session: --resume<br/>'your answer is wrong: ...'"] --> k
    k -- "still wrong, or no answer" --> err["ModelAnswerError:<br/>the stage fails"]
```

Code goes first. The AI (Claude, headless `claude -p`) answers only what code cannot decide, one narrow question
per call. It runs on the laptop or in a cloud session, never on a server (AGENTS.md rule 5). Code: `ai/`.

| Module | Job |
|---|---|
| `ai/tasks.py` | `run_task`: one task, its checks and at most 2 fix turns; `ModelAnswerError`; answer stores (`DirStore`, `ShaStore`) |
| `ai/llm.py` | the `claude -p` call: `claude_model` (ask, fix), an opt-in answer cache, `first_json` |
| `ai/slots.py` | `run`: every headless call takes a slot (`BT_CALL_SLOTS`), and waits when the service is busy: 30, 60, 120, 240 s. The question goes in on standard input, or is the last word of the command |
| `ai/caller.py` | `call`: [the one caller](#the-one-caller-w1514) of the product: one question in a fresh session |

Rules:

- Stateless between tasks: a session never serves a second task. The store keeps the final answer only.
- One function per task. Its prompt file, rendering, call, parsing and checks live inside it; the caller passes typed
  values and gets typed values back.
- Prompts are files `*.vN.md`, never edited once used; a change is a new version.

Users today: the scorer's judges and the step that builds a calibrated take-off (`evals/`, [evals](evals.md)). The drawing reader does not use them:
its labels come from a Claude session (below).

## The drawing expert (W1.172): not a call from our code

The drawing expert's prompt lives here (`ai/prompts/drawing_expert.v1.md`), but no code of ours calls a model with
it (rule 5): the expert and its checker are subagents of a Claude session that read the tiles our code wrote and
hand back a JSON answer, which code checks. The drawing checker (`ai/prompts/drawing_checker.v1.md`) is a
sceptical peer: blind to the expert's labels, one fresh subagent per tile, no memory. How it runs: [bim-reader.md, the drawing expert](bim-reader.md#the-drawing-expert-labels-every-candidate-w1172-replaces-a-labeller-only-on-a-tie).

<a id="the-one-caller-w1514"></a>
## The one caller (W1.514)

One file of the product starts the AI: `ai/caller.py` ([ADR 0250](../../decisions/0250-one-place-starts-the-ai-and-each-question-is-recorded.md)). This shows what it does with one question.

```mermaid
flowchart LR
    a["ask (bim/reader/floor):<br/>is the answer usable?"] -- "question, version,<br/>folder" --> c["call (ai/): claude --version,<br/>then a fresh claude -p"]
    c --> b{"busy?"}
    b -- "yes: wait 30, 60,<br/>120, 240 s" --> c
    b -- "still, after the last" --> s["the step stops: the AI was<br/>busy for about 8 minutes"]
    b -- no --> r["what it printed, its seconds,<br/>the waits, the program's version"] --> a
    a --> l[("ai.jsonl:<br/>the record")]
```

- **The command is always the same**: no hooks, no settings of the machine, `Read` only, no record under `~/.claude`, the folder it is given, the question as the last word (`evals/keep.py` and the replay read it there).
- **Busy is no second try.** The same question is asked again and no answer counts as refused. After the last wait the step stops with that reason; `--read-again` goes on from it. The waits come on top of the 1,700 s one call may take. A good answer that speaks of "429" is no busy minute: only an error is read for it.
- **Who may import `ai/`**: `bim/reader/` and `bim/run/`; never the BIM model, the lists or the draft (principle 3). `ai/` imports nothing of `bim/`. `tests/test_ai_caller.py` holds both.

## The floor's reading: it asks through the one caller

The steps that read one floor start a fresh headless session for each question. They move out of the prototype (`proto/w1232/`) in eight steps ([issue 335](https://github.com/florinmarcus/builders_takeoff/issues/335)). **Product code by now**: the asking, `find.py`, the walls, the rooms and four looks of the AI (W1.561).
Still there: the second look, the glass, the doors, the windows and the stairs. This shows one question of one step.

```mermaid
flowchart LR
    find["find.py, a process of its own:<br/>the scale, the strips of wall;<br/>it asks nothing"] --> step["a step of the reading<br/>(one process)"]
    find --> pics
    step --> pics["pictures.py, texts.py:<br/>the plan in pictures, with ids"]
    pics --> ask["ask.py: ask<br/>prompt vN + the ids"]
    ask --> once["once, through ai/caller.py:<br/>a new claude -p, it may<br/>read files only"]
    once --> check{"by the version asked for,<br/>one JSON object, and the<br/>step's own check?"}
    check -- yes --> file["NAME.json, and the raw<br/>answer beside it"]
    check -- "no, the first time" --> ask
    check -- "no, again" --> stop["the step stops,<br/>and says why"]
```

| `bim/reader/floor/` | Job |
|---|---|
| `ask.py` | `ask`: one question, checked, asked once more with the reason where it is refused ([the rule](reader-walls.md#two-looks)); `wrong`, `lacks`: the common checks |
| `asked.py` | [the record](#the-record) of the questions put, `ai.jsonl` |
| `find.py` | the first step of the run ("01 find"): is the page supported, its scale, the long strips the finders found (H1 ...), its texts, the pictures; writes `found.json`. Run with `python -m bim.reader.floor.find` |
| `lines.py` | one wall measured on the page's own drawn lines: `traced` a trace, `square_cut` a strip that runs into a wall, only at a side that crosses it at over 30 degrees (W1.581), `boxed` a pier (W1.504; [the rules](bim-reader-job.md)) |
| `gaps.py` | the gaps at the free ends of the walls held, and the AI's word for each |
| `walls.py`, `wall_ends.py` | the walls of a floor (W1.504): `read_walls` is the list of its parts, in their order; `FloorBuild` is what all the steps of one floor's build share, and the one way to ask and to offer a wall. A boxed piece with no thickness is no pier, and is told (W1.563). |
| `left_out.py`, `fewest.py` | a wall our code trips over is set aside, and the floor is read without it ([how](reader-left-out.md), W1.558) |
| `names.py` | what the sheet prints (W1.533): `read` takes the names, the areas and the room list and asks what they leave open; `Names` is what they say of a space: `inside`, `rooms`, `printed` |
| `spaces.py` | the spaces between the walls held (W1.533): `closing`, the lines that close the gaps, then `found`. The names change there twice, and each time new ones are handed on. |
| `space_doubts.py` | what makes a space unsure (W1.533): `doubts` is the list of the causes in their order. Each asks once, and the first question on a space stands |
| `rooms.py` | the rooms (W1.533): `read_rooms` offers each space to the BIM model with its doubt, closes the storey and asks what the floor check finds. `proto/w1232/build.py` calls all of these in turn, and writes the answers and the pictures |
| `look_walls.py` | the first look at the walls: the AI says what each strip is and traces the walls no finder found; `trace.json` ([two looks](reader-walls.md#two-looks)) |
| `look_names.py` | the look at the texts: what each is the name of, by id, once a reading; `names.json`, which `names.py` reads |
| `look_gaps.py`, `look_rooms.py` | what stands in each gap; what each space is and which printed height its ceiling has; both into `words.json` |
| `words.py` | `words.json`, and the words of the round before for what has not moved (`kept`) |
| `prompts/` | every prompt of the floor's reading, `*.vN.md`, never edited once used |
| `pictures.py` | `tiles`: the plan cut into overlapping pictures with a grid and ids; `around`: the corners round two faces; `units`: a place in metres as the grid has it |
| `texts.py` | the page's text lines, and the way from the reader's frame to the sheet as displayed |

<a id="to-add-a-look"></a>
**To add a look** (W1.561): one file `look_<what>.py`, a process of its own, in three parts. The first two are plain functions, tried with no AI and no picture (`tests/test_looks.py`).

```mermaid
flowchart LR
    r["the files of the<br/>reading so far"] --> a["1. what to ask about,<br/>each with an id<br/>(listed)"] --> m["3. the step (main):<br/>pictures, ask, write"]
    w["2. is the answer allowed:<br/>ids, closed words<br/>(refused)"] --> m --> f["its own file<br/>of the reading"]
```

Its prompt is a file `prompts/*.v1.md`; its step has a line in `_steps` and in `MOVED` of `proto/w1451/steps.py`. There is no base class: what two looks share is a function in `pictures.py` or `words.py`.
It hands `ask` its `shape`, all of an answer that its check looks at ([why](faults.md#whose-fault-is-it-the-ais-answer-or-our-check)), and a line in `KNOWN` of `tests/test_shapes.py` has it tried; its `main` runs in `faults.command()`, and what stops it below is raised by its kind.

A call leaves no record on the machine (`--no-session-persistence`): without the flag `claude -p` keeps all it read, a firm's papers too, under `~/.claude/projects/`.

Who asks through it: the looks of `bim/reader/floor/` and the steps of `proto/w1232/` ([how they run](../../proto/w1232/README.md)), and `proto/w1332/heights.py`, `proto/w1268/count.py`, `proto/w1228/label.py`, and `bim/run/ask_job.py` ([what the job is](run.md#what-the-job-is-w1479)).

### One version (W1.481)

The reading asks **one full version** of the AI, never a family name: a family name gives another version from one day to the next, with no commit and no score ([ADR 0225](../../decisions/0225-the-reading-asks-one-full-version-of-the-ai.md)).

```mermaid
flowchart LR
    c["AI, one constant<br/>in ask.py"] --> q["every step asks it"] --> w{"does the call say that<br/>this very version<br/>answered, and it alone?"}
    w -- yes --> r[("ai.jsonl of the reading:<br/>asked for, and who<br/>answered each question")]
    w -- "no, or it says none" --> x["refused, as any wrong answer:<br/>once more, then the step stops<br/>with both names"]
    r -. "the reading goes on<br/>by another version" .-> y["it stops before<br/>it asks"]
```

- **To change the version**: change `AI` in `bim/reader/floor/ask.py`, in a commit of its own, and evaluate it like any change of what the reader finds ([five steps](evals-standard.md)). `--model` tries another one by hand, by its full version; a family name is refused, with the reason.
- <a id="the-record"></a>**The record** is `ai.jsonl` in the folder of a floor's reading, the one with `steps.json`; for a step run by hand, in the step's own folder; for [what the job is](run.md#what-the-job-is-w1479), beside its two answers. It takes the place of `ai.json` (W1.514); a reading that has the old one goes on.
  A line when a question is put: which one, the prompt's file, the version asked for, whether it is the second try. A line when its answer is there: good, refused, not read or busy; who answered; the AI's own seconds; how often and how long it waited; and the two things below. A question put and never answered, as the run was stopped, is counted, its time not known; what was asked before questions were counted is said too, so the sums say "at least". No word of a sheet, no path outside the reading, no money.
- **Which program carried it** (W1.548): beside each answer stands the version of the `claude` program, as `claude --version` says it just before the question goes out: after any time in line for a slot, and again after a wait. That asks no AI. The program can change by itself in the middle of a house, and then an answer may be another one though the AI is the same. Two versions in one house: one line on the [draft's first sheet](run.md#minutes-and-calls-w1514). Beside it the **tokens in**: all that went in with the question, also what the service had kept from before. Neither can be had: "not told", and the run goes on.
- **A question already answered is not put again**, in the single run alone: a step that stopped at its third question goes on without asking the first two. Only at the same place of the same reading (two looks that ask the same are two calls; a floor read again has a folder of its own), and only where the words, the pictures' bytes, the version and the flags are the same and the kept answer passes today's check. The record says "taken from before": no call, no seconds. By hand every step asks afresh.
- **A reading is never by two versions**, in the single run. By hand this holds within one step's own folder: nobody checks an answer kept by an earlier step. One begun before there was a record is told by its raw answers. The floor's mark does not hold the version, so a saved reading, and every answer given on it, stays.
- The draft says why a floor stopped, as for any step that is refused twice. The version does not stand on the draft's first sheet yet.
- **What the job is** ([`ask_job.py`](../../bim/run/ask_job.py)) asks the same version by the same `ask`. Answered by another one, nothing is offered and a person says it, as for any answer that is refused. One kept from before, under a family name, does not say who gave it: it is asked afresh, unless a person has answered the question already.
- **The scores stand on this version**: 617 of 617 saved answers looked at, of the second blind test, name it alone (31 Dec 2026). They are not all the saved answers there are.
- **A new caller**: `tests/test_ai_version.py` finds every file that starts the AI, and every one that asks through `ask`, and fails until it takes the constant.
