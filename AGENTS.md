# builders-takeoff

Draft quantity take-offs for small UK building firms, made from drawings by Claude on the firm's own plan. Generic:
for any small firm, not one client. Private repo. Overview: [README](README.md).

## Read first

[Context](context/README.md), [architecture](architecture/ARCHITECTURE.md), [loop engineering](architecture/design/loop.md).
Then the [work plan](requirements/workplan.md) item you were given. **Before reading code, run
`python tools/where.py <topic>`**: it names the flow doc, doc sections, code lines, tests and ADRs for a topic. Search the [parking lot](requirements/parking-lot.md)
for your area. Next free number: `python tools/next_id.py adr|p|w`.

| To... | Read |
|---|---|
| Change the take-off layout or rules | `decisions/` (the draft take-off format ADR), `plugin/skills/draft-takeoff/` |
| Change the review file (schema, checks, views) | [review file design](architecture/design/review-file.md), `takeoff/` |
| Change a skill, agent or connector | [plugin/README.md](plugin/README.md) |
| Change a hook or check | [loop engineering](architecture/design/loop.md), `tools/gates.py` |
| Change code that has a flow doc | its doc in the same push ([flow map](architecture/flows.md)), or say `Docs: no change, because <reason>` in the commit |
| Change the evals (scorer, matcher, source check, runner) | [evals design](architecture/design/evals.md), `evals/` |
| Make a decision | `decisions/` (add an ADR; check the next free number) |

## Rules

1. **No firm's files in git.** Drawings, take-offs, prices and firm names never go in this repo. They stay in the
   firm's own storage. Test inputs are public council planning documents, referenced by council and reference only.
   The hook blocks drawing and document files (`.pdf`, `.dwg`, `.dxf`, images outside `architecture/img/`).
2. **NRM is RICS copyright.** Never in git. Never quote more than a short phrase to a user. Write our own rules in
   our own words, citing NRM by section number. The word-for-word copy lives in our private store (not in git).
3. **Drafts only.** A take-off is a draft for an estimator to check. Never send a price, a quote or an email.
4. **Never invent a quantity.** Every quantity has a source: drawing, page, and how it was measured. If the scale or
   a dimension is missing, it is a question, not a guess. Guesses are marked as guesses.
5. **No model on our server.** Plain code only on any server. Claude does the reading, on the firm's plan.
6. **No personal data.** No names of applicants, agents or clients in git or in answers' stored records.
7. **Secrets never printed.** Not in chat, logs or commits. Keys live in AWS Parameter Store.
8. **Plain English.** Short sentences, common words. Diagrams first (Mermaid), few words.
   **Replies to Florin: caveman style** (his ask, 4 Dec 2026, every session). Tiny words. No filler, no politeness. Facts, numbers, asks first. Example: "Fix done. Tests pass. Not live. Need: your yes to release." Code, commits and docs stay plain English. Never drop a fact, risk or ask to be short.
9. **Small steps.** The manager says what it will do and waits for a yes. Product and scope: Florin. Loop and
   engineering steps: Florin, or Victor (director) when Florin is away. The manager plans, briefs and reviews; it writes no code. Workers act on the manager's brief
   (item IDs) and report back. Team and review loop: [ADR 0005](decisions/0005-team-and-review-loop.md).
10. **Two environments, kept apart.** Ours (this repo, cloud sessions, our checks) builds the product. The firm's
    (their laptops, the Claude app, the plugin, their storage) uses it. Nothing from the firm's environment comes
    into ours without their consent and a decision record. See [ADR 0001](decisions/0001-scope-and-two-environments.md).

## How to do a work item

1. Spec and diagram first: C4 where it fits, minimal and visual, few words.  2. Code or skill.  3. Tests.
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
5. A skill or prompt changed: a new version file (`*.vN.md`), never edit a released one. Until "released" is defined
   (parking lot P12), edit `SKILL.md` and say what changed in the commit.

## Branches

Work on a branch. Fetch and merge the remote branch before every push. Florin merges into `main` until W1.22 lands; then Andrei merges a green pull request ([ADR 0011](decisions/0011-manager-merges-to-main.md)).

## Commands

```
uv sync                                # dev tools from uv.lock (ADR 0014; uv pinned in pyproject.toml)
uv run pytest -q
python tools/gates.py install          # git commit-msg hook for clones outside Claude Code
python tools/gates.py ci BASE..HEAD    # CI checks: every commit in the range, plus a review record
python tools/review.py [--model sonnet]  # headless review of your unpushed change (the push gate runs it)
pytest --live-review -k live           # one real headless review on a planted bug (costs a cent)
python tools/where.py <topic>          # where a topic lives: flow doc, sections, code lines, tests, ADRs
python tools/next_id.py adr|p|w [N]    # next free number
claude plugin validate ./plugin        # plugin check
python -m evals.run --golden FOLDER --dry-run   # evals on a golden folder outside the repo (W1.16)
```
