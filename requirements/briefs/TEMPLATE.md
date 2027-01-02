# Brief <item ID>: <short title>

Copy this file to `requirements/briefs/<item ID>.md`. Keep it under a page. It is the hand-off: part 1 of
[the task contract](../../AGENTS.md). The developer checks every heading before any code, and asks the manager if one is missing.

- **It must stand on its own.** The developer starts in a new container: no memory, no scratch files, no AWS login.
- **The first message states the role** ("You are a developer, your job is ...") and carries this brief or names it.
  Private locations (test drawings, take-off outputs) go in that message, never here.
- **Short tasks stay short.** A docs-only or gates task may answer "none, because ..." under Inputs, Method, and Marks and
  evaluation. A docs-only task may do so under Principles too; a gates task may not, because it changes code and the
  commit gate wants a principle by number.

## Goal, and why
One or two sentences: what changes for the user or for us. Then why now.

## Role, branch and hand-over
- Role: developer (or reviewer), and any rule on independence (for example: the reviewer uses a different prompt and never
  reads the developer's outputs).
- Your branch: `claude/<role>-<item-id>` (gates work: `claude/gates-<item-id>`).
- You push to your branch only and open a PR to `main`. The manager verifies and merges it; Florin merges a PR that
  changes the checks (gates, hooks, review, CI) or the drawing reader's core.

## Read first
The files you need, in order. Usually AGENTS.md, then 2-4 named files.

## Principles that apply
Name by number the ones this task must keep, and say in a sentence how ([the list](../../architecture/ARCHITECTURE.md#principles)).
The developer checks and completes this before any code; a code commit without it is refused, and the review checks it is true.
- Principle <number>: <how this task keeps it>.

## In scope
What you make and where it goes. Anything from a real job goes outside the repo. Values in drawn cases are invented,
never copied from a sheet.

## Out of scope
What not to touch.

## Inputs, and how you reach them
Each input and where it is: a repo path, an S3 prefix, or "in your first message". Say if an AWS login is needed and who
gives it. Never "from the last session".

## Design first
Designs are the source of truth; ADRs are history.
A change edits its design page, then the code ([ADR 0096](../../decisions/0096-architecture-on-top-designs-hold-the-how.md):
ADRs hold the why, designs hold the how; top page [ARCHITECTURE.md](../../architecture/ARCHITECTURE.md)). Design page
sections, in this order (leave out what does not apply, never reorder): purpose; where it sits; interface; runtime
flow; data; states; rules and tolerances; tests that prove each rule; code map.

## What the person sees
Only for a piece that changes a question, an answer or the first sheet; else "nothing". The commonest cause of work done twice was a wrong guess of what an answer means for what nobody spoke of (#630). So, before any code:
- A table: each answer that can be given, and none at all; what it does; **what it means for everything not spoken of**.
- Of each answer: does a fuller one give less than "I don't know"? Then it is wrong (P1481).
- The page of one real house, before and after, in words: the manager or the runner gives the "before". Nothing of a firm's in git: then it goes in a message.
- Before the merge somebody who did not write it reads one real draft whole, and says which sentence is not true there.

## Method
Which method rules (NRM sections) does this step apply? Name them, or say why none.

## Marks and evaluation
Fixed before the work and pushed before the first run ([the eval standard](../../architecture/design/evals-standard.md)). Or one
line: "No score can change, because ...".
- **Who has the problem**: <n> jobs, <n> floors, and how they were counted.
- **What it is worth**: how many real jobs show the fault, and how many m2 or metres it moves on them, or "not counted". A piece that moves no number says what it is for instead.
- **Guard**: can it move a room, a wall, a door or a doubt? Then [the replay](../../architecture/design/testing.md#the-replay) runs before the merge, and the PR says of each move whether it was meant.
- **A quantity that is new**: what is in it that should not be, on a semi, a terrace, a flat, a house with a porch? Each answer is counted on real jobs, or told on the line.
- **A doubt that goes**: which quantities does it alone keep "In doubt"? Each of them needs a doubt of its own first, or it looks sure and may be wrong.
- **Eval**: <which steps, and with what command>.
- **Decision rule**: <what result means keep, drop, or stop>.
- **Marks**, as numbers (an amount: [net and gross](../../architecture/design/evals-standard.md#what-we-measure)): <what, how much, on which floors>.
- **Each mark says, before the run** ([why](../../architecture/design/loop.md#what-a-missed-mark-means)):
  1. where its number comes from: a count on real jobs, what it costs in money, or "a guess";
  2. what a miss means: **STOPS** the merge, or **TOLD**, and the ticket that follows. What the change brings or makes bigger of these always
     STOPS, even with a guessed number: a silent wrong number, something lost, a room or a wall moved that was not meant to, private data, a red test.
     At most three others stop, and none that is a guess;
  3. for a count under about 30 things: what a miss by one means, as one house moves it.
- **Compared on**: <jobs and floors>, before and after, two readings a side.
- **Known**: <jobs and floors this was built on, or that the builder has seen>. **Fresh**: <the rest, or none>.

## Done means (testable)
1. ...
2. **Measuring work**: which of [the five rules](../../architecture/design/measurements.md#five-rules) this brief brings to "yes", and which stay "no"; the table's row changes in the same commit. Never call it done with one missing.
3. All four parts of the task contract hold: tested, evaluated or "no score can change", docs and diagrams in the same
   commit, shortcuts in the parking lot with new IDs.

## When to stop
The point where this piece ends, and what ends it early (a mark missed after <n> tries). **Always: a stop at 15 commits, or after two review rounds with new holes in one part.** Then the
architect and the product owner choose: cut it, a ticket of its own, or a known limit on ticket 468. What always STOPS a merge (Marks, point 2)
is never cut this way, on any drawing: it is mended or taken out, or for a number the tool says that it is in doubt. Nothing private goes on a ticket. Stuck: say
`BLOCKED: <reason>` and stop.

## Report
Send to the manager (session id given in your first message), plain English: what changed (commits, PR); tests; the
[verdict](../../architecture/design/evals-standard.md#better-or-worse) (better, worse, not proven), net and gross by house, per job, known and fresh floors apart; what was not run and why; what is left; questions.
