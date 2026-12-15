# builders-takeoff

> **SHIPPING NOW. Before any code, read [production/README.md](production/README.md) and work on its top open
> blocker.** Florin's order, 10 Dec 2026: ship the product to the first customer. Anything else waits for his yes.

Draft quantity take-offs for small UK building firms, made from drawings by Claude on the firm's own plan. Generic:
for any small firm, not one client. Public repo, open source under MIT ([ADR 0037](decisions/0037-open-source-under-mit.md)). Overview: [README](README.md).

## Read first

[Context](context/README.md), the [architecture map](architecture/README.md) (every design doc, and when to read
it), [loop engineering](architecture/design/loop.md). Then the [work plan](requirements/workplan.md) item you were
given. The route, cheap tests, rungs and scores: [the method](architecture/design/method.md). Search the
[parking lot](requirements/parking-lot.md) for your area.

**Parking lot rules ([ADR 0069](decisions/0069-parking-lot-priority-and-cap.md)):** every session starts with the top
open production blocker, then the top `ship` row (`python tools/parking.py`). Every new row needs a priority: `ship`,
`next` or `later` (the commit gate checks). At most 10 `ship` rows: one in means one done or moved down; Florin
approves the list. Weekly sweep: `python tools/parking.py --stale` rows move to Dropped unless someone argues for them. Next free number: `python tools/next_id.py adr|p|w`.

### where.py: run it first

**When:** before you read code, before any investigation, and as the first line of every brief you write. A hook
blocks your first edit in the repo until this session has run it once; every query is logged in
`.git/bt-where.log` ([loop](architecture/design/loop.md), "Where first"). Use the Bash tool. Every word must match;
fewer words find more.

```
python tools/where.py "inventory"
python tools/where.py "pair judge"
python tools/where.py rung
```

Real output (13 Dec), cut short:

```
$ python tools/where.py "pair judge"
## Start here
architecture/design/method.md
architecture/design/dictionary/stages/5-judge-compare.md
architecture/design/dictionary/stages/5-judge.md
## Flow docs
architecture/design/evals.md  Evals: the runner and scorer (W1.16)  covers: evals/
## Doc sections
architecture/design/method.md:188  ## The judge: pair judge headline, node judge view
## Code
evals/judge_flow.py:52-54  def judge_mode  The judge that made a judge-flow.json: 'node' when it says so, else 'pair' ...
evals/judge_flow.py:66-70  def pieces_of  The pair judge's matches; a node-judge file has none, and a reader that needs them refuses it.
## ADRs
decisions/0059-judge-joins-our-storey-lines.md  (proposed) 0059. Judge joins our storey lines for a firm line with no storey
```

**Then:**
1. Read the **Start here** files first, in order: the contract for the topic.
2. Read the **Flow docs** for the code you will touch: change that doc in the same commit as the code (the sync gate).
3. Open **Doc sections** and **Code** at the `path:line` given; read only those lines, not whole files.
4. Run the **Tests** named before and after your change. Check the **ADRs**: a new decision needs a new ADR.
5. "nothing found" or "... and N more": try a shorter or different word, or two words (`"wall runs"`).
6. In a brief, paste the command and the Start here and Flow docs lines, so the worker starts from the same place.

| To... | Read |
|---|---|
| Change the take-off layout or rules | `decisions/` (the draft take-off format ADR), `plugin/skills/draft-takeoff/` |
| Change the review file (schema, checks, views) | [review file design](architecture/design/review-file.md), `takeoff/` |
| Change a skill, agent or connector | [plugin/README.md](plugin/README.md) |
| Change a hook or check | [loop engineering](architecture/design/loop.md), `tools/gates.py` |
| Change code that has a flow doc | its doc in the same push ([flow map](architecture/flows.md)), or say `Docs: no change, because <reason>` in the commit |
| Change the evals (scorer, matcher, source check, runner) | [evals design](architecture/design/evals.md), `evals/` |
| Change the house route (inventory, house, draft) | [the method](architecture/design/method.md), ADR 0057, [dictionary contract](architecture/design/dictionary/README.md), `extract/` |
| Fix a lost firm line (pick, prove, close a cause) | [improvement loop](architecture/design/improvement-loop.md) (ADR 0084), `evals/findings/` |
| Score a change, read a baseline | "Measuring and scoring" below, [evals design](architecture/design/evals.md) |
| Work on the route (dictionary, inventory, house, draft, judge), cheap tests, rungs | [the method](architecture/design/method.md) first |
| See what was tried before (experiments, results, decisions) | [experiment log](requirements/overnight-results.md); evidence on the laptop under `~/bt-eval-runs/` |
| Pick or change a model (IDs, prices, effort) | the `claude-api` skill, not memory (it does not cover `claude -p` flags) |
| Make a decision | `decisions/` (add an ADR; check the next free number) |
| Name a thing, place a rule, or move code between stages | [domain model](architecture/design/domain-model.md) (contexts, glossary, aggregates; ADR 0068) |
| Change, loosen or judge a threshold or gate | [rules register](architecture/design/rules-register.md): its evidence first; update the row in the same commit |

