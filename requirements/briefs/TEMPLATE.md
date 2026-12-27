# Brief <item ID>: <short title>

Copy this file to `requirements/briefs/<item ID>.md`. Keep it under a page. Private locations (test drawings,
take-off outputs) never go here: the manager gives them in the session's first message.

A brief stands on its own: the session that builds it starts fresh, with no memory, files or AWS login from an earlier one.
Every input is in git, in S3 or in the first message, and the brief says if an AWS login is needed. The first message states the
role ("You are a developer, your job is ..."; [AGENTS.md, Your role](../../AGENTS.md)).

## Goal
One or two sentences: what changes for the user or for us.

## Branch and hand-over
- Your branch: `claude/<role>-<item-id>` (gates work: `claude/gates-<item-id>`).
- Your session: role, model, and any rule on independence (for example: the tester uses a different prompt and never
  reads the builder's outputs).
- You push to your branch only and open a PR to `main`. The manager merges a PR that is green and has a `ship`
  push review; Florin merges a PR that changes the checks (gates, hooks, review, CI).

## Read first
The files you need, in order. Usually AGENTS.md, then 2-4 named files.

## Principles that apply
Name by number the ones this task must keep, and say in a sentence how ([the list](../../architecture/ARCHITECTURE.md#principles)).
The worker checks and completes this before any code; a code commit without it is refused, and the review checks it is true.
- Principle <number>: <how this task keeps it>.

## Inputs
What you get and where it is (repo paths; private paths only "as given in your first message").

## Outputs
What you make and where it goes. Anything from a real job goes outside the repo. Values in drawn cases are invented, never copied from a sheet.

## Out of scope
What not to touch.

## Design first
Designs are the source of truth; ADRs are history.
A change edits its design page, then the code ([ADR 0096](../../decisions/0096-architecture-on-top-designs-hold-the-how.md):
ADRs hold the why, designs hold the how; top page [ARCHITECTURE.md](../../architecture/ARCHITECTURE.md)). Design page
sections, in this order (leave out what does not apply, never reorder): purpose; where it sits; interface; runtime
flow; data; states; rules and tolerances; tests that prove each rule; code map.

## Method
Which method rules (NRM sections) does this step apply? Name them, or say why none.

## Done means (testable)
1. ...
2. A change to what the drawing reader finds: the verdict of `python -m evals.reader_compare`, two readings a side
   ([how](../../architecture/design/evals.md#reader-compare)), and, if kept without "better", its words "not proved on more than
   n floors of m jobs". Else the words "no score can change, because ...".
3. Tests pass; docs and diagrams updated in the same commit; shortcuts in the parking lot with new IDs.

## Report
Send to the manager (session id given in your first message), plain English:
what changed (commits), tests, what is left, questions. If stuck, say `BLOCKED: <reason>` and stop.
