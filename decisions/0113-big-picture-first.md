# 0113. Big picture first: the design is opened before an edit, a commit or a worker

Date: 2026-12-26. Status: **accepted for the proposal below** (Florin, 26 Dec 2026, to the manager: "Perfect, let's do
that"); the details under "Details" are **proposed**, for Florin to accept with the pull request. Briefs W4.2, W4.2b.
Design: [loop](../architecture/design/loop.md#big-picture-first-w42).

What Florin said yes to: "Every session starts with the big picture and these principles in front of it. Edits and
hiring stay blocked until the architecture page and the right design page have been opened. Each developer would also
have to state the principles that apply to their task before coding."

```mermaid
flowchart LR
    s["session or<br/>helper agent"] --> o["opens ARCHITECTURE.md<br/>and the design page"] --> p["brief names the<br/>principles that apply"] --> w["edits, commits,<br/>starts workers"]
    s -. "without opening them" .-> x["blocked"]
```

## Context

Florin could not tell from the manager's reports that the design was understood. The gate asked for one `where.py`
query per session, and the manager had passed it with a search on "work plan". Edits made through the shell and
starting workers were not covered at all.

## Details (proposed)

1. The principles are one list of at most 8 in [ARCHITECTURE.md](../architecture/ARCHITECTURE.md#principles), each linked to
   the design it comes from. SessionStart prints it with the route in one line.
2. An edit or a commit needs ARCHITECTURE.md and the page `flows.md` maps to each file. Starting a worker needs
   ARCHITECTURE.md, `bim.md` and `bim-model.md`; read-only helpers are free. A helper agent opens the pages itself.
   A commit goes in its own call: beside a change of folder it is refused, since a `cd` cannot be followed safely.
3. Taking the note of a page opened never blocks, so nobody is locked out of reading.
4. A code commit needs its item's brief to name a principle by number and how the task keeps it. Briefs on `main`
   before this lands are exempt. The push review checks that the statement is true of the diff.
5. The `where.py` rule stays. Nothing is loosened.

## Options and cost

| Option | Cost | Why not, or why |
|---|---|---|
| Print the principles only | none | text at the start is easy to pass over; nothing stops an edit |
| A quiz answered by the session | a model call to judge it | the gate is plain code, and a session can write a fluent wrong answer |
| **Chosen: pages opened, principles in the brief, checked by the review** | two or three reads per session and per helper agent; under a second per edit or commit | a real stop, in plain code |

## Consequences

- **It proves a page was opened, not that it was understood.** A session can open a page and ignore it. The brief's
  lines, the push review and the manager's reading of the diff are what test understanding.
- Work on a parking-lot item (`P..`) that changes code needs a brief too.
- Open branches whose briefs are not on `main` when this lands must add the section once they take `main` in.
- Not covered: a worker started by a scheduled task or by `claude -p` in the shell (P261).
