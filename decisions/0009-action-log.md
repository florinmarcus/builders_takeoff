# 0009. Log every tool action and every hook, with the model

Date: 2026-12-01. Status: **proposed**. Asked for by Florin: "tracking logging of tools actions, also for hooks,
including model used".

## Context

Today we keep review records (verdict, model, tokens, cost) and a small gate log in `.git/bt-loop.log`. We cannot
see what a session did, which hooks fired, or which model each step ran on. Session containers are thrown away, so
anything kept only on the session's disk is lost.

## Decision

```mermaid
flowchart LR
    t["Every tool call<br/>(PreToolUse + PostToolUse)"] --> l[(".git/bt-actions.jsonl<br/>in the session")]
    h["Every hook run<br/>(gate, review, stop, start)"] --> l
    l -->|"on push"| s["Summary in the review record<br/>(committed in reviews/)"]
    s --> r["python tools/actions.py report<br/>per session, branch, day"]
```

1. **One line per event**, JSON, appended by plain code in `tools/gates.py`:
   time, session id, branch, item id, event (`tool`, `hook`, `review`), tool name, what (see 3), outcome
   (allowed, blocked, ok, error, exit code), seconds, and **model**: the session's model for tool events, and the
   reviewer's model, tokens and cost for review events.
2. **The session's model** comes from the hook input when given, otherwise from the session's environment, recorded
   at SessionStart; "unknown" if neither. Never guessed.
3. **No content, ever:** for Bash only the command's first word and the git subcommand (`git push`); for file tools
   the repo-relative path, or `scratchpad/...` for paths outside the repo; never file contents, command arguments,
   tool output, prompts, secrets, drawings or firm data. A test checks the redaction.
4. **Durable:** on every push, the push gate adds a summary of the session's events since the last push to the
   review record: counts per tool, hooks fired and their outcomes, blocks with their reasons, models used, review
   cost. The full line log stays in the session.
5. **Report:** `python tools/actions.py report [--branch B] [--since DATE]` reads the committed review records and
   prints per session and branch: tools used, hooks fired, blocks, models, review cost. Andrei uses it for the weekly
   report.
6. Logging never blocks work: if the log can't be written, the action goes on and the gate notes "log failed" in
   the next review record. (The gates themselves still fail closed.)

## Options considered

1. Send logs to a cloud store. Rejected for now: needs AWS changes; review records already travel with git.
2. Log full commands and outputs. Rejected: they can hold secrets, firm data and drawing text (rules 1, 6, 7).
3. Use the session transcripts. Rejected: not ours to keep, too large, and they hold content.

## Consequences

- Built by the loop engineer as W1.18, after W1.13, on its own `claude/gates-*` branch.
- Review records grow by a few hundred bytes per push.