## Rules

1. **No firm's files in git.** Drawings, take-offs, prices and firm names never go in this repo. They stay in the
   firm's own storage. Test inputs are public council planning documents, referenced by council and reference only.
   The hook blocks drawing and document files (`.pdf`, `.dwg`, `.dxf`, images outside `architecture/img/`).
   One exception, ADR 0034 (accepted): eval numbers from the golden sets, cleared by the firm: F-0xx ids, NRM codes,
   kinds, units, quantities, counts and hashes, for firm lines and ours, in `evals/baselines/` and in plan files
   and docs that report results. Never their text or the firm's name.
2. **NRM is RICS copyright.** Never in this (public) repo. Write our own rules in our own words, citing NRM by
   section number. The rule's NRM quote lives in the private repo `builders_takeoff_nrm`, keyed by that section number
   (ADR 0049); nothing else goes there. The customer's plugin zip bundles the quotes (the customer owns NRM).
3. **Drafts only.** A take-off is a draft for an estimator to check. Never send a price, a quote or an email.
4. **Never invent a quantity.** Every quantity has a source: drawing, page, and how it was measured. If the scale or
   a dimension is missing, it is a question, not a guess. Guesses are marked as guesses.
5. **No model on our server.** Plain code only on any server. Claude does the reading, on the firm's plan. Claude
   sessions (cloud or the firm's side) may read firm files from the `takeoff/` prefix in S3 (ADR 0042). Our own code
   calls no model API.
6. **No personal data.** No names of applicants, agents or clients in git or in answers' stored records.
7. **Secrets never printed.** Not in chat, logs or commits. Keys live in AWS Parameter Store.
8. **Plain English.** Short sentences, common words. Diagrams first (Mermaid), few words.
   **Replies to Florin: caveman style** (his ask, 4 Dec 2026, every session). Tiny words. No filler, no politeness. Facts, numbers, asks first. Example: "Fix done. Tests pass. Not live. Need: your yes to release." Code, commits and docs stay plain English. Never drop a fact, risk or ask to be short.
9. **Small steps.** The manager says what it will do and waits for a yes. Product and scope: Florin. Loop and
   engineering steps: Florin, or Victor (director) when Florin is away. The manager plans, briefs and reviews; it writes no code. Workers act on the manager's brief
   (item IDs) and report back. On a night run (`python tools/night.py`, [ADR 0039](decisions/0039-night-manager-decides-alone.md)) the manager decides alone and Florin reviews in the morning. Team and review loop: [ADR 0005](decisions/0005-team-and-review-loop.md).
10. **Two environments, kept apart.** Ours (this repo, cloud sessions, our checks) builds the product. The firm's
    (their laptops, the Claude app, the plugin, their storage) uses it. Nothing from the firm's environment comes
    into ours without their consent and a decision record. See [ADR 0001](decisions/0001-scope-and-two-environments.md).

## How to do a work item

1. Spec and diagram first: C4 where it fits, minimal and visual, few words. The design answers the five questions of
   the [code guidelines](architecture/design/code-guidelines.md) (layer, state and its validator, rules, names, one job).  2. Code or skill.  3. Tests.
4. Checks: `uv run pytest -q`.
5. Commit message starts with the item ID (`W1.2: ...`).  6. The manager reviews before it is merged. Every review
   ends in `ship` or `fix first`, nothing else.

Hooks enforce 1, 4 and 5, and every push also gets a headless review, verdict `ship` or `fix first`
([loop engineering](architecture/design/loop.md)). Blocked by a gate you cannot fix? Report `BLOCKED: <reason>`.

## Definition of done

1. Tests pass.
2. Diagrams and docs updated in the same commit.
3. Shortcuts go into the parking lot with a new, unique ID. When an item is done, remove its row. IDs are never reused.
4. A decision made or changed: a new ADR. Never rewrite an accepted one.
5. Which method rules (NRM sections) does this step apply? Say so in the commit, or why none.
6. A skill or prompt changed: a new version file (`*.vN.md`), never edit a released one. Until "released" is defined
   (parking lot P12), edit `SKILL.md` and say what changed in the commit.

## Measuring and scoring (ADR 0030; the method, 13 Dec)

**Read [the method](architecture/design/method.md) before any work on the house route or the evals.** It holds
today's route, the cheap tests, rungs, the headline score and the judge, with diagrams and links to every contract.

```mermaid
flowchart LR
    dict[("dictionary v2")] --> ks["Inventory<br/>(code: keyset)"] --> t{"test 1: complete vs drawings<br/>test 2: short circuit vs firm"}
    t -- "flat" --> house["house"] --> draft["draft v13"] --> judge["pair judge<br/>(node judge: a view)"]
    t -- "a fix moves it" --> ks
    judge --> ledger[("evals/scores.csv")] --> page["private page<br/>Take-off scores"]
    judge --> dd["deep dive by stage"] --> ks
```

1. **NRM 1 is the procedure.** Every take-off is measured to the NRM 1 rule cards. The golden take-offs are one firm,
   written by hand by several people, so their line style is a person's habit. Never fit a person's style.
   NRM 1's unit wins over the firm's unit; a second quantity goes in `also`.
2. **Drawings only.** We draft what the drawings show, and what they plainly imply. No usual items: the estimator
   adds them at review. **Line check, three classes** ([ADR 0079](decisions/0079-line-check-drawn-implied-not-shown.md),
   Florin 15 Dec): DRAWN (a page names or draws it: a dimensioned wall), IMPLIED (a page shows something that plainly
   needs it, by common sense: an identical upstairs room's walls; a drawn room's floor finish; making good after a
   drawn opening), NOT SHOWN (nothing on any page points to it: an extra garage). Drawings can be incomplete.
3. **Inventory before house.** The inventory (Scan -> Inventory -> House -> Draft -> Review file; code name `keyset`,
   [ADR 0078](decisions/0078-the-stage-is-named-inventory.md)): across all pages, per building, every item of work the
   drawings show, before anything is measured. It must pass the two cheap tests (plain-code completeness, then the short
   circuit) before houses run. The house refuses an inventory with a test 1 miss (exit 4) unless `--accept-test1` names
   each miss with a reason (W1.44). A full rung only when the cheap tests are flat.
4. **Golden set** (laptop, outside git): 16 cases. 8 work jobs (F-002, F-005, F-007, F-008, F-009, F-011, F-012,
   F-013), 3 holdout (F-003, F-006, F-010), 5 left out (no measured reference). Rungs run on 6 work jobs (F-002,
   F-007, F-008, F-009, F-011, F-012). The split is fixed (seed 20261203) and never redrawn; new jobs are added beside
   it. Never tune on the holdout; score it at milestones only.
5. **Ideal sets** are the firm's take-offs cleaned by fixed, logged rules: notes, zero lines, and items NRM 1 counts
   inside an element's rate (fixings boxes, mortar ingredients). Wording, splits and quantities stay as written.
   Every removal is logged on the laptop and shown to Florin before it counts. **The set we score against is the
   drawings-only set** built from the ideal set ([ADR 0073](decisions/0073-score-on-the-drawings-only-golden-set.md),
   `python -m evals.drawn_set`): only the firm lines of class drawn or implied; the rest removed, logged, and approved
   by Florin. Every scorer refuses any other golden folder.
6. **Scores: on the drawings-only set only** (Florin, 15 Dec). Scored set = drawn + implied lines; a NOT SHOWN
   firm line is not our miss. In doubt between implied and not shown: implied (ADR 0079).
   **Never quote, compare or report a full-set number**: it is not our score (the firm's take-offs were written at
   the end of delivery, not at the time of selling). **Scores are bands, by number only**
   ([ADR 0074](decisions/0074-scores-are-bands.md)): per firm line, |ours / firm - 1| on the count-once group
   totals: within 10%, within 25%, within 50% (cumulative), and the counts >50%, unit mismatch, not found. Never a
   word label ("right", "close", "wrong"): always the band with numbers, e.g. "within 25%: 29/46 = 63%". Money the
   same (his money within 10, 25, 50%). Target: 100% of lines and of money within 10%, across the work jobs
   (Florin, 15 Dec; [ADR 0083](decisions/0083-target-100-within-10.md)). The compare verdict is on within 10%. The pair judge, count once, gives the score; the node judge is a view. Means across jobs;
   the judge votes 3 times per new line and remembers (ADR 0032); work set and holdout apart.
7. **One change at a time (a rung).** Change one thing (an inventory, a house, a prompt, a rule, an ideal set), re-run
   the jobs **twice**, compare with `python -m evals.compare` (ADR 0033, ADR 0036: two drafts a side, a line covered
   only when both drafts cover it, a job worse only beyond its own measured noise): keep it only if McNemar on the
   firm lines says better (pooled p < 0.05, no job significantly worse), or it fixes a named failure and harms
   nothing. Never edit a prompt in place: a new `*.vN.md`. Say "not yet better", not "dropped".
8. **Deep dive after every rung**, by stage: inventory, house, measured wrong, draft, judge, not on drawings.
   Every bug it finds is reproduced in the technical golden set before or with its fix: a case that fails on the
   old code and passes on the new, no firm data, a row in the golden bug register
   ([ADR 0066](decisions/0066-every-golden-bug-gets-a-tech-golden-case.md), [tech golden](architecture/design/tech-golden.md)).
9. **Florin sees scores without the laptop.** After every ledger run, upload the new `scores.csv` to the private
   page "Take-off scores" (Data artifact) so it is current in chat and on the web.

## Standing rules from Florin (moved from the 13 Dec handover)

The handover's open work: the 3 failing tests, the lost-group guard and the routing of groups 9, 9.x and 13 are done
(commits dae1832, e370e51, 00be6ac; tech golden L3B, 5cf114e). Finishing rung 6 is parking lot P163 (the review
diff leaves the parking lot out, so it is named here).

- The manager owns git, gates, ADR numbers and merges; never ask Florin about them. Florin pushes to `main`.
- Never ask BOK for more; Florin runs the BOK session himself.
- Deep-dive review (estimator-style) after each design and each rung: pass or rework.
- Plan docs in sync: diagram, facts and steps tables updated with every log row.
- Release tags name the library: `takeoff-house-api-vX.Y.Z`.
- Archive sessions as soon as their work is merged.
- Reviews use sonnet, never haiku (Florin, 14 Dec; ADR 0065 and the code change are on `claude/gates-guidelines`,
  waiting for the merge to `main`).

## Cloud sessions and S3 (14 Dec)

Firm files for the evals live in `s3://builders-estimate-jobs-090536882862/takeoff/` (ADR 0041, 0042): `bt-ideal/`
(the ideal sets), `drawings/`, `bt-eval-runs/`. The cloud copy is as of 8 and 9 Dec until the laptop syncs again.
A cloud session logs in with `aws login --remote --region eu-west-2` (the person opens the link and pastes the code;
12 hours); the cloud environment `builders_takeoff` allows the AWS sign-in hosts. Read only unless Florin says.

## Branches

Work on a branch. Fetch and merge the remote branch before every push. Florin merges into `main` until W1.22 lands; then Andrei merges a green pull request ([ADR 0011](decisions/0011-manager-merges-to-main.md)).

## Commands

```
uv sync                                # dev tools from uv.lock (ADR 0014; uv pinned in pyproject.toml)
uv run pytest -q
python tools/gates.py install          # git commit-msg hook for clones outside Claude Code
python tools/gates.py ci BASE..HEAD    # CI checks: every commit in the range, plus a review record
python tools/review.py [--model sonnet]  # headless review of your unpushed change (the push gate runs it)
pytest -m live                          # one real headless review on a planted bug (costs a cent; opt-in)
python tools/where.py <topic>          # where a topic lives: flow doc, sections, code lines, tests, ADRs
python tools/next_id.py adr|p|w [N]    # next free number
python tools/parking.py [--stale]      # the ship list in order; --stale: later rows unchanged 4 weeks
python tools/night.py [--until HH:MM]  # night run on the laptop until a STOP file: manager decides alone (ADR 0039, 0040)
claude plugin validate ./plugin        # plugin check
python -m evals.run --golden FOLDER --dry-run   # evals on a golden folder outside the repo (W1.16)
python -m extract.keyset OUT --job F-0xx          # inventory (code name keyset), checked and frozen (ADR 0057, 0078)
python -m extract.fillcheck OUT --job F-0xx        # test 1: inventory complete vs the drawings (plain code)
python -m evals.drawing_tags --golden IDEAL --build DICT_RUN --keysets KS_ROOT --jobs ...   # test 2: short circuit, named exact, same unit
python -m evals.judge_flow ...                     # pair judge, count once: the headline (method.md)
python -m evals.judge_node --golden IDEAL --runs RUN [RUN ...]   # node judge: a view (ADR 0056)
python -m extract.draft OUT --run RUN --job F-0xx --review    # older: draft v5 from a built house (ADR 0030)
python -m evals.judge_nrm --golden IDEAL --runs RUN [RUN ...] --label TEXT   # older: judge v2 (ADR 0032), the coverage series
python -m evals.ledger [--label TEXT] [--set work|holdout]   # the score table
python -m evals.compare --golden IDEAL --a RUN [RUN ...] --b RUN [RUN ...]   # before vs after: McNemar, split-aware quantities
python -m evals.totals --golden IDEAL --runs RUN [RUN ...] [--label TEXT]   # final sums by job, NRM group, element; no model
```
