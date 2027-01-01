# Loop engineering

> Where am I: [architecture](../ARCHITECTURE.md) → **loop**.

How the work is done: who decides, who builds, and the checks on the way. The same pattern as planning-harvest,
smaller.

## Who does what

```mermaid
flowchart LR
    f <--> po["Product owner<br/>orders the tickets,<br/>closes them once checked"] <--> m
    f["Florin<br/>decides, says yes"] <--> m["Manager session<br/>plans, briefs, checks, merges,<br/>archives; no product code"]
    m -->|"first message:<br/>role and brief"| s["Developer: its own session,<br/>a fresh container;<br/>one piece, then stops"]
    m -->|"asks for a check"| rv["Reviewer<br/>checks work it did not write,<br/>changes nothing"]
    s -->|"report, or BLOCKED"| m
    rv -->|"verdict"| m
    s -.->|"short look-up or check"| fk["Sub-agent<br/>inside a session"]
    m -.->|"short look-up or check"| fk
    s --> b[("branch")]
    m -->|"plans, briefs"| b
    b -->|"PR into main"| g{"changes .github/,<br/>a gate file or<br/>the reader core?"}
    g -- "no: verified,<br/>checks green, review ship" --> mm["manager merges<br/>(ADR 0011)"] --> main[("main")]
    g -- yes --> fm["Florin merges"] --> main
```

