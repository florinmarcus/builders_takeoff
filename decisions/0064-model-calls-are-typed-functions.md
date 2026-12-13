# 0064. Each model call is a typed function that fixes its own answer

Date: 2026-12-13. Status: **accepted** (built 13 Dec: `extract/tasks.py`, `extract/keyset_calls.py`, `extract/house_calls.py`) (Florin, 13 Dec: "it's just code; the prompt sits in the function, parameters
in and parameters out, well prescribed"; on retries: "within one successful call you're stateless, not within the
error"). Builds on [ADR 0063](0063-model-calls-small-stateless-parallel.md), and replaces its point 1 for retries.
Flow: [model calls](../architecture/design/model-calls.md).

## Context

Today a stage builds a prompt string, calls `call(prompt) -> text`, pulls JSON out with `first_json`, and on a
failed check builds a new patch prompt. The stage knows the prompt's headings, modes and answer shape. Errors can
end as an empty answer the stage reads past. Tests fake the model by matching prompt text.

## Decision

1. **One function per model task.** Its prompt file, rendering, call, parsing and checks live inside it. The caller
   passes typed values in and gets typed values out; it never sees a prompt.
2. **Types:** standard library only (ADR 0006). A job's inputs are a dataclass (`KeySetJob`, `HouseJob`); answers are
   TypedDicts (`KeySetAnswer`, `FrameAnswer`, `EntriesAnswer`): typed, and still the JSON the prompt asks for, so the
   code after them is unchanged.
3. **Stateless between tasks:** every task starts a new session; no session is used for two tasks, two jobs or a
   rung's two drafts.
4. **Fixes in the same session:** an answer that fails the function's checks goes back in the same session
   (`claude -p --resume <id>`) as a plain error message, like an exception's text ("your answer is wrong: it lacks
   X, Y, Z"); the model fixes its own answer. At most 2 fixes. This is internal to the function.
5. **Errors bubble up:** after 2 fixes, or on a timeout, a usage limit or no answer, the function raises
   `ModelAnswerError` (task, errors, last answer). That job's stage fails with the error shown; nothing that
   depends on it runs. Other jobs carry on (the rung runner, `extract/rung.py`). No empty answer, no silent fallback.
6. **Replay and cache hold the final output only:** keyed by the function, its prompt version and its typed
   inputs; the value is the final, checked output. Replay returns it with no model. Fix turns are inside the
   function and never recorded. The cache stays opt-in and never spans a rung's two drafts.
7. The plumbing stays one thing: `extract/llm.py` and `extract/slots.py` (call limit, rate-limit waits).
8. Tests swap the function: a fake returns typed values. Each prompt's text and checks are tested once, in its
   function's tests.
9. A new prompt is still a new version file (`*.vN.md`); the function names the version it uses.

```mermaid
flowchart LR
    s["stage code"] -- "pages, groups, buildings" --> f["list_items(...)"]
    f -- "list[Entry]" --> s
    f -- "ModelAnswerError" --> stop["this job's stage fails,<br/>error shown; other jobs go on"]
    subgraph inside["inside the function: one task, one session"]
        r["render prompt vN"] --> c["new session:<br/>claude -p"] --> k{"parse, check"}
        k -- "errors, fix 1 or 2" --> fx["same session:<br/>--resume, errors sent"] --> k
        k -- "ok" --> out["typed answer"]
        k -- "still errors after 2" --> err["raise ModelAnswerError"]
    end
    f -.- inside
```

**Replay**

```mermaid
flowchart LR
    k["function + prompt version<br/>+ typed inputs"] --> rec[("final, checked output")]
    rec -- "replay / --cache" --> out["same typed output, no model"]
```

**The functions (key set and house first)**

| Function | In | Out |
|---|---|---|
| `find_buildings` | `KeySetJob` | `list[Building]` |
| `list_items` | pages, dictionary groups, buildings | `list[Entry]`, `list[Question]` |
| `type_rows` | schedules and rows, pages, buildings | `list[Schedule]`, `list[Entry]` |
| `items_from_specs` | spec items, buildings | `list[Entry]` |
| `frame_plan` / `frame_faces` / `frame_roof` | key set, house inputs | `PlanFrame` / `FacesFrame` / `RoofFrame` |
| `measure_entries` | frame, entries of one group part | `EntriesAnswer` |
| `patch_key_set` | key set, job-wide check failures | `KeySetAnswer` (a patch) |

The key set's job-wide check (`check_keyset`: every row, sheet and building across all parts) stays its own task,
`patch_key_set`, since no one part's session holds the whole key set. Each part's own answer is checked for shape and
fixed in its session.

## Consequences

- Stage code reads as plain code; a wrong answer shows as a named error, not as a gap found later.
- A fix starts from the model's own first answer, in context, like a reviewer's notes.
- Sessions are kept on disk while a task runs (no `--no-session-persistence` on these calls).
- Transcribe, specs, draft and the judges move to the same form later, one at a time.
