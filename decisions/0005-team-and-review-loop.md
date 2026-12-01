# 0005. Team and review loop: the manager delegates, hooks guarantee a review

Date: 2026-12-01. Status: **proposed**. Asked for by Florin (product owner) on 2026-12-01. To be checked by the
independent principal AI engineer before Florin accepts it. Changes [loop engineering](../architecture/design/loop.md)
once accepted.

## Context

- Florin wants the manager (Andrei) to plan, delegate and review, not to write code. He wants an independent
  principal AI engineer to check the context and the loop. He wants a tester. He wants hooks that fire every time,
  start Claude in headless mode, and so guarantee a quality review.
- Victor (director, planning-harvest manager) and Florin are both points of contact. The manager takes instructions
  from either.
- Today the hooks check only commit messages, file types, secrets and pytest. A worker can finish without a review.
- Tested 2026-12-01: headless Claude (`claude -p`) runs in our cloud sessions, with
  `--settings '{"disableAllHooks": true}'` to stop it re-running our hooks. `--bare` does not authenticate there.

## Decision

### 1. The team

```mermaid
flowchart TB
    f["Florin<br/>product owner"] <--> m["Andrei, manager<br/>plans, briefs, reviews, reports<br/>writes no code"]
    v["Victor, director"] <--> m
    pe["Principal AI engineer<br/>independent, own session<br/>checks context and loop"] -->|"findings"| f & v & m
    m -->|"brief"| le["Loop engineer<br/>hooks, review runner, CI"]
    m -->|"brief"| tb["Take-off builder<br/>skill, runs on test jobs"]
    m -->|"brief"| rw["Rules writer<br/>measurement rules,<br/>our words, NRM section refs"]
    m -->|"brief"| ts["Tester<br/>tests first, blind measurement,<br/>Claude app runtime test"]
    le & tb & rw & ts -->|"report"| m
    hk["Hooks: headless reviewers<br/>(code, context, skill eval)"] -.->|"every push"| le & tb & rw & ts
```

| Role | Kind | Does | Does not |
|---|---|---|---|
| Andrei, manager | this session | Work plan, briefs, review, merge to branch, reports to Florin and Victor | Write code, tests, skills |
| Principal AI engineer | own cloud session, kept running | Checks AGENTS.md, briefs, skill prompts, hook prompts and this loop against a fixed rubric. Reports to Florin, Victor and Andrei | Take a conclusion from Andrei; build |
| Loop engineer | worker session | Hooks, the headless review runner, CI | Change the rubric without Andrei |
| Take-off builder | worker session | Draft take-off skill, runs it on test jobs, writes review files | Write its own acceptance tests |
| Rules writer | worker session | Per-section measurement rules in our own words, citing NRM section numbers | Copy NRM text |
| Tester | worker session | Acceptance tests from the brief before the build; measures test jobs blind; Claude app runtime test kit (Florin runs it) | See the builder's answers before measuring |
| Headless reviewers | started by hooks, not sessions | Code review, context review, later skill eval | Edit files |

Workers are hired and fired per item. Andrei may add a role with a short note to Florin and Victor.

### 2. Briefs are context, in git

Each brief is `requirements/briefs/<item>.md`: goal, files to read first, inputs, out of scope, done means, report
format. Private locations (the test drawings) go only in the session's first message, never in git. Briefs are
reviewed by the context reviewer like code.

### 3. Hooks: where they go and what fires

```mermaid
flowchart LR
    ss["SessionStart"] --> ctx["print brief, branch,<br/>rules digest"]
    c["git commit<br/>(PreToolUse)"] --> g1{"ID, files, secrets,<br/>doc drift, released<br/>skill files unchanged"}
    p["git push<br/>(PreToolUse)"] --> g2{"pytest"} --> rv{"headless review<br/>claude -p, read-only,<br/>JSON findings"}
    rv -- "blocker" --> no["push blocked,<br/>findings shown"]
    rv -- "ok" --> yes["push, record kept"]
    st["Stop<br/>(worker ends a turn)"] --> g3{"unpushed commits?<br/>tests red?<br/>HEAD not reviewed?"}
    g3 -- "yes" --> back["turn goes on:<br/>finish the loop first"]
```

| Where | Fires | What |
|---|---|---|
| `.claude/settings.json` in this repo | every Claude Code session on the repo: Andrei, workers, the principal engineer | SessionStart, commit gate, push gate with headless review, Stop gate |
| `tools/gates.py install` (git hooks) | people's own clones | The commit checks |
| `.github/workflows/ci.yml` | every push to GitHub | pytest. Later a Claude review on pull requests to main: needs a GitHub secret, Florin decides |
| The plugin (firm's laptop) | nothing for now | claude.ai ignores plugin hooks; the firm's side stays simple |

The headless review:

- `tools/review.py` picks a rubric by the files changed: code (`takeoff/`, `tools/`, `tests/`), context
  (`AGENTS.md`, `CLAUDE.md`, `requirements/briefs/`, `plugin/skills/`, `.claude/`, `architecture/design/loop.md`),
  later skill eval (`plugin/skills/`, in sessions that can read the test drawings).
- It runs `claude -p` with hooks off, read-only tools, a rubric file from `tools/review/`, and a JSON schema for the
  findings: severity (blocker, should fix, nit), file, line, what, why.
- A blocker stops the push. Results are kept per diff, so the same diff is not reviewed twice.
- It runs on push, not on every commit, to keep cost down.

Why a command hook running `claude -p`, not the built-in `agent` hook type: the agent type is marked experimental
and has a 60 s default; ours keeps the rubric in git, picks the model, returns checked JSON, and the same runner
works in CI.

### 4. Order of work

1. W1.8 Loop engineer: review runner, push gate, Stop gate, SessionStart, commit checks (doc drift, released skill
   files). Principal engineer checks it.
2. At the same time, W1.5a Tester: the Claude app runtime test kit (P9), and a check with the standard library only
   if jsonschema is not there.
3. Then W1.5 Take-off builder and W1.9 Rules writer, with the Tester measuring Hertsmere 26/1654/HSE blind.

## Options considered

1. Manager builds small items itself. Rejected: Florin's choice; it also mixes building with reviewing.
2. Review by the manager only. Rejected: not guaranteed, and not independent.
3. Built-in `prompt` or `agent` hooks for review. Rejected for now: see above. May revisit when the agent type is
   stable.
4. Review on every commit. Rejected: slow and costly; push is the hand-over point.
5. Claude review in CI only. Rejected as the only gate: needs a secret, and it comes after the push.

## Consequences

- Every push by any session on this repo gets a review it cannot skip. Pushes take longer (about 1-3 minutes).
- Headless reviews cost tokens on Florin's plan. Cached per diff.
- Hooks are code: the loop engineer builds them under the same gates.
- If the review runner is broken, every push fails. A way out (`BT_SKIP_REVIEW=1` with a reason written to the log)
  is allowed for the manager only, and each use is reported to Florin.
