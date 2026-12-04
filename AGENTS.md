# builders-takeoff

Draft quantity take-offs for small UK building firms, made from drawings by Claude on the firm's own plan. Generic:
for any small firm, not one client. Private repo. Overview: [README](README.md).

## Read first

[Context](context/README.md), [architecture](architecture/ARCHITECTURE.md), [loop engineering](architecture/design/loop.md).
Then the [work plan](requirements/workplan.md) item you were given. Search the [parking lot](requirements/parking-lot.md)
for your area. Next free number: `python tools/next_id.py adr|p|w`.

| To... | Read |
|---|---|
| Change the take-off layout or rules | `decisions/` (the draft take-off format ADR), `plugin/skills/draft-takeoff/` |
| Change the review file (schema, checks, views) | [review file design](architecture/design/review-file.md), `takeoff/` |
| Change a skill, agent or connector | [plugin/README.md](plugin/README.md) |
| Change a hook or check | [loop engineering](architecture/design/loop.md), `tools/gates.py` |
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
9. **Small steps.** The manager says what it will do and waits for a yes from Florin or Victor (director); both are
   points of contact. The manager plans, briefs and reviews; it writes no code. Workers act on the manager's brief
   (item IDs) and report back. Team and review loop: [ADR 0005](decisions/0005-team-and-review-loop.md) (proposed).
10. **Two environments, kept apart.** Ours (this repo, cloud sessions, our checks) builds the product. The firm's
    (their laptops, the Claude app, the plugin, their storage) uses it. Nothing from the firm's environment comes
    into ours without their consent and a decision record. See [ADR 0001](decisions/0001-scope-and-two-environments.md).

## How to do a work item

1. Diagram and doc first.  2. Code or skill.  3. Tests.  4. Checks: `pytest -q`.
5. Commit message starts with the item ID (`W1.2: ...`).  6. The manager reviews before it is merged.

Hooks enforce 1, 4 and 5 ([loop engineering](architecture/design/loop.md)).

## Definition of done

1. Tests pass.
2. Diagrams and docs updated in the same commit.
3. Shortcuts go into the parking lot with a new, unique ID. When an item is done, remove its row. IDs are never reused.
4. A decision made or changed: a new ADR. Never rewrite an accepted one.
5. A skill or prompt changed: a new version file (`*.vN.md`), never edit a released one.

## Branches

Work on a branch. Fetch and merge the remote branch before every push. Florin merges into `main`.

## Commands

```
pip install -e ".[dev]"
pytest -q
python tools/gates.py install          # git commit-msg hook for clones outside Claude Code
python tools/next_id.py adr|p|w [N]    # next free number
claude plugin validate ./plugin        # plugin check
```
