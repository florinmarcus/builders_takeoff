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
| `ai/slots.py` | `run`: every headless call takes a slot (`BT_CALL_SLOTS`), and backs off on a rate limit |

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

## The floor's reading: it calls `claude -p` itself

The steps that read one floor start a fresh headless session for each question, not through `ai/`. Most steps are still a prototype (`proto/w1232/`); **the asking
and the first step, `find.py`, are product code** (W1.482, W1.500), the first two of eight moves out of the prototype ([issue 335](https://github.com/florinmarcus/builders_takeoff/issues/335)). This shows one question of one step.

```mermaid
flowchart LR
    find["find.py, a process of its own:<br/>the scale, the strips of wall;<br/>it asks nothing"] --> step["a step of the reading<br/>(proto/w1232/, one process)"]
    find --> pics
    step --> pics["pictures.py, texts.py:<br/>the plan in pictures, with ids"]
    pics --> ask["ask.py: ask<br/>prompt vN + the ids"]
    ask --> once["once: a new claude -p,<br/>it may read files only"]
    once --> check{"by the version asked for,<br/>one JSON object, and the<br/>step's own check?"}
    check -- yes --> file["NAME.json, and the raw<br/>answer beside it"]
    check -- "no, the first time" --> ask
    check -- "no, again" --> stop["the step stops,<br/>and says why"]
```

| `bim/reader/floor/` | Job |
|---|---|
| `ask.py` | `ask`: one question, checked, asked once more with the reason where it is refused ([the rule](bim-reader-job.md#two-looks)); `wrong`, `lacks`: the common checks |
| `find.py` | the first step of the run ("01 find"): is the page supported, its scale, the long strips the finders found (H1 ...), its texts, the pictures; writes `found.json`. Run with `python -m bim.reader.floor.find` |
| `lines.py` | one wall measured on the page's own drawn lines: `traced` a trace, `square_cut` a strip that runs into a wall, `boxed` a pier (W1.504; [the rules](bim-reader-job.md)) |
| `gaps.py` | the gaps at the free ends of the walls held, and the AI's word for each |
| `walls.py`, `wall_ends.py` | the walls of a floor (W1.504): `read_walls` is the list of its parts, in their order; `FloorBuild` is what all the steps of one floor's build share, and the one way to ask and to offer a wall. |
| `names.py` | what the sheet prints (W1.533): `read` takes the names, the areas and the room list and asks what they leave open; `Names` is what they say of a space: `inside`, `rooms`, `printed` |
| `spaces.py` | the spaces between the walls held (W1.533): `closing`, the lines that close the gaps, then `found`. The names change there twice, and each time new ones are handed on. |
| `space_doubts.py` | what makes a space unsure (W1.533): `doubts` is the list of the causes in their order. Each asks once, and the first question on a space stands |
| `rooms.py` | the rooms (W1.533): `read_rooms` offers each space to the BIM model with its doubt, closes the storey and asks what the floor check finds. `proto/w1232/build.py` calls all of these in turn, and writes the answers and the pictures |
| `prompts/` | every prompt of the floor's reading, `*.vN.md`, never edited once used |
| `pictures.py` | `tiles`: the plan cut into overlapping pictures with a grid and ids; `around`: the corners round two faces |
| `texts.py` | the page's text lines, and the way from the reader's frame to the sheet as displayed |

A call leaves no record on the machine (`--no-session-persistence`): without the flag `claude -p` keeps all it read, a firm's papers too, under `~/.claude/projects/`.

Who asks through it: the steps of `proto/w1232/` ([how they run](../../proto/w1232/README.md)), and `proto/w1332/heights.py`, `proto/w1268/count.py`, `proto/w1228/label.py`, and `bim/run/ask_job.py` ([what the job is](run.md#what-the-job-is-w1479)).

### One version (W1.481)

The reading asks **one full version** of the AI, never a family name: a family name gives another version from one day to the next, with no commit and no score ([ADR 0225](../../decisions/0225-the-reading-asks-one-full-version-of-the-ai.md)).

```mermaid
flowchart LR
    c["AI, one constant<br/>in ask.py"] --> q["every step asks it"] --> w{"does the call say that<br/>this very version<br/>answered, and it alone?"}
    w -- yes --> r[("ai.json of the reading:<br/>asked for, and who<br/>answered each question")]
    w -- "no, or it says none" --> x["refused, as any wrong answer:<br/>once more, then the step stops<br/>with both names"]
    r -. "the reading goes on<br/>by another version" .-> y["it stops before<br/>it asks"]
```

- **To change the version**: change `AI` in `bim/reader/floor/ask.py`, in a commit of its own, and evaluate it like any change of what the reader finds ([five steps](evals-standard.md)). `--model` tries another one by hand, by its full version; a family name is refused, with the reason.
- **The record** is `ai.json` in the folder of a floor's reading, the one with `steps.json`; for a step run by hand, in the step's own folder. The raw answers beside each question say the same.
- **A reading is never by two versions**, in the single run. By hand this holds within one step's own folder: nobody checks an answer kept by an earlier step. One begun before there was a record is told by its raw answers. The floor's mark does not hold the version, so a saved reading, and every answer given on it, stays.
- The draft says why a floor stopped, as for any step that is refused twice. The version does not stand on the draft's first sheet yet.
- **What the job is** ([`ask_job.py`](../../bim/run/ask_job.py)) asks the same version by the same `ask`. Answered by another one, nothing is offered and a person says it, as for any answer that is refused. One kept from before, under a family name, does not say who gave it: it is asked afresh, unless a person has answered the question already.
- **The scores stand on this version**: 617 of 617 saved answers looked at, of the second blind test, name it alone (31 Dec 2026). They are not all the saved answers there are.
- **A new caller**: `tests/test_ai_version.py` finds every file that starts the AI, and every one that asks through `ask`, and fails until it takes the constant.