**How work reaches `main`** (one story, the same in [AGENTS.md](../../AGENTS.md)): work goes on a `claude/*` branch,
then a pull request into `main`. The manager merges a PR once it has verified it ([the loop](#the-loop-for-one-work-item), part 4).
A PR that changes the checks themselves (`.github/` or a gate file), or the drawing reader's core
(`bim/reader/core/`, `tools/layers.json`; [the layer gates](testing.md#gates-that-enforce-the-layers)), is merged by Florin. There is no integration
branch. After the merge, CI deletes the head branch.

**Roles** ([ADR 0117](../../decisions/0117-three-roles-developers-are-separate-sessions.md)). How a session knows its
role, and the table of who talks to whom, does what, never does what: [AGENTS.md, Your role](../../AGENTS.md). What the
table does not say:

- **Florin** owns decisions. The manager says what it will do in a few lines and waits for a yes.
- **Standing words from Florin.** Nobody at either firm sees a list until we have something functional (26 Dec 2026;
  [ADR 0116](../../decisions/0116-what-functional-means-and-one-loop-for-every-piece.md)): do not ask him for estimator time before that.
  Developers may push finished work to new branches of their own and open a pull request for each (27 Dec). A guess may steer; only facts
  stop work: a wrong number with no flag, a failing test, firm data at risk (27 Dec, his point in the manager's words).
- **Product owner**: keeps [the one list of tickets](https://github.com/florinmarcus/builders_takeoff/issues), in GitHub issues, sets their order, and closes a ticket once it is proved on `main`: merged is not closed. It tests after the merge, the day's merges in one group, at least once a day ([the life of a ticket](../../requirements/epics.md#the-life-of-a-ticket)). It writes no product code and does not merge. Only Florin makes a session the product owner, in person or by the one prompt that lets the manager start it ([start the team](../../requirements/start.md)).
- **Architect**: an outside adviser to Florin on direction and design. It writes no code and does not merge. Made as the product owner is; its card, and what it looks for, are on the same page.
- **Manager**: gives a ticket its number and brief, and reports it done with proof. It keeps the grid in the [work plan](../../requirements/workplan.md). It starts each developer as a separate session,
  with the role and the brief in the first message, and archives that session once its work is merged.
- **Developer**: a separate session, not a sub-agent of the manager. Its report says what changed, the tests, what is
  left. Its container starts fresh: no memory, no scratch files and no AWS login from earlier sessions. So **a brief must
  stand on its own**: every input is in git, in S3 or in the first message, and it says if an AWS login is needed.
- **Reviewer**: a session or a sub-agent that did not write the work. The headless review in the push gate is one too.
  A fresh-eyes reviewer is given less than the table says: the goal in place of the brief, and no report ([verify](#the-loop-for-one-work-item)).
- **Sub-agent** (also called a helper agent or a fork): still fine inside any session for a short look-up or check: web
  research, searching stored documents, a blind review. It does not build a piece. Whoever started it checks its answer
  before use.
- **Written rules only**: no gate knows a session's role. [The merge gate](gates.md#the-gates) checks the PR, not who merges it.
- **One name a role.** Older briefs, records and gate messages say "worker", "stream session", "tester" or "loop engineer":
  read developer; in a gate message "start a worker" means starting any session or sub-agent.
- **The answer-key builder is not a role here.** It is a restricted AWS login ([evals](evals.md), "Who reads what"). Being
  a developer does not give it by itself.
- All sessions run in the cloud or on Florin's laptop. Nothing runs on a firm's laptop yet (the old plugin was removed, ADR 0095).

## The loop for one work item

One loop, four parts: the task contract. Its rules are in [AGENTS.md, The task contract](../../AGENTS.md); this is the
picture, and the rest of the rules, for each part. Why:
[ADR 0119](../../decisions/0119-the-task-contract.md). Diamonds named "gate" are code; the others are people or sessions
keeping a written rule.

```mermaid
flowchart TD
    subgraph h["1. HAND-OFF: manager"]
        b["brief, from the template"] --> rd{"developer: does it answer<br/>every heading of the template?"}
        rd -- "no: ask" --> b
    end
    subgraph d["2. DEVELOP: developer"]
        dp["design page"] --> red["a small drawn case<br/>that fails"] --> c["code, one change"]
    end
    subgraph t["3. TEST AND EVALUATE: developer"]
        te["test: uv run pytest -q,<br/>all of it"] --> can{"can it alter what the<br/>drawing reader finds?"}
        can -- yes --> ev["evaluate, five steps, stop at<br/>the first failure: count who has it;<br/>made-up drawings; 3 floors of 3 jobs;<br/>all known floors; a job never seen<br/>(milestones only)"]
        can -- "no" --> no["say why no score can change,<br/>or show the output is identical"]
    end
    subgraph p["PUSH: the gates"]
        cm{"git commit gate:<br/>item ID, blocked files,<br/>secrets, gate files,<br/>parking-lot priority,<br/>pages opened,<br/>principles in the brief"} --> pu{"git push gate:<br/>push alone in its call,<br/>HEAD only,<br/>commit checks,<br/>sync: pictures, docs"}
        pu --> wt["worktree at HEAD:<br/>pytest 1200 s,<br/>parallel (xdist);<br/>gate tests only if<br/>a gate file changed"]
        wt --> rv{"review gate: tools/review.py<br/>claude -p, 240 s<br/>ship?"}
        rv -- ship --> rec["commit reviews/&lt;tree&gt;.json"] --> ci["PR; CI: gates.py ci<br/>same checks + record"]
    end
    subgraph v["4. VERIFY: manager"]
        fr{"changes what the reader finds,<br/>a number, or how we score?"} -- "yes, once per task" --> fe["fresh eyes: a separate reviewer;<br/>goal, design page, code only"]
        fe -- findings with proof --> ru{"manager rules on each:<br/>fix now, park, reject"}
        rp["reads the report, the diff<br/>and the evaluation"] --> ok{"part 4 holds?"}
        fr -- "no, or already had it" --> rp
        ru -- "none to fix now" --> rp
        ok -- yes --> mg{"merge gate:<br/>test, actionlint green,<br/>head record ship<br/>(or skipped)"}
        mg -- yes --> dn["merged: grid updated,<br/>session archived, reported done<br/>to the product owner, Florin told"]
    end
    rd -- yes --> dp
    c --> te
    ev -- "a step fails, or worse,<br/>and it can be mended: back" --> c
    ev -- "a mark set beforehand is missed<br/>on real floors, and would stop the piece" --> look{"Florin looks at the failing cases,<br/>one picture at a time:<br/>whose error is it?"}
    look -- "ours: back, or stop" --> c
    look -- "the count's, or the measuring rule's:<br/>put that right, count both sides again" --> ev
    look -- "the mark's: the miss stands,<br/>a better mark in the next brief" --> b
    ev -- "verdict, or not run and why" --> cm
    no --> cm
    ci -- report --> fr
    ru -- "fix now: developer,<br/>once" --> c
    rv -- "fix first: a wrong number,<br/>lost data, a leak or a crash" --> c
    ok -- "no: back" --> c
    ok -- "a fix now still open:<br/>stop, new brief" --> b
    ok -- "not evaluated yet:<br/>manager arranges it" --> ev
```

A gate that says no blocks with its reason; the developer mends it, or reports `BLOCKED: <reason>`. Commits are made all
the way along; the picture shows the last one.

**Hand-off.**
- The first message states the role and carries the brief or names it. [The template](../../requirements/briefs/TEMPLATE.md)
  is part 1 in full. A docs-only task answers some with "none, because ...".
- The brief says how many jobs and floors have the problem (step 1 of evaluate), so nobody builds for one drawing without
  knowing it.
- The eval, the marks and the decision rule come first, in a pushed commit, so the public order shows they were not fitted to the result.
- **Work over an hour old is pushed**, ready or not: to a branch `claude/saved-<item ID>`, which is never merged and never reviewed. A container can go at any time, and takes with it what was not pushed.
- "Seen" means a job or floor whose drawings, readings or scores the builder used or looked at before the work. Its result
  is reported as known, never as blind. The holdout is not touched ([evals](evals.md)).

<a id="what-a-missed-mark-means"></a>
**What a missed mark means is said before the run** (1 Jan 2027: four marks were missed by a hair in one night, each let through for a fair reason, and several of their numbers were set by feel). Each mark [in the brief](../../requirements/briefs/TEMPLATE.md) is one of two kinds:

| Kind | For what | Missed |
|---|---|---|
| **STOPS** | always, even where its number is a guess, what **the change brings or makes bigger**: a silent wrong number; something lost; a room or a wall that moved and was not meant to; private data; a red test. Besides these a brief may name at most three of its own, none of them a guess | no merge. Florin alone lets it through. For a silent wrong number, private data and a red test the team does not ask to be let through: it is mended, or taken out, or, for a number, the tool says that it is in doubt |
| **TOLD** | the rest, such as how many questions a house gets or how handy a tool is | it merges, the miss stays written as missed, with its ticket |

- After the run neither the number nor the kind changes.
- A wrong or missing number that stood on `main` before the change does not stop it: it goes to the known faults (ticket 468) with what it is worth, a silent one first. Not so for private data or a secret found on `main`, and a red `main`: private data or a secret is written on no ticket or other public page; the session stops and tells the manager, who tells Florin at once, so that it can be taken out. A red `main` is mended before the next merge.
- **The mark a piece was made for** is a STOPS where its number has a reason. Where its number is a guess, or the brief did not say, a miss goes to the product owner before the merge, with what the piece does all the same (W1.511 named 1 wall of 4, and they heard of it after).
- The product owner counts the misses that were told. Three of one kind: the thing itself is looked at, not the mark.

**Is it worth it?** Before a mend that takes over half an hour, the developer answers four questions and tells the manager (Florin, 31 Dec 2026: good enough, with the known faults written down):
1. Was it seen on a real job? Never seen: a parking row, no more, unless a usual drawing would give a silent wrong number.
2. What does it cost on the whole house: how likely it is, times the money? One door is small; an outside wall is not.
3. Is it silent? A wrong number that says nothing goes first.
4. Can the tool say "I did not read this" instead? Often that is the mend.

Seen on a real house and not mended: it goes on the list of known faults (ticket 468). Two rounds that each bring new holes in the same part: cut the part out, or ask the architect.
Never traded for time: no silent wrong number, no made-up quantity, private files kept private, honest scores, `main` green.

**Develop.** For a miss on a real plan, the failing small case is a flavour: [testing](testing.md).

**Test.** The drawing reader's PDF tests need the `bim` group (`uv sync --group bim`). Without it they skip and your own run is
still green; the push gate leaves them out too, and says how many; in CI, which installs it, a test left out for a missing tool [fails](gates.md#no-test-is-left-out-for-a-missing-tool-w1473). Tests
marked `bim` are left out by default, there too: `uv run pytest -q -m bim` (about 9 minutes with `-n 4`). They
fetch a public file once, so on a new machine run `tests/test_bim_plans.py` alone first: several workers fetching it together can fail.

**Evaluate.** Tests run on drawings made by code. They cannot say whether real drawings are read better.
- What counts: a change to a finder, a habit, the resolver, a rule or tolerance, a prompt, a model setting, a tool, or a step
  the AI labels in. If in doubt, it counts. A change to docs, gates or a scorer does not alter what is found: say so in one line.
- **Five steps, cheapest first; stop at the first failure.** In full: [the eval standard](evals-standard.md).

  | Step | What |
  |---|---|
  | 1 | count who has the problem: jobs and floors. One job only: allowed, labelled "helps one job only" |
  | 2 | made-up drawings |
  | 3 | three floors from three jobs: one with the problem, two without |
  | 4 | all known floors, `python -m evals.reader_compare`, two readings a side |
  | 5 | a job never seen: milestones only |
- <a id="florin-looks-first"></a>**A missed mark goes to Florin before the piece is stopped** ([ADR 0156](../../decisions/0156-florin-looks-before-a-missed-mark-stops-a-piece.md)). Only a mark on real floors, missed after the mending the brief allows; a made-up drawing that
  fails goes straight back to the code. The developer sends the
  manager the failing cases, worst first, at most ten: sheet and page, the place on the paper, what the count says, what we say, the cause. The manager shows them to Florin one at a
  time: the plain drawing first, then the count's answer and ours. Florin's answer is a human label: it says whose the error is. Ours: back to the code, or stop. The count's, or the [measuring rule](measuring.md)'s: that is
  put right, and both sides are counted again against the same mark. The mark's: the miss stands, and a better mark goes into the next brief. The mark and the decision rule never move for the piece in hand. The branch waits, other work goes on. Never a holdout or a blind set.
- **Three verdicts: better, worse, not proven**, by [the gross of each house](evals-standard.md#better-or-worse). "Not proven" comes with its reason. Such a change is kept only if it fixes a known, named fault and harms nothing, and it is labelled so.
- On known floors the tool says "better on known floors: helps us decide, not proof". Report it in those words, in the order the
  tool prints, with every floor that got worse.
- It must help on a second job. If not, the result says "helps one job only".
- Output identical, before and after: no eval is needed. Show that it is identical.
- A change to a draft take-off is
  judged by `evals.compare` instead ([one change at a time](evals.md#one-change-at-a-time-a-rung)).
- A new container has no readings and no AWS login. Then the report says "not evaluated" and why. The PR may be open, but
  the manager does not merge it until the comparison has been run.
- Code changed after the comparison: test and compare again.

**Verify.** The manager reads for what no gate can see: is the claim wider than the jobs it was run on, do the totals add
up, would the tests fail with the change taken out. A push that changes only the work plan or the parking lot has the
record `skipped` in place of `ship`; that is enough.

**Fresh eyes** (part of verify). A new look at the code by someone who has not been told what to think of it, and an end
to it by count, so it cannot go round for ever.
- **When**: once per task, for a change to what the drawing reader finds, to a number, or to how we score. Not for
  documents only.
- **Who**: a separate reviewer session, started by the manager after the push review says `ship`. It gets the goal, the
  design page and the code. It does not get the developer's report, the PR text or the earlier review records, and is
  told not to open them.
- **May**: run code and tests, and write scratch cases outside the repo. It changes nothing in the branch.
- **Three questions**: is it wrong (show it)? Does the evaluation carry the claim (jobs, floors, noise, known or fresh)? What
  has nobody looked at (blind spots)? For the second, the manager gives it the claim and the comparison's own output, not
  the developer's words about them.
- **A finding counts only with proof**: a failing example, a wrong number, or the line and the rule it breaks. Anything else
  is a note.
- **It ends**: the manager rules on each finding: fix now, park, or reject with a reason. The developer fixes once. The
  ordinary push review and the manager check the fix. There is no second fresh review. A "fix now" still open after
  that: stop, and a new brief.
- The push review is automatic and reads only. It stops a change only for a wrong number, lost data, a leak or a crash; the rest are remarks on a list, which the manager reads before a merge ([gates](gates.md#the-gates)).

## The gates

What each one checks, and how: [the gates](gates.md). Stopped by one? Its message says what to do; the whole rule is here:

| Stopped at | Read |
|---|---|
| your first edit: "has not run tools/where.py yet" | [Where first](gates.md#where-first-wherepy-logged-and-enforced-w134) |
| <a id="big-picture-first-w42"></a>an edit, a commit or a new session: pages not opened; a brief that names no principle | [Big picture first](gates.md#big-picture-first-w42) |
| <a id="specs-and-the-sync-gate-w112"></a>a push: code changed and its doc did not | [the sync gate](gates.md#specs-and-the-sync-gate-w112) |
| a commit message, a blocked file, a push, a review, CI, a merge | [the list](gates.md#the-gates) |
| every call, with an error in `gates.py` | [when a gate is broken](gates.md#when-a-gate-is-broken) |

## Parking lot: priority, ship cap, weekly sweep (W1.37, ADR 0069)

Florin, 14 Dec: the parking lot was a pile (135 open rows, none ranked). Now every row is ranked and the manager knows
what to plan next.

```mermaid
flowchart LR
    s(["manager plans<br/>the next piece"]) --> t["top ship row<br/>python tools/parking.py"]
    r["new parking-lot row"] --> g{"commit gate:<br/>priority set?<br/>ship rows at most 10?"}
    g -- no --> x["refused, reason"]
    w["weekly: parking.py --stale<br/>later rows unchanged 4 weeks"] --> d["Dropped section,<br/>unless someone argues"]
```

- **Priorities**: `ship` (first customer), `next` (score work), `later` (no rush). Stale or superseded rows move to
  the Dropped section with a reason and date; done rows are removed. IDs are never reused.
- **Ship cap**: 10, in order, most important first. One in means one done or moved down. Florin approves the list.
- **What to do next**: a developer does the brief it was given, nothing else. The manager plans from the top `ship` row.
- **Weekly sweep**: `python tools/parking.py --stale [--weeks N]` reads git blame dates of each `later` row's line;
  commits listed in `.git-blame-ignore-revs` (a whole-table reformat) are skipped so they do not reset the clock.
- **Transition (W1.40)**: the push gate and CI judge a commit's parking lot only if it, or its first parent's, has
  the Priority column (`parking_judged`). A commit on a base older than W1.37, old format on both sides, passes, so an
  old branch can still merge; the merge commit that brings it onto the new format is judged in full.
- **Code**: `parking_rows` and `parking_problem` in `tools/gates.py` (commit hook, push gate and CI);
  `tools/parking.py` (ship list, stale sweep). Tests: `tests/test_gates.py` (gate), `tests/test_parking.py` (tool,
  and the real file passes, ship rows first).

## Rungs and deep dives (the evals loop)

The evaluate step above judges the drawing reader; the evals loop decides whether a change to the take-off is better. It lives in
[evals](evals.md): a rung (one change, two drafts, the gross of each house), then a deep dive by stage, whose findings brief the next
fix; every bug a run finds gets a technical golden case first. Never edit a prompt in place: each change is a new `*.vN.md`.

Shortcuts in this set-up are in the [parking lot](../../requirements/parking-lot.md).
