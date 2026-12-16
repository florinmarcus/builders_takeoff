# Clean-slate plan (W1.152, phase 1: inventory only)

Status: **proposal, nothing deleted.** Florin approves this plan before phase 2 deletes anything. Branch
`claude/clean-slate`, base `06ee32e`. The per-file list is in the appendix at the end.

Goal (Florin, 16 Dec): the repo holds only what the one current direction needs. The route builds a **BIM model**
from the PDF drawings, saved as an **IFC file** (ADR 0094). Code measures; the AI names only what code cannot decide;
the BIM model refuses every bad add with a reason. Then quantities by NRM rules, then the draft take-off.

```mermaid
flowchart LR
    pdf["PDF drawings"] --> reader["bim/reader<br/>code first, the AI names"] --> bim[("BIM model<br/>always valid")]
    bim --> ifc[("IFC file")]
    bim --> qty["quantities<br/>NRM rules, code"] --> draft["draft take-off<br/>review file (takeoff/)"]
    draft --> score["scorer: bands on the<br/>drawings-only golden set (evals/)"]
    gates["gates + hooks<br/>(tools/)"] -. guard .-> reader & qty & score
    plugin["shipped plugin<br/>(plugin/, takeoff/ copies)"] -. "untouched without Florin's yes" .-> draft
```

## 1. Numbers

Classes: **KEEP** (BIM route, gates, scoring, security), **PLUGIN** (the shipped plugin needs it: kept, never deleted
without Florin's yes), **ASK** (Florin decides), **ARCHIVE** (history worth one pointer in ADR 0095, then out of the
tree), **DELETE** (dead, superseded, noise; git keeps it).

| Folder | Files | KEEP | PLUGIN | ASK | ARCHIVE | DELETE |
|---|---|---|---|---|---|---|
| `(root)` | 10 | 10 | 0 | 0 | 0 | 0 |
| `.claude` | 1 | 1 | 0 | 0 | 0 | 0 |
| `.claude-plugin` | 1 | 0 | 1 | 0 | 0 | 0 |
| `.github` | 3 | 3 | 0 | 0 | 0 | 0 |
| `architecture` | 54 | 11 | 5 | 0 | 1 | 37 |
| `bim` | 7 | 7 | 0 | 0 | 0 | 0 |
| `context` | 1 | 1 | 0 | 0 | 0 | 0 |
| `decisions` | 94 | 54 | 0 | 4 | 36 | 0 |
| `docs` | 3 | 0 | 1 | 0 | 0 | 2 |
| `evals` | 85 | 36 | 0 | 3 | 4 | 42 |
| `examples` | 7 | 0 | 5 | 0 | 0 | 2 |
| `extract` | 116 | 2 | 0 | 0 | 0 | 114 |
| `plugin` | 69 | 0 | 58 | 11 | 0 | 0 |
| `production` | 1 | 1 | 0 | 0 | 0 | 0 |
| `reports` | 1 | 0 | 0 | 0 | 0 | 1 |
| `requirements` | 35 | 3 | 0 | 0 | 1 | 31 |
| `research` | 5 | 0 | 0 | 0 | 1 | 4 |
| `research_notes` | 3 | 0 | 0 | 0 | 0 | 3 |
| `reviews` | 316 | 316 | 0 | 0 | 0 | 0 |
| `takeoff` | 20 | 0 | 9 | 1 | 0 | 10 |
| `tests` | 401 | 56 | 3 | 2 | 0 | 340 |
| `tools` | 23 | 12 | 0 | 5 | 0 | 6 |
| **all** | 1256 | **513** | **82** | **26** | **43** | **592** |

Without `reviews/` (316 gate records): 197 KEEP + 82 PLUGIN of 940 files. Python: about 48,900 of 73,800 lines go
(`extract/` 114 files, 42 evals, 340 test files). Tests: 2,248 today; the kept test files hold 1,064 before the
rewrites in section 4.

Recommendation on ARCHIVE vs DELETE: **delete from the tree, no `archive/` folders.** An archive folder is still in
every grep and every `where.py` answer, which is the noise Florin wants gone. ADR 0095 lists each removed ADR and
doc with the last commit that holds it (`git show <sha>:<path>`), so nothing is lost.

## 2. The shipped plugin (CAUTION 1): what it uses at run time

`plugin/` is self-contained: "needs nothing outside this folder at run time" (plugin/README.md; a test checks it).
It imports nothing from `extract/`, `evals/` or `bim/` (import graph, checked). Nothing below is deleted.

| Part | Used at run time by | Repo source it is copied from |
|---|---|---|
| `plugin/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` | install | - |
| `skills/draft-takeoff/` SKILL.md, find-documents.md, live-page.md, progress.md, review-loop.md, specs.md, run_check.py | draft step | - |
| `skills/draft-takeoff/method/nrm1-map.v1.json`, `nrm1-rules.v1.json` | draft skill (rule cards), reviewer agent | also read by the scorer (`evals/judge_nrm.py`) |
| `skills/draft-takeoff/detail/items.v1.json`, `example/*` | draft skill | - |
| `skills/review-takeoff/` (save_answers.py), `skills/review-check/` (run_check.py), `skills/planning-takeoff/` (job_files.py, run_check.py) | step 2, check, planning job | - |
| `skills/*/takeoff/` (review, schema, files, views, step2, api, review.schema.v0.json): 4 copies | every skill | **`takeoff/`** in the repo (`run_check.py --sync`) |
| `agents/takeoff-reviewer.md` | reviewer subagent | - |
| `live-view/index.html` | the live page (ADR 0071) | - |
| repo `takeoff/` (9 files), `examples/rear-extension/`, `docs/run-from-plugin.md`, `tests/ui/`, design docs review-file, draft-takeoff, review-takeoff, planning-takeoff, live-view | source, tests and docs of the above | - |

In `plugin/` but **not** read by the plugin (only by the old route in `extract/` and `evals/`). Florin's yes needed
to remove them from the zip: `method/dictionary.v1.json`, `dictionary.v2.json`, `qty-map.v1-v5.json` (5),
`implies.v1.json`, `implies.v2.json`, `common-words.v1.json`, `trigger-rules.draft.json` (11 files).

Open: production/README.md blockers 2, 5, 6 are open and the live page is untried by a person. Does the plugin still
ship, or does it wait for the BIM route? This decides whether `takeoff/` and the plugin docs stay as they are.

## 3. ADRs (CAUTION 2)

Accepted ADRs are never edited. New **ADR 0095 "Clean slate for the BIM-model route"** (next free number, checked)
supersedes the list below; ADR 0094 is accepted with it (Florin's direction). The superseded files leave the tree.

- **Keep (54):** 0001, 0002, 0004-0006, 0008, 0011-0014, 0017-0026, 0029-0031, 0033-0037, 0041-0043,
  0045-0049, 0051, 0060, 0063-0069, 0071-0074, 0079, 0083, 0092-0094. Why: two environments, the loop and gates, the plugin (0004, 0006, 0013, 0018, 0021-0026, 0031, 0045-0047,
  0071), scoring (0017, 0019, 0020, 0030, 0033, 0034, 0036, 0048, 0060, 0073, 0074, 0079, 0083), security and consent
  (0041-0043, 0049, 0051, 0092, 0093), code rules (0063, 0064, 0067, 0068: they hold for the AI-naming step too).
- **Supersede (36):** 0003 (already superseded), 0007, 0009 (never built), 0010 (replaced by 0072), 0015, 0016
  (Dropbox discovery, done), 0027, 0028, 0032, 0038, 0044, 0050, 0052-0059, 0061, 0070, 0075 (already superseded),
  0076-0078, 0080-0082, 0084, 0086-0091. All are the dictionary, inventory, house, parts, pieces, node judge,
  expected set, prompt bench and improvement loop of the old route. 0090's one live rule (SQLite holds the evidence
  for each BIM object) is already decision 3 of ADR 0094; 0091's pieces are ADR 0094 decision 2.
- **Ask Florin (4):** 0039, 0040 (night run: is `tools/night.py` still used?), 0062 (house-quantities API and its
  release tag `takeoff-house-api`: the house goes, so the API goes?), 0085 (expected set, accepted 15 Dec: superseded
  by scoring on the drawings-only set?).

Draft of ADR 0095 (written in phase 2, PR 1):

> **0095. Clean slate for the BIM-model route.** Status: proposed (Florin, 16 Dec: "as clean as a baby's belly").
> Context: weeks of experiments left 600 files of a route we no longer run; agents read them and reason badly.
> Decision: (1) one route, ADR 0094; (2) the ADRs listed are superseded and leave the tree, each with the last
> commit that holds it; (3) the shipped plugin and `takeoff/` stay as they are until Florin says otherwise; (4)
> scoring stays: bands (0074) on the drawings-only golden set (0073), the fixed split; (5) docs that describe a
> removed route are deleted, not archived. Consequence: `git show <sha>:<path>` for history; `where.py` indexes only
> live files.

## 4. Code: what must change before `extract/` can go

The scorer is tangled with the old route: four imports pull all of `extract/` into `evals/`. Cut them first (one PR,
tests green), then delete.

| Kept module | Imports from the old route | Fix |
|---|---|---|
| `evals/judge.py` | `extract.slots` | move the small helper it uses into `evals/` |
| `evals/count_once.py` | `extract.measures` | same |
| `evals/judge_flow.py`, `evals/judge_node.py` | `extract.dictionary` | same (or drop the node judge view: ADR 0056 goes) |
| `evals/judge_nrm.py` | `evals.drawing_tags` -> `extract.keyset` (test 2, short circuit) | drop the short-circuit path; delete `drawing_tags.py`, `short_circuit.py` |
| `bim/reader/walls.py` | `extract.vectors` | move `extract/vectors.py` to `bim/` (keeps its test) |

Kept tests that import removed code, to rewrite in the same PR: `test_count_once` (area_tags, key_view),
`test_judge_node`, `test_judge_nrm` (extract.draft), `test_detail_items`, `test_nrm_map`, `test_nrm_rules`
(takeoff.loop: they check the plugin's method files; read them directly), `test_tech_golden_l1` (keyset, keyed,
scorecard cases go).

Gate tools that name removed paths, to update in the docs PR: `tools/where.py` (start-here list: method.md,
dictionary/, extract.md, model-calls.md, ADR 0062-0064 rows), `tools/review.py` (context paths `extract/`),
`tools/index.py` (`workspace.dsl`), `architecture/flows.md` (rows for removed code).

## 5. Phase 2: order of PRs (each: full `pytest` green, push review "ship", report)

1. **Docs + ADRs:** ADR 0095; delete superseded ADRs and old design docs; new AGENTS.md, architecture/README.md,
   flows.md, README.md; fix `where.py` start-here and the `where` topic tests.
2. **Untangle:** section 4 cuts; move `extract/vectors.py` to `bim/`.
3. **Code:** delete `extract/` (114 files), 42 `evals/` files, `takeoff/loop*.py` and prompts, old tools.
4. **Tests:** delete 340 test and fixture files of removed code; trim `tests/tech_golden/l1`.
5. **Agent files and lists:** parking lot sweep (old-route rows to Dropped, ADR 0069), workplan, requirements/,
   briefs, research, reports, context/README.md trim, production/README.md per Florin's answer.
6. **ASK items,** only on Florin's yes (plugin method files, night run, ADR 0062 and `takeoff/quantities.py`, 0085,
   the drawn-check trio).

## 6. Questions for Florin

1. Approve this plan (keep / delete lists)?
2. Plugin: still shipping as is? May the 11 unused `method/` files leave the plugin?
3. Night run (`tools/night.py`, ADR 0039, 0040): keep or delete?
4. House-quantities API (ADR 0062, `takeoff/quantities.py`, tag `takeoff-house-api`): delete?
5. ADR 0085 (expected set, accepted 15 Dec): superseded?
6. Line check code (`evals/drawn_check.py`, `drawn.py`, `miss_buckets.py`): needed only to add a new golden job.
   Keep or delete?
7. `reviews/` (316 records): keep all (gates read them), or keep only the last one per branch?

## 7. Draft: new AGENTS.md (one screen)

````markdown
# builders-takeoff

Draft quantity take-offs for small UK building firms, made from PDF drawings. Open source, MIT (ADR 0037).

**One route (ADR 0094, 0095):** PDF drawings -> **BIM model** (always valid: every add is checked and refused
with a reason) -> saved as an **IFC file** -> quantities by NRM rules (code) -> draft take-off (review file).
Code goes first at every level (job, page, drawing, BIM model); **the AI** names only what code cannot decide.
Words: "BIM model", "IFC file", "CAD drawing (DWG)", "the AI". Never "model" alone.

## Read first
1. `python tools/where.py <topic>` before any code (a hook blocks edits until you do).
2. [architecture/README.md](architecture/README.md): the map. 3. Your brief in `requirements/briefs/`.

## Rules
1. No firm's files in git: drawings, take-offs, prices, firm names, `.ifc`, `.sqlite`. Eval numbers only (ADR 0034).
2. NRM is RICS copyright: our own words, NRM section numbers only (ADR 0049).
3. Drafts only. Never a price, quote or email.
4. Never invent a quantity: every number has a source (drawing, page, how measured); missing = a question.
5. No model on our server; our code calls no model API (ADR 0042).
6. No personal data. 7. Secrets never printed (AWS Parameter Store).
8. Plain English, diagrams first. Replies to Florin: caveman style.
9. Small steps: the manager plans and reviews, workers code; Florin decides product and scope (ADR 0005).
10. Two environments kept apart: ours builds, the firm's uses (ADR 0001).
11. The shipped plugin (`plugin/`, `takeoff/`) changes only with Florin's yes.

## Scoring (ADR 0073, 0074, 0079, 0083)
Only on the drawings-only golden set; split fixed (seed 20261203): work F-002 F-005 F-007 F-008 F-009 F-011 F-012
F-013, holdout F-003 F-006 F-010 (never tune on it). Bands by number: within 10/25/50%, >50%, unit mismatch, not
found. Target 100% within 10%. One change at a time, two runs a side, `evals.compare` (ADR 0033, 0036).

## Done means
Tests pass (`uv run pytest -q`); doc and diagram in the same commit (flows.md sync gate); commit starts with the
item ID; a decision = a new ADR (never edit an accepted one); shortcuts go in the parking lot with a priority.
Push review verdict `ship` or `fix first`. Blocked: `BLOCKED: <reason>`.

## Commands
```
uv sync && uv run pytest -q
python tools/where.py <topic>        python tools/next_id.py adr|p|w      python tools/parking.py
python tools/gates.py ci BASE..HEAD  python tools/review.py               claude plugin validate ./plugin
python -m evals.drawn_set ...        python -m evals.judge_flow ...       python -m evals.compare ...
python -m evals.ledger               python -m evals.totals ...
```
S3 firm files: `s3://builders-estimate-jobs-090536882862/takeoff/`, read only (ADR 0041, 0042).
````

## 8. Draft: new architecture/README.md

````markdown
# Architecture map

```mermaid
flowchart TD
    agents["AGENTS.md"] --> map["this map"]
    map --> bim["design/bim-reader.md<br/>drawings in, BIM model out"]
    map --> bimp["design/bim.md<br/>plans drawn from a BIM model"]
    map --> evals["design/evals.md<br/>scorer: bands, drawings-only set"]
    map --> loop["design/loop.md<br/>gates, hooks, push review"]
    map --> cg["design/code-guidelines.md<br/>+ domain-model.md (glossary)"]
    map --> rr["design/rules-register.md<br/>every threshold, its evidence"]
    map --> tg["design/tech-golden.md<br/>every bug gets a case"]
    map --> plug["plugin side (shipped)<br/>review-file, draft-takeoff,<br/>review-takeoff, planning-takeoff, live-view"]
    map --> flows["flows.md<br/>code path to flow doc (gate)"]
    map --> adr[("decisions/")]
```

| Folder | What | Flow doc |
|---|---|---|
| `bim/` | the route: reader, BIM model, IFC file, plans | bim-reader.md, bim.md |
| `evals/` | scorer on the drawings-only golden set | evals.md |
| `takeoff/` | review-file core, copied into the plugin | review-file.md |
| `plugin/` | the shipped plugin | plugin/README.md |
| `tools/` | gates, hooks, where, review | loop.md |

Two environments (ADR 0001): ours builds and tests; the firm's runs the plugin on its laptop with its own Claude.
````

## Appendix: every file

<details><summary>1,256 tracked files, one line each (path, class, reason)</summary>

| File | Class | Reason |
|---|---|---|
| `.claude-plugin/marketplace.json` | PLUGIN | marketplace for the shipped plugin |
| `.claude/settings.json` | KEEP | hooks (gates) |
| `.git-blame-ignore-revs` | KEEP | repo basics |
| `.github/workflows/ci.yml` | KEEP | CI + gates |
| `.github/workflows/merged-pr-cleanup.yml` | KEEP | CI + gates |
| `.github/workflows/release.yml` | KEEP | CI + gates |
| `.gitignore` | KEEP | repo basics |
| `.python-version` | KEEP | repo basics |
| `AGENTS.md` | KEEP | rewrite to one screen (draft in this plan) |
| `CHANGELOG.md` | KEEP | plugin release notes |
| `CLAUDE.md` | KEEP | repo basics |
| `LICENSE` | KEEP | repo basics |
| `README.md` | KEEP | rewrite: BIM route, plugin, scoring |
| `architecture/ARCHITECTURE.md` | DELETE | merge its two-environments diagram into architecture/README.md |
| `architecture/README.md` | KEEP | map + flow map (gate); rewrite |
| `architecture/design/bim-reader.md` | KEEP | BIM route / gates / code rules |
| `architecture/design/bim.md` | KEEP | BIM route / gates / code rules |
| `architecture/design/code-guidelines.md` | KEEP | BIM route / gates / code rules |
| `architecture/design/demo-pack.md` | DELETE | old route design (dictionary, inventory, house, parts, pieces, model calls, bench, discovery, demo) |
| `architecture/design/dictionary/README.md` | DELETE | old route design (dictionary, inventory, house, parts, pieces, model calls, bench, discovery, demo) |
| `architecture/design/dictionary/build.md` | DELETE | old route design (dictionary, inventory, house, parts, pieces, model calls, bench, discovery, demo) |
| `architecture/design/dictionary/freeze.md` | DELETE | old route design (dictionary, inventory, house, parts, pieces, model calls, bench, discovery, demo) |
| `architecture/design/dictionary/levels.md` | DELETE | old route design (dictionary, inventory, house, parts, pieces, model calls, bench, discovery, demo) |
| `architecture/design/dictionary/life.md` | DELETE | old route design (dictionary, inventory, house, parts, pieces, model calls, bench, discovery, demo) |
| `architecture/design/dictionary/migration.md` | DELETE | old route design (dictionary, inventory, house, parts, pieces, model calls, bench, discovery, demo) |
| `architecture/design/dictionary/model.md` | DELETE | old route design (dictionary, inventory, house, parts, pieces, model calls, bench, discovery, demo) |
| `architecture/design/dictionary/open-questions.md` | DELETE | old route design (dictionary, inventory, house, parts, pieces, model calls, bench, discovery, demo) |
| `architecture/design/dictionary/query.md` | DELETE | old route design (dictionary, inventory, house, parts, pieces, model calls, bench, discovery, demo) |
| `architecture/design/dictionary/reviews.md` | DELETE | old route design (dictionary, inventory, house, parts, pieces, model calls, bench, discovery, demo) |
| `architecture/design/dictionary/stages/1-scan.md` | DELETE | old route design (dictionary, inventory, house, parts, pieces, model calls, bench, discovery, demo) |
| `architecture/design/dictionary/stages/2-keyset-schema.md` | DELETE | old route design (dictionary, inventory, house, parts, pieces, model calls, bench, discovery, demo) |
| `architecture/design/dictionary/stages/2-keyset.md` | DELETE | old route design (dictionary, inventory, house, parts, pieces, model calls, bench, discovery, demo) |
| `architecture/design/dictionary/stages/2-schedules.md` | DELETE | old route design (dictionary, inventory, house, parts, pieces, model calls, bench, discovery, demo) |
| `architecture/design/dictionary/stages/3-house.md` | DELETE | old route design (dictionary, inventory, house, parts, pieces, model calls, bench, discovery, demo) |
| `architecture/design/dictionary/stages/4-draft.md` | DELETE | old route design (dictionary, inventory, house, parts, pieces, model calls, bench, discovery, demo) |
| `architecture/design/dictionary/stages/5-judge-compare.md` | DELETE | old route design (dictionary, inventory, house, parts, pieces, model calls, bench, discovery, demo) |
| `architecture/design/dictionary/stages/5-judge.md` | DELETE | old route design (dictionary, inventory, house, parts, pieces, model calls, bench, discovery, demo) |
| `architecture/design/dictionary/stages/6-score.md` | DELETE | old route design (dictionary, inventory, house, parts, pieces, model calls, bench, discovery, demo) |
| `architecture/design/dictionary/stages/README.md` | DELETE | old route design (dictionary, inventory, house, parts, pieces, model calls, bench, discovery, demo) |
| `architecture/design/discovery.md` | DELETE | old route design (dictionary, inventory, house, parts, pieces, model calls, bench, discovery, demo) |
| `architecture/design/domain-model.md` | KEEP | keep, trim to BIM route + scoring + gates rows |
| `architecture/design/draft-takeoff.md` | PLUGIN | design of the shipped plugin |
| `architecture/design/evals.md` | KEEP | keep, trim to BIM route + scoring + gates rows |
| `architecture/design/extract.md` | DELETE | old route design (dictionary, inventory, house, parts, pieces, model calls, bench, discovery, demo) |
| `architecture/design/improvement-loop.md` | DELETE | old route design (dictionary, inventory, house, parts, pieces, model calls, bench, discovery, demo) |
| `architecture/design/live-view.md` | PLUGIN | design of the shipped plugin |
| `architecture/design/loop.md` | KEEP | BIM route / gates / code rules |
| `architecture/design/measures.md` | DELETE | old route design (dictionary, inventory, house, parts, pieces, model calls, bench, discovery, demo) |
| `architecture/design/method.md` | ARCHIVE | old route hub; move the scoring rules (bands, drawings-only set, rungs) into evals.md first |
| `architecture/design/model-calls.md` | DELETE | old route design (dictionary, inventory, house, parts, pieces, model calls, bench, discovery, demo) |
| `architecture/design/parts.md` | DELETE | old route design (dictionary, inventory, house, parts, pieces, model calls, bench, discovery, demo) |
| `architecture/design/pieces.md` | DELETE | old route design (dictionary, inventory, house, parts, pieces, model calls, bench, discovery, demo) |
| `architecture/design/planning-takeoff.md` | PLUGIN | design of the shipped plugin |
| `architecture/design/prompt-bench.md` | DELETE | old route design (dictionary, inventory, house, parts, pieces, model calls, bench, discovery, demo) |
| `architecture/design/review-file.md` | PLUGIN | design of the shipped plugin |
| `architecture/design/review-takeoff.md` | PLUGIN | design of the shipped plugin |
| `architecture/design/rules-register.md` | KEEP | keep, trim to BIM route + scoring + gates rows |
| `architecture/design/takeoff-loop.md` | DELETE | old route design (dictionary, inventory, house, parts, pieces, model calls, bench, discovery, demo) |
| `architecture/design/tech-golden.md` | KEEP | keep, trim to BIM route + scoring + gates rows |
| `architecture/flows.md` | KEEP | map + flow map (gate); rewrite |
| `architecture/img/parts-domain.mmd` | DELETE | parts stage diagrams (ADR 0090, not built) |
| `architecture/img/parts-domain.png` | DELETE | parts stage diagrams (ADR 0090, not built) |
| `architecture/img/parts-domain.src.sha256` | DELETE | parts stage diagrams (ADR 0090, not built) |
| `architecture/img/parts-er.mmd` | DELETE | parts stage diagrams (ADR 0090, not built) |
| `architecture/img/parts-er.png` | DELETE | parts stage diagrams (ADR 0090, not built) |
| `architecture/img/parts-er.src.sha256` | DELETE | parts stage diagrams (ADR 0090, not built) |
| `architecture/workspace.dsl` | KEEP | C4 model read by tools/index.py; rewrite to BIM route |
| `bim/__init__.py` | KEEP | the BIM route |
| `bim/compare.py` | KEEP | the BIM route |
| `bim/plans.py` | KEEP | the BIM route |
| `bim/reader/__init__.py` | KEEP | the BIM route |
| `bim/reader/walls.py` | KEEP | the BIM route |
| `bim/reader/write.py` | KEEP | the BIM route |
| `bim/sheets.py` | KEEP | the BIM route |
| `context/README.md` | KEEP | why, users, what a draft take-off is; trim NRM-route parts |
| `decisions/0001-scope-and-two-environments.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0002-work-tracking-in-repo.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0003-licence.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0004-review-file-and-two-steps.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0005-team-and-review-loop.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0006-one-core-two-hosts.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0007-evals-outer-loop.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0008-delete-merged-branches.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0009-action-log.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0010-ci-review-with-the-cli.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0011-manager-merges-to-main.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0012-merge-gate-details.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0013-takeoff-core-as-a-library.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0014-uv-for-python-packaging.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0015-discovery-dropbox-map.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0016-mock-firm-dropbox-rehearsal.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0017-evals-run-on-florins-laptop.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0018-drafter-reviewer-loop.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0019-read-golden-files-into-laptop-folder.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0020-golden-v2-measured-references-only.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0021-every-step-measures-to-the-method.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0022-level-of-detail-from-work-jobs.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0023-deliverable-is-an-excel-workbook.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0024-specification-is-an-input-at-every-step.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0025-method-ships-as-rule-cards.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0026-takeoff-v1-alpha-runs-from-the-plugin.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0027-a-judge-pairs-lines-by-meaning.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0028-read-every-page-into-one-house.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0029-pymupdf-for-the-page-pipeline.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0030-nrm1-is-the-procedure.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0031-takeoff-from-a-planning-job.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0032-the-judge-remembers-its-verdicts.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0033-keep-a-change-only-when-it-is-more-than-noise.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0034-baselines-in-git-numbers-no-text.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0035-review-has-no-cost-cap.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0036-two-runs-a-side-against-measured-noise.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0037-open-source-under-mit.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0038-grill-simulator-asks-the-estimator.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0039-night-manager-decides-alone.md` | ASK | accepted, but tied to old route or night run |
| `decisions/0040-only-florin-ends-a-night-run.md` | ASK | accepted, but tied to old route or night run |
| `decisions/0041-firm-content-and-logs-in-the-estimate-bucket.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0042-cloud-sessions-may-read-firm-files-in-s3.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0043-firm-consent-for-golden-drawings-in-s3.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0044-the-ruler-house-may-use-spans-read-by-scale.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0045-the-plugin-grills-one-question-at-a-time-on-a-live-page.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0046-the-live-page-is-one-installed-claude-app-for-all-jobs.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0047-answers-are-given-in-the-live-app-by-text-or-voice.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0048-score-each-kind-of-firm-line-by-its-own-test.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0049-nrm-quotes-live-in-a-private-repo.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0050-walls-net-or-gross-per-element.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0051-second-firm-consent-for-evals.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0052-one-key-from-draft-to-score.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0053-count-mode-recorded.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0054-measured-lines-written-by-code.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0055-data-dictionary-and-job-key-set.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0056-node-judge.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0057-data-dictionary-built-from-takeoffs-key-set-before-house.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0058-house-measures-the-key-set-from-a-frame.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0059-judge-joins-our-storey-lines.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0060-headline-on-drawn-lines.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0061-whole-tender-pack-in-one-house-model-two-branches.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0062-public-house-quantities-api.md` | ASK | accepted, but tied to old route or night run |
| `decisions/0063-model-calls-small-stateless-parallel.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0064-model-calls-are-typed-functions.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0065-push-review-always-sonnet.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0066-every-golden-bug-gets-a-tech-golden-case.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0067-code-guidelines-and-early-validation.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0068-domain-driven-design.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0069-parking-lot-priority-and-cap.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0070-review-file-from-house-route-draft.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0071-the-live-page-reads-the-job-folder-itself.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0072-reviews-run-in-the-push-gate-only.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0073-score-on-the-drawings-only-golden-set.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0074-scores-are-bands.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0075-target-85-within-10.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0076-judge-pulls-our-unmatched-same-code-lines.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0077-house-services-counts-checked-against-the-scan.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0078-the-stage-is-named-inventory.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0079-line-check-drawn-implied-not-shown.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0080-prompts-are-tuned-on-the-bench-first.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0081-code-pull-by-item-family.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0082-test1-asks-for-the-unit-and-the-draft-keeps-wet-rooms-apart.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0083-target-100-within-10.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0084-error-analysis-loop.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0085-expected-set-in-our-terms.md` | ASK | accepted, but tied to old route or night run |
| `decisions/0086-expected-set-parts-alternatives-checks.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0087-every-legend-item-counted-or-the-house-is-refused.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0088-expected-set-split-per-kind-and-one-node-per-item.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0089-code-measures-room-finishes.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0090-parts-stage-in-sqlite.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0091-scan-builds-pieces.md` | ARCHIVE | superseded by ADR 0095 (clean slate); delete from tree, git keeps it |
| `decisions/0092-firm-files-to-test-market-products.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0093-firm-consent-covers-any-product.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `decisions/0094-route-builds-a-bim-model.md` | KEEP | still holds (plugin, gates, scoring, security or the BIM route) |
| `docs/discovery-howto.md` | DELETE | Dropbox discovery, done |
| `docs/discovery-rehearsal.md` | DELETE | Dropbox discovery, done |
| `docs/run-from-plugin.md` | PLUGIN | how to run the shipped plugin |
| `evals/__init__.py` | KEEP | scoring core (bands on the drawings-only set); phase 2 cuts its imports of extract/ |
| `evals/agreement.py` | DELETE | old-route eval, bench, expected set, grill or live runner |
| `evals/alt_units.py` | KEEP | scoring core (bands on the drawings-only set); phase 2 cuts its imports of extract/ |
| `evals/area_tags.py` | DELETE | old-route eval, bench, expected set, grill or live runner |
| `evals/bench/drawn_bench.v1.json` | DELETE | prompt bench data |
| `evals/bench_expected.py` | DELETE | old-route eval, bench, expected set, grill or live runner |
| `evals/bench_houses.py` | DELETE | old-route eval, bench, expected set, grill or live runner |
| `evals/bench_keyset_fix.py` | DELETE | old-route eval, bench, expected set, grill or live runner |
| `evals/bench_symbols.py` | DELETE | old-route eval, bench, expected set, grill or live runner |
| `evals/compare.py` | KEEP | scoring core (bands on the drawings-only set); phase 2 cuts its imports of extract/ |
| `evals/controls.json` | KEEP | data for judge_node / match |
| `evals/count_once.py` | KEEP | scoring core (bands on the drawings-only set); phase 2 cuts its imports of extract/ |
| `evals/drawing_tags.py` | DELETE | old-route eval, bench, expected set, grill or live runner |
| `evals/drawn.py` | ASK | line check drawn/implied/not shown (ADR 0079): needed again only when a new golden job is added |
| `evals/drawn_bench.py` | DELETE | old-route eval, bench, expected set, grill or live runner |
| `evals/drawn_check.py` | ASK | line check drawn/implied/not shown (ADR 0079): needed again only when a new golden job is added |
| `evals/drawn_set.py` | KEEP | scoring core (bands on the drawings-only set); phase 2 cuts its imports of extract/ |
| `evals/expected_judge.py` | DELETE | old-route eval, bench, expected set, grill or live runner |
| `evals/expected_set.py` | DELETE | old-route eval, bench, expected set, grill or live runner |
| `evals/findings/causes.md` | ARCHIVE | improvement-loop register (ADR 0084), old route |
| `evals/findings/gaps.md` | ARCHIVE | improvement-loop register (ADR 0084), old route |
| `evals/findings/line-classes.md` | ARCHIVE | improvement-loop register (ADR 0084), old route |
| `evals/findings/old-vs-new.md` | ARCHIVE | improvement-loop register (ADR 0084), old route |
| `evals/grill.py` | DELETE | old-route eval, bench, expected set, grill or live runner |
| `evals/gross_view.py` | DELETE | old-route eval, bench, expected set, grill or live runner |
| `evals/importer.py` | KEEP | scoring core (bands on the drawings-only set); phase 2 cuts its imports of extract/ |
| `evals/judge.py` | KEEP | scoring core (bands on the drawings-only set); phase 2 cuts its imports of extract/ |
| `evals/judge_flow.py` | KEEP | scoring core (bands on the drawings-only set); phase 2 cuts its imports of extract/ |
| `evals/judge_node.py` | KEEP | scoring core (bands on the drawings-only set); phase 2 cuts its imports of extract/ |
| `evals/judge_nrm.py` | KEEP | scoring core (bands on the drawings-only set); phase 2 cuts its imports of extract/ |
| `evals/judged_qty.py` | DELETE | old-route eval, bench, expected set, grill or live runner |
| `evals/key_view.py` | DELETE | old-route eval, bench, expected set, grill or live runner |
| `evals/kinds.py` | KEEP | scoring core (bands on the drawings-only set); phase 2 cuts its imports of extract/ |
| `evals/ledger.py` | KEEP | scoring core (bands on the drawings-only set); phase 2 cuts its imports of extract/ |
| `evals/live.py` | DELETE | old-route eval, bench, expected set, grill or live runner |
| `evals/match.py` | KEEP | scoring core (bands on the drawings-only set); phase 2 cuts its imports of extract/ |
| `evals/miss_buckets.py` | ASK | line check drawn/implied/not shown (ADR 0079): needed again only when a new golden job is added |
| `evals/money_right.py` | KEEP | scoring core (bands on the drawings-only set); phase 2 cuts its imports of extract/ |
| `evals/money_weights.py` | DELETE | old-route eval, bench, expected set, grill or live runner |
| `evals/oracle.py` | DELETE | old-route eval, bench, expected set, grill or live runner |
| `evals/pdftext.py` | KEEP | scoring core (bands on the drawings-only set); phase 2 cuts its imports of extract/ |
| `evals/prompt_bench.py` | DELETE | old-route eval, bench, expected set, grill or live runner |
| `evals/prompts/drawn_check.v1.md` | KEEP | prompt of a kept scorer |
| `evals/prompts/drawn_find.v1.md` | KEEP | prompt of a kept scorer |
| `evals/prompts/drawn_tag.v1.md` | DELETE | prompt of a deleted eval |
| `evals/prompts/drawn_tag.v2.md` | KEEP | prompt of a kept scorer |
| `evals/prompts/expected_count.v1.md` | DELETE | prompt of a deleted eval |
| `evals/prompts/expected_measure.v1.md` | DELETE | prompt of a deleted eval |
| `evals/prompts/expected_rewrite.v1.md` | DELETE | prompt of a deleted eval |
| `evals/prompts/expected_rewrite.v2.md` | DELETE | prompt of a deleted eval |
| `evals/prompts/expected_rewrite.v3.md` | DELETE | prompt of a deleted eval |
| `evals/prompts/expected_verify.v1.md` | DELETE | prompt of a deleted eval |
| `evals/prompts/expected_verify.v2.md` | DELETE | prompt of a deleted eval |
| `evals/prompts/expected_verify.v3.md` | DELETE | prompt of a deleted eval |
| `evals/prompts/grill_asker.v1.md` | DELETE | prompt of a deleted eval |
| `evals/prompts/judge.v1.md` | KEEP | prompt of a kept scorer |
| `evals/prompts/judge.v2.md` | KEEP | prompt of a kept scorer |
| `evals/prompts/line_kind.v1.md` | KEEP | prompt of a kept scorer |
| `evals/prompts/miss_bucket.v1.md` | KEEP | prompt of a kept scorer |
| `evals/prompts/node_place.v1.md` | DELETE | prompt of a deleted eval |
| `evals/prompts/node_place.v2.md` | KEEP | prompt of a kept scorer |
| `evals/prompts/nrm_tag.v1.md` | KEEP | prompt of a kept scorer |
| `evals/prompts/oracle_expert.v1.md` | DELETE | prompt of a deleted eval |
| `evals/prompts/oracle_expert.v2.md` | DELETE | prompt of a deleted eval |
| `evals/prompts/oracle_firm.v1.md` | DELETE | prompt of a deleted eval |
| `evals/prompts/oracle_firm.v2.md` | DELETE | prompt of a deleted eval |
| `evals/prompts/package_parts.v1.md` | DELETE | prompt of a deleted eval |
| `evals/prompts/part_match.v1.md` | DELETE | prompt of a deleted eval |
| `evals/prompts/part_match.v2.md` | DELETE | prompt of a deleted eval |
| `evals/prompts/pick_pages.v1.md` | DELETE | prompt of a deleted eval |
| `evals/prompts/plain.v1.md` | KEEP | prompt of a kept scorer |
| `evals/prompts/qty_groups.v1.md` | KEEP | prompt of a kept scorer |
| `evals/prompts/supersede.v1.md` | DELETE | prompt of a deleted eval |
| `evals/qty_compare.py` | KEEP | scoring core (bands on the drawings-only set); phase 2 cuts its imports of extract/ |
| `evals/qty_groups.py` | KEEP | scoring core (bands on the drawings-only set); phase 2 cuts its imports of extract/ |
| `evals/run.py` | KEEP | scoring core (bands on the drawings-only set); phase 2 cuts its imports of extract/ |
| `evals/score.py` | KEEP | scoring core (bands on the drawings-only set); phase 2 cuts its imports of extract/ |
| `evals/scorecard.py` | DELETE | old-route eval, bench, expected set, grill or live runner |
| `evals/scores.csv` | KEEP | score ledger (ADR 0034) |
| `evals/short_circuit.py` | DELETE | old-route eval, bench, expected set, grill or live runner |
| `evals/source_check.py` | KEEP | scoring core (bands on the drawings-only set); phase 2 cuts its imports of extract/ |
| `evals/stage_score.py` | DELETE | old-route eval, bench, expected set, grill or live runner |
| `evals/totals.csv` | KEEP | totals baseline (ADR 0034) |
| `evals/totals.py` | KEEP | scoring core (bands on the drawings-only set); phase 2 cuts its imports of extract/ |
| `evals/words.json` | KEEP | data for judge_node / match |
| `examples/discovery-mock/answer-key.json` | DELETE | mock Dropbox (tools/mock_dropbox.py) |
| `examples/discovery-mock/rules.json` | DELETE | mock Dropbox (tools/mock_dropbox.py) |
| `examples/rear-extension/README.md` | PLUGIN | sample review file; tests of takeoff/ and plugin run_check use it |
| `examples/rear-extension/review.csv` | PLUGIN | sample review file; tests of takeoff/ and plugin run_check use it |
| `examples/rear-extension/review.md` | PLUGIN | sample review file; tests of takeoff/ and plugin run_check use it |
| `examples/rear-extension/review.v1.json` | PLUGIN | sample review file; tests of takeoff/ and plugin run_check use it |
| `examples/rear-extension/review.v2.json` | PLUGIN | sample review file; tests of takeoff/ and plugin run_check use it |
| `extract/__init__.py` | KEEP | bim/reader uses extract.vectors; phase 2 moves it to bim/ |
| `extract/dictbuild.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/dictcover.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/dictgeneral.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/dictionary.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/dictmerge.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/draft.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/fillcheck.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/footprint.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/house.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/house8.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/house_calls.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/house_vocab.v1.json` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/house_vocab.v2.json` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/house_vocab.v3.json` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/keyed.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/keys.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/keyset.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/keyset_calls.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/keyset_fix.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/keyset_implies.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/keyset_layers.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/keyset_rules.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/keyset_specs.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/layercheck.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/layermeaning.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/llm.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/measurement/__init__.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/measurement/assumptions.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/measurement/carry.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/measurement/coverage.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/measurement/finishes.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/measurement/groups.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/measurement/roof.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/measurement/services.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/measurement/validate.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/measurement/walls.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/measures.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/nodes.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/outline.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/pages.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/progress.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/dict_build.v1.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/dict_rescue.v1.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/draft.v1.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/draft.v11.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/draft.v12.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/draft.v13.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/draft.v2.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/draft.v3.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/draft.v4.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/draft.v5.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/draft.v6.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/draft.v7.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/draft.v8.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/draft.v9.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/house.v1.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/house.v10.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/house.v11.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/house.v12.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/house.v13.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/house.v14.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/house.v15.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/house.v16.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/house.v2.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/house.v3.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/house.v4.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/house.v5.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/house.v6.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/house.v7.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/house.v8.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/house.v9.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/keyset.v1.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/keyset.v2.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/keyset.v3.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/keyset.v4.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/keyset_fix.v1.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/layercheck.v1.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/layercheck.v2.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/layermeaning.v1.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/review.v1.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/review.v2.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/roomsize.v1.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/scrapbook.v1.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/specs.v1.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/specs.v2.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/symbols.v1.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/transcribe.v1.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/transcribe.v2.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/transcribe.v3.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/prompts/transcribe.v4.md` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/query.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/recall.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/reports.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/review_file.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/roofplan.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/rooms.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/roomsize.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/route.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/route_stops.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/ruler.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/rung.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/schedules.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/scrapbook.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/sheetmap.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/slots.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/specs.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/symbol_sheets.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/symbols.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/tasks.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/trace.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/transcribe.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/validate.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/vectors.py` | KEEP | bim/reader uses extract.vectors; phase 2 moves it to bim/ |
| `extract/wallpic.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `extract/wallruns.py` | DELETE | old house/inventory route (dictionary, keyset, house, draft, measures, prompts) |
| `plugin/.claude-plugin/plugin.json` | PLUGIN | shipped plugin |
| `plugin/README.md` | PLUGIN | shipped plugin |
| `plugin/agents/takeoff-reviewer.md` | PLUGIN | shipped plugin |
| `plugin/live-view/index.html` | PLUGIN | shipped plugin |
| `plugin/skills/draft-takeoff/SKILL.md` | PLUGIN | shipped plugin |
| `plugin/skills/draft-takeoff/detail/items.v1.json` | PLUGIN | shipped plugin |
| `plugin/skills/draft-takeoff/example/rear-extension.v1.json` | PLUGIN | shipped plugin |
| `plugin/skills/draft-takeoff/example/rear-extension.v2.json` | PLUGIN | shipped plugin |
| `plugin/skills/draft-takeoff/find-documents.md` | PLUGIN | shipped plugin |
| `plugin/skills/draft-takeoff/live-page.md` | PLUGIN | shipped plugin |
| `plugin/skills/draft-takeoff/method/common-words.v1.json` | ASK | in the plugin folder but read only by extract/ and evals/; plugin skill text does not name them |
| `plugin/skills/draft-takeoff/method/dictionary.v1.json` | ASK | old versions, read only by the old route; plugin never reads them |
| `plugin/skills/draft-takeoff/method/dictionary.v2.json` | ASK | in the plugin folder but read only by extract/ and evals/; plugin skill text does not name them |
| `plugin/skills/draft-takeoff/method/implies.v1.json` | ASK | old versions, read only by the old route; plugin never reads them |
| `plugin/skills/draft-takeoff/method/implies.v2.json` | ASK | in the plugin folder but read only by extract/ and evals/; plugin skill text does not name them |
| `plugin/skills/draft-takeoff/method/nrm1-map.v1.json` | PLUGIN | shipped plugin |
| `plugin/skills/draft-takeoff/method/nrm1-rules.v1.json` | PLUGIN | shipped plugin |
| `plugin/skills/draft-takeoff/method/qty-map.v1.json` | ASK | old versions, read only by the old route; plugin never reads them |
| `plugin/skills/draft-takeoff/method/qty-map.v2.json` | ASK | old versions, read only by the old route; plugin never reads them |
| `plugin/skills/draft-takeoff/method/qty-map.v3.json` | ASK | old versions, read only by the old route; plugin never reads them |
| `plugin/skills/draft-takeoff/method/qty-map.v4.json` | ASK | old versions, read only by the old route; plugin never reads them |
| `plugin/skills/draft-takeoff/method/qty-map.v5.json` | ASK | in the plugin folder but read only by extract/ and evals/; plugin skill text does not name them |
| `plugin/skills/draft-takeoff/method/trigger-rules.draft.json` | ASK | in the plugin folder but read only by extract/ and evals/; plugin skill text does not name them |
| `plugin/skills/draft-takeoff/progress.md` | PLUGIN | shipped plugin |
| `plugin/skills/draft-takeoff/review-loop.md` | PLUGIN | shipped plugin |
| `plugin/skills/draft-takeoff/run_check.py` | PLUGIN | shipped plugin |
| `plugin/skills/draft-takeoff/specs.md` | PLUGIN | shipped plugin |
| `plugin/skills/draft-takeoff/takeoff/__init__.py` | PLUGIN | shipped plugin |
| `plugin/skills/draft-takeoff/takeoff/api.py` | PLUGIN | shipped plugin |
| `plugin/skills/draft-takeoff/takeoff/files.py` | PLUGIN | shipped plugin |
| `plugin/skills/draft-takeoff/takeoff/review.py` | PLUGIN | shipped plugin |
| `plugin/skills/draft-takeoff/takeoff/review.schema.v0.json` | PLUGIN | shipped plugin |
| `plugin/skills/draft-takeoff/takeoff/schema.py` | PLUGIN | shipped plugin |
| `plugin/skills/draft-takeoff/takeoff/step2.py` | PLUGIN | shipped plugin |
| `plugin/skills/draft-takeoff/takeoff/views.py` | PLUGIN | shipped plugin |
| `plugin/skills/planning-takeoff/SKILL.md` | PLUGIN | shipped plugin |
| `plugin/skills/planning-takeoff/job_files.py` | PLUGIN | shipped plugin |
| `plugin/skills/planning-takeoff/run_check.py` | PLUGIN | shipped plugin |
| `plugin/skills/planning-takeoff/takeoff/__init__.py` | PLUGIN | shipped plugin |
| `plugin/skills/planning-takeoff/takeoff/api.py` | PLUGIN | shipped plugin |
| `plugin/skills/planning-takeoff/takeoff/files.py` | PLUGIN | shipped plugin |
| `plugin/skills/planning-takeoff/takeoff/review.py` | PLUGIN | shipped plugin |
| `plugin/skills/planning-takeoff/takeoff/review.schema.v0.json` | PLUGIN | shipped plugin |
| `plugin/skills/planning-takeoff/takeoff/schema.py` | PLUGIN | shipped plugin |
| `plugin/skills/planning-takeoff/takeoff/step2.py` | PLUGIN | shipped plugin |
| `plugin/skills/planning-takeoff/takeoff/views.py` | PLUGIN | shipped plugin |
| `plugin/skills/review-check/SKILL.md` | PLUGIN | shipped plugin |
| `plugin/skills/review-check/TRY-IT.md` | PLUGIN | shipped plugin |
| `plugin/skills/review-check/example/rear-extension.v1.json` | PLUGIN | shipped plugin |
| `plugin/skills/review-check/example/rear-extension.v2.json` | PLUGIN | shipped plugin |
| `plugin/skills/review-check/run_check.py` | PLUGIN | shipped plugin |
| `plugin/skills/review-check/takeoff/__init__.py` | PLUGIN | shipped plugin |
| `plugin/skills/review-check/takeoff/api.py` | PLUGIN | shipped plugin |
| `plugin/skills/review-check/takeoff/files.py` | PLUGIN | shipped plugin |
| `plugin/skills/review-check/takeoff/review.py` | PLUGIN | shipped plugin |
| `plugin/skills/review-check/takeoff/review.schema.v0.json` | PLUGIN | shipped plugin |
| `plugin/skills/review-check/takeoff/schema.py` | PLUGIN | shipped plugin |
| `plugin/skills/review-check/takeoff/step2.py` | PLUGIN | shipped plugin |
| `plugin/skills/review-check/takeoff/views.py` | PLUGIN | shipped plugin |
| `plugin/skills/review-takeoff/SKILL.md` | PLUGIN | shipped plugin |
| `plugin/skills/review-takeoff/save_answers.py` | PLUGIN | shipped plugin |
| `plugin/skills/review-takeoff/takeoff/__init__.py` | PLUGIN | shipped plugin |
| `plugin/skills/review-takeoff/takeoff/api.py` | PLUGIN | shipped plugin |
| `plugin/skills/review-takeoff/takeoff/files.py` | PLUGIN | shipped plugin |
| `plugin/skills/review-takeoff/takeoff/review.py` | PLUGIN | shipped plugin |
| `plugin/skills/review-takeoff/takeoff/review.schema.v0.json` | PLUGIN | shipped plugin |
| `plugin/skills/review-takeoff/takeoff/schema.py` | PLUGIN | shipped plugin |
| `plugin/skills/review-takeoff/takeoff/step2.py` | PLUGIN | shipped plugin |
| `plugin/skills/review-takeoff/takeoff/views.py` | PLUGIN | shipped plugin |
| `production/README.md` | KEEP | shipping blockers; rewrite after Florin says what ships |
| `pyproject.toml` | KEEP | repo basics |
| `reports/MarkItDown for PDF drawings.md` | DELETE | one-off research note (MarkItDown) |
| `requirements/briefs/TEMPLATE.md` | KEEP | brief template (tools/review.py reads briefs/) |
| `requirements/briefs/W1.13-W1.12.md` | DELETE | briefs of done items (W1.5-W2.8) |
| `requirements/briefs/W1.13b.md` | DELETE | briefs of done items (W1.5-W2.8) |
| `requirements/briefs/W1.14.md` | DELETE | briefs of done items (W1.5-W2.8) |
| `requirements/briefs/W1.16.md` | DELETE | briefs of done items (W1.5-W2.8) |
| `requirements/briefs/W1.19.md` | DELETE | briefs of done items (W1.5-W2.8) |
| `requirements/briefs/W1.20.md` | DELETE | briefs of done items (W1.5-W2.8) |
| `requirements/briefs/W1.21.md` | DELETE | briefs of done items (W1.5-W2.8) |
| `requirements/briefs/W1.22.md` | DELETE | briefs of done items (W1.5-W2.8) |
| `requirements/briefs/W1.23.md` | DELETE | briefs of done items (W1.5-W2.8) |
| `requirements/briefs/W1.24.md` | DELETE | briefs of done items (W1.5-W2.8) |
| `requirements/briefs/W1.25.md` | DELETE | briefs of done items (W1.5-W2.8) |
| `requirements/briefs/W1.26.md` | DELETE | briefs of done items (W1.5-W2.8) |
| `requirements/briefs/W1.27.md` | DELETE | briefs of done items (W1.5-W2.8) |
| `requirements/briefs/W1.33.md` | DELETE | briefs of done items (W1.5-W2.8) |
| `requirements/briefs/W1.35.md` | DELETE | briefs of done items (W1.5-W2.8) |
| `requirements/briefs/W1.5-blind.md` | DELETE | briefs of done items (W1.5-W2.8) |
| `requirements/briefs/W1.5.md` | DELETE | briefs of done items (W1.5-W2.8) |
| `requirements/briefs/W1.5a.md` | DELETE | briefs of done items (W1.5-W2.8) |
| `requirements/briefs/W1.8.md` | DELETE | briefs of done items (W1.5-W2.8) |
| `requirements/briefs/W2.5.md` | DELETE | briefs of done items (W1.5-W2.8) |
| `requirements/briefs/W2.6.md` | DELETE | briefs of done items (W1.5-W2.8) |
| `requirements/briefs/W2.7.md` | DELETE | briefs of done items (W1.5-W2.8) |
| `requirements/briefs/W2.8.md` | DELETE | briefs of done items (W1.5-W2.8) |
| `requirements/business-questions-draft.md` | DELETE | old-route notes and drafts (p119-p121, gaps, grill, night 8 Dec, business questions) |
| `requirements/estimator-review.md` | DELETE | old-route notes and drafts (p119-p121, gaps, grill, night 8 Dec, business questions) |
| `requirements/gap-classification.md` | DELETE | old-route notes and drafts (p119-p121, gaps, grill, night 8 Dec, business questions) |
| `requirements/grill-simulator-notes.md` | DELETE | old-route notes and drafts (p119-p121, gaps, grill, night 8 Dec, business questions) |
| `requirements/night-2026-12-08.md` | DELETE | old-route notes and drafts (p119-p121, gaps, grill, night 8 Dec, business questions) |
| `requirements/overnight-results.md` | ARCHIVE | experiment log E1-E4x: history; one pointer in ADR 0095, then delete |
| `requirements/p119-far-off-areas.md` | DELETE | old-route notes and drafts (p119-p121, gaps, grill, night 8 Dec, business questions) |
| `requirements/p120-layered-house.md` | DELETE | old-route notes and drafts (p119-p121, gaps, grill, night 8 Dec, business questions) |
| `requirements/p121-vectors.md` | DELETE | old-route notes and drafts (p119-p121, gaps, grill, night 8 Dec, business questions) |
| `requirements/parking-lot.md` | KEEP | gates read them; sweep old-route rows to Dropped/Done |
| `requirements/workplan.md` | KEEP | gates read them; sweep old-route rows to Dropped/Done |
| `research/rung6/allow-lost.jsonl` | DELETE | rung 6 scripts, old route |
| `research/rung6/make_plan.py` | DELETE | rung 6 scripts, old route |
| `research/rung6/score.sh` | DELETE | rung 6 scripts, old route |
| `research/rung6/step.py` | DELETE | rung 6 scripts, old route |
| `research/takeoff-samples.md` | ARCHIVE | public take-off samples; context/README links it. Keep as one link or fold in |
| `research_notes/MarkItDown for PDF drawings/drawings_fit.md` | DELETE | one-off research notes (MarkItDown) |
| `research_notes/MarkItDown for PDF drawings/markitdown_internals.md` | DELETE | one-off research notes (MarkItDown) |
| `research_notes/MarkItDown for PDF drawings/tool_comparison.md` | DELETE | one-off research notes (MarkItDown) |
| `reviews/*.json` (316 files) | KEEP | push-review records; the gates read `reviews/<tree>.json` |
| `takeoff/__init__.py` | PLUGIN | review-file core; copied into every plugin skill (run_check.py --sync) |
| `takeoff/__main__.py` | PLUGIN | review-file core; copied into every plugin skill (run_check.py --sync) |
| `takeoff/api.py` | PLUGIN | review-file core; copied into every plugin skill (run_check.py --sync) |
| `takeoff/files.py` | PLUGIN | review-file core; copied into every plugin skill (run_check.py --sync) |
| `takeoff/loop.py` | DELETE | old drafter-reviewer loop on the laptop (ADR 0018); plugin uses the reviewer agent instead |
| `takeoff/loop_w27.py` | DELETE | old drafter-reviewer loop on the laptop (ADR 0018); plugin uses the reviewer agent instead |
| `takeoff/prompts/drafter-fix.v1.md` | DELETE | prompts of the old loop |
| `takeoff/prompts/fixer.v1.md` | DELETE | prompts of the old loop |
| `takeoff/prompts/fixer.v2.md` | DELETE | prompts of the old loop |
| `takeoff/prompts/fixer.v3.md` | DELETE | prompts of the old loop |
| `takeoff/prompts/reviewer-w27.v1.md` | DELETE | prompts of the old loop |
| `takeoff/prompts/reviewer.v1.md` | DELETE | prompts of the old loop |
| `takeoff/prompts/reviewer.v2.md` | DELETE | prompts of the old loop |
| `takeoff/prompts/reviewer.v3.md` | DELETE | prompts of the old loop |
| `takeoff/quantities.py` | ASK | house quantities API (ADR 0062, release tag takeoff-house-api): old house; delete with ADR 0062? |
| `takeoff/review.py` | PLUGIN | review-file core; copied into every plugin skill (run_check.py --sync) |
| `takeoff/review.schema.v0.json` | PLUGIN | review-file core; copied into every plugin skill (run_check.py --sync) |
| `takeoff/schema.py` | PLUGIN | review-file core; copied into every plugin skill (run_check.py --sync) |
| `takeoff/step2.py` | PLUGIN | review-file core; copied into every plugin skill (run_check.py --sync) |
| `takeoff/views.py` | PLUGIN | review-file core; copied into every plugin skill (run_check.py --sync) |
| `tests/drawn_mark.py` | KEEP | test helpers |
| `tests/fixtures/demo-pack/loop.log.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/demo-pack/report.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/demo-pack/takeoff.csv` | DELETE | fixture of a deleted test |
| `tests/fixtures/drawn-bench/v1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/drawn-bench/v2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/expected_count.v1/T-EX04.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/expected_count.v1/T-EX04.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/expected_measure.v1/T-EX03.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/expected_measure.v1/T-EX03.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/expected_rewrite.v1/T-EX01.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/expected_rewrite.v1/T-EX01.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/expected_rewrite.v2/T-EX01.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/expected_rewrite.v2/T-EX01.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/expected_rewrite.v2/T-EX02.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/expected_rewrite.v2/T-EX02.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/expected_rewrite.v3/T-EX01.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/expected_rewrite.v3/T-EX01.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/expected_rewrite.v3/T-EX02.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/expected_rewrite.v3/T-EX02.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/expected_rewrite.v3/T-EX04.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/expected_rewrite.v3/T-EX04.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/baseline.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/env/T-PB01.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/env/T-PB01.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/env/T-PB02.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/env/T-PB02.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/env/T-PB03.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/env/T-PB03.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/env/T-PB04.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/env/T-PB04.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/env/T-PB05.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/env/T-PB05.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/env/T-PB06.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/env/T-PB06.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/env/T-PB07.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/env/T-PB07.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/env/T-PB08.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/env/T-PB08.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/env/T-PB09.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/env/T-PB09.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/env/T-PB10.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/env/T-PB10.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/env/T-PB11.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/env/T-PB11.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/frame-faces/T-PB01.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/frame-faces/T-PB02.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/frame-faces/T-PB03.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/frame-faces/T-PB04.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/frame-faces/T-PB05.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/frame-faces/T-PB06.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/frame-faces/T-PB07.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/frame-faces/T-PB08.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/frame-plan/T-PB01.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/frame-plan/T-PB02.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/frame-plan/T-PB03.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/frame-plan/T-PB04.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/frame-plan/T-PB05.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/frame-plan/T-PB06.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/frame-plan/T-PB07.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/frame-plan/T-PB08.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/frame-roof/T-PB01.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/frame-roof/T-PB02.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/frame-roof/T-PB03.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/frame-roof/T-PB04.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/frame-roof/T-PB05.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/frame-roof/T-PB06.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/frame-roof/T-PB07.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/frame-roof/T-PB08.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/int/T-PB09.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/int/T-PB09.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/int/T-PB11.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/int/T-PB11.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/sub/T-PB01.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/sub/T-PB01.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/sub/T-PB02.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/sub/T-PB02.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/sub/T-PB03.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/sub/T-PB03.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/sub/T-PB04.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/sub/T-PB04.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/sub/T-PB05.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/sub/T-PB05.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/sub/T-PB06.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/sub/T-PB06.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/sub/T-PB07.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/sub/T-PB07.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/sub/T-PB08.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/sub/T-PB08.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/sub/T-PB09.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/sub/T-PB09.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/sub/T-PB10.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/sub/T-PB10.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/sub/T-PB11.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/sub/T-PB11.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/svc/T-PB10.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v15/svc/T-PB10.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/baseline.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/env/T-PB01.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/env/T-PB01.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/env/T-PB02.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/env/T-PB02.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/env/T-PB03.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/env/T-PB03.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/env/T-PB04.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/env/T-PB04.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/env/T-PB05.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/env/T-PB05.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/env/T-PB06.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/env/T-PB06.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/env/T-PB07.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/env/T-PB07.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/env/T-PB08.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/env/T-PB08.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/env/T-PB09.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/env/T-PB09.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/env/T-PB10.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/env/T-PB10.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/env/T-PB11.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/env/T-PB11.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/int/T-PB09.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/int/T-PB09.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/int/T-PB11.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/int/T-PB11.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/sub/T-PB01.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/sub/T-PB01.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/sub/T-PB02.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/sub/T-PB02.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/sub/T-PB03.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/sub/T-PB03.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/sub/T-PB04.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/sub/T-PB04.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/sub/T-PB05.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/sub/T-PB05.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/sub/T-PB06.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/sub/T-PB06.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/sub/T-PB07.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/sub/T-PB07.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/sub/T-PB08.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/sub/T-PB08.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/sub/T-PB09.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/sub/T-PB09.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/sub/T-PB10.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/sub/T-PB10.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/sub/T-PB11.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/sub/T-PB11.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/svc/T-PB10.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/house.v16/svc/T-PB10.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/keyset_fix.v1/fix/T-FX01.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/keyset_fix.v1/fix/T-FX01.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/keyset_fix.v1/fix/T-FX02.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/keyset_fix.v1/fix/T-FX02.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/keyset_fix.v1/fix/T-FX03.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/keyset_fix.v1/fix/T-FX03.run-2.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/symbols.v1/baseline.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/prompt-bench/symbols.v1/symbols/T-PS01.run-1.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/rooms/F-007-P003.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/rooms/F-008-P024.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/ruler/F-009-ff.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/ruler/F-009-gf.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/ruler/holdout/F-005-P321.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/ruler/holdout/F-005-P322.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/ruler/holdout/F-007-P001.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/ruler/holdout/F-007-P002.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/ruler/holdout/F-008-P022.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/ruler/holdout/F-008-P023.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/ruler/holdout/F-011-P645.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/ruler/holdout/F-011-P646.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/ruler/holdout/F-012-P334.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/ruler/scale.json` | DELETE | fixture of a deleted test |
| `tests/fixtures/tech-golden/l3/p142/keyset.json` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3/p142/pages.json` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3/p142/transcripts/P001.md` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3/p142/transcripts/P002.md` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3/p142/transcripts/P003.md` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3/p142/transcripts/P004.md` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3/pdf.sha256` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3/run-1/answers.json` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3/run-1/pages.json` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3/run-1/test1-accepted.json` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3/run-1/transcripts/P001.md` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3/run-1/transcripts/P002.md` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3/run-1/transcripts/P003.md` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3/run-1/transcripts/P004.md` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3/run-2/answers.json` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3/run-2/pages.json` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3/run-2/test1-accepted.json` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3/run-2/transcripts/P001.md` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3/run-2/transcripts/P002.md` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3/run-2/transcripts/P003.md` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3/run-2/transcripts/P004.md` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3b/pdf.sha256` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3b/run-1/answers.json` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3b/run-1/pages.json` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3b/run-1/test1-accepted.json` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3b/run-1/transcripts/P001.md` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3b/run-1/transcripts/P002.md` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3b/run-1/transcripts/P003.md` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3b/run-1/transcripts/P004.md` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3b/run-1/transcripts/P005.md` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3b/run-1/transcripts/P006.md` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3b/run-1/transcripts/P007.md` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3b/run-2/answers.json` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3b/run-2/pages.json` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3b/run-2/test1-accepted.json` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3b/run-2/transcripts/P001.md` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3b/run-2/transcripts/P002.md` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3b/run-2/transcripts/P003.md` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3b/run-2/transcripts/P004.md` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3b/run-2/transcripts/P005.md` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3b/run-2/transcripts/P006.md` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3b/run-2/transcripts/P007.md` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3s/answers.json` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3s/grounds.json` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/fixtures/tech-golden/l3s/keyset.json` | DELETE | fixtures of old-route tech golden (stage_score, l3) |
| `tests/gitinit.py` | KEEP | test helpers |
| `tests/shell.py` | KEEP | test helpers |
| `tests/tech_golden/l1.py` | KEEP | tech golden for the scorer (ADR 0066); drop cases of deleted code |
| `tests/tech_golden/l1/T-L1-01.json` | KEEP | tech golden for the scorer (ADR 0066); drop cases of deleted code |
| `tests/tech_golden/l1/T-L1-02.json` | KEEP | tech golden for the scorer (ADR 0066); drop cases of deleted code |
| `tests/tech_golden/l1/T-L1-03.json` | KEEP | tech golden for the scorer (ADR 0066); drop cases of deleted code |
| `tests/tech_golden/l1/T-L1-04.json` | KEEP | tech golden for the scorer (ADR 0066); drop cases of deleted code |
| `tests/tech_golden/l1/T-L1-05.json` | KEEP | tech golden for the scorer (ADR 0066); drop cases of deleted code |
| `tests/tech_golden/l1/T-L1-06.json` | KEEP | tech golden for the scorer (ADR 0066); drop cases of deleted code |
| `tests/tech_golden/l1/T-L1-07.json` | KEEP | tech golden for the scorer (ADR 0066); drop cases of deleted code |
| `tests/tech_golden/l1/T-L1-08.json` | KEEP | tech golden for the scorer (ADR 0066); drop cases of deleted code |
| `tests/tech_golden/l1/T-L1-09.json` | KEEP | tech golden for the scorer (ADR 0066); drop cases of deleted code |
| `tests/tech_golden/l1/T-L1-10.json` | KEEP | tech golden for the scorer (ADR 0066); drop cases of deleted code |
| `tests/tech_golden/l1/T-L1-11.json` | KEEP | tech golden for the scorer (ADR 0066); drop cases of deleted code |
| `tests/tech_golden/l1/T-L1-12.json` | KEEP | tech golden for the scorer (ADR 0066); drop cases of deleted code |
| `tests/tech_golden/l1/T-L1-13.json` | KEEP | tech golden for the scorer (ADR 0066); drop cases of deleted code |
| `tests/tech_golden/l2.py` | DELETE | tech golden of the old house/inventory route |
| `tests/tech_golden/l2/T-L2/firm-placements.json` | DELETE | tech golden of the old house/inventory route |
| `tests/tech_golden/l2/T-L2/house-answers.json` | DELETE | tech golden of the old house/inventory route |
| `tests/tech_golden/l2/T-L2/keyset-answer.json` | DELETE | tech golden of the old house/inventory route |
| `tests/tech_golden/l2/T-L2/pages.json` | DELETE | tech golden of the old house/inventory route |
| `tests/tech_golden/l2/T-L2/specs-digest-answer.json` | DELETE | tech golden of the old house/inventory route |
| `tests/tech_golden/l2/T-L2/transcripts/P001.md` | DELETE | tech golden of the old house/inventory route |
| `tests/tech_golden/l2/T-L2/transcripts/P002.md` | DELETE | tech golden of the old house/inventory route |
| `tests/tech_golden/l2/T-L2/transcripts/P003.md` | DELETE | tech golden of the old house/inventory route |
| `tests/tech_golden/l2/T-L2/transcripts/P004.md` | DELETE | tech golden of the old house/inventory route |
| `tests/tech_golden/l2/T-L2/transcripts/P005.md` | DELETE | tech golden of the old house/inventory route |
| `tests/tech_golden/l2/T-L2/transcripts/P006.md` | DELETE | tech golden of the old house/inventory route |
| `tests/tech_golden/l2/T-L2/transcripts/P007.md` | DELETE | tech golden of the old house/inventory route |
| `tests/tech_golden/l2/T-L2/transcripts/P008.md` | DELETE | tech golden of the old house/inventory route |
| `tests/tech_golden/l2/T-L2/transcripts/P009.md` | DELETE | tech golden of the old house/inventory route |
| `tests/tech_golden/l2/test_tech_l2_wallpic.py` | DELETE | tech golden of the old house/inventory route |
| `tests/tech_golden/l2/tl2_wallpic_plan.py` | DELETE | tech golden of the old house/inventory route |
| `tests/tech_golden/l3/__init__.py` | DELETE | tech golden of the old house/inventory route |
| `tests/tech_golden/l3/draw.py` | DELETE | tech golden of the old house/inventory route |
| `tests/tech_golden/l3/draw_big.py` | DELETE | tech golden of the old house/inventory route |
| `tests/tech_golden/l3/run.py` | DELETE | tech golden of the old house/inventory route |
| `tests/test_alt_units.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_bands.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_bim_compare.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_bim_plans.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_bim_reader.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_code_pull.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_compare.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_count_once.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_demo_pack.py` | DELETE | tests deleted code |
| `tests/test_detail_items.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_dictionary.py` | DELETE | tests deleted code |
| `tests/test_draft_takeoff.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_draft_v13.py` | DELETE | tests deleted code |
| `tests/test_drawing_tags.py` | DELETE | tests deleted code |
| `tests/test_drawn.py` | DELETE | tests deleted code |
| `tests/test_drawn_bench.py` | DELETE | tests deleted code |
| `tests/test_drawn_check.py` | DELETE | tests deleted code |
| `tests/test_drawn_set.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_dropbox_map.py` | DELETE | tests deleted code |
| `tests/test_evals.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_evals_agreement.py` | DELETE | tests deleted code |
| `tests/test_evals_gross_view.py` | DELETE | tests deleted code |
| `tests/test_extract_house.py` | DELETE | tests deleted code |
| `tests/test_extract_layercheck.py` | DELETE | tests deleted code |
| `tests/test_extract_layermeaning.py` | DELETE | tests deleted code |
| `tests/test_extract_measures.py` | DELETE | tests deleted code |
| `tests/test_extract_outline.py` | DELETE | tests deleted code |
| `tests/test_extract_pages.py` | DELETE | tests deleted code |
| `tests/test_extract_rooms.py` | DELETE | tests deleted code |
| `tests/test_extract_ruler.py` | DELETE | tests deleted code |
| `tests/test_extract_transcripts.py` | DELETE | tests deleted code |
| `tests/test_extract_vectors.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_fillcheck.py` | DELETE | tests deleted code |
| `tests/test_fixtures_no_home_paths.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_gates.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_golden_build.py` | DELETE | tests deleted code |
| `tests/test_grill.py` | DELETE | tests deleted code |
| `tests/test_house8.py` | DELETE | tests deleted code |
| `tests/test_judge.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_judge_flow.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_judge_node.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_judge_nrm.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_keyed_draft.py` | DELETE | tests deleted code |
| `tests/test_keyset.py` | DELETE | tests deleted code |
| `tests/test_keyset_rules.py` | DELETE | tests deleted code |
| `tests/test_keyset_v3.py` | DELETE | tests deleted code |
| `tests/test_keyset_v4.py` | DELETE | tests deleted code |
| `tests/test_kinds.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_live.py` | DELETE | tests deleted code |
| `tests/test_live_page.py` | DELETE | tests deleted code |
| `tests/test_loop.py` | DELETE | tests deleted code |
| `tests/test_measure_key.py` | DELETE | tests deleted code |
| `tests/test_measure_key_flow.py` | DELETE | tests deleted code |
| `tests/test_measurement.py` | DELETE | tests deleted code |
| `tests/test_measurement_services.py` | DELETE | tests deleted code |
| `tests/test_miss_buckets.py` | DELETE | tests deleted code |
| `tests/test_mock_dropbox.py` | DELETE | tests deleted code |
| `tests/test_money_right.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_money_weights.py` | DELETE | tests deleted code |
| `tests/test_night.py` | ASK | goes with tools/night.py |
| `tests/test_nodes.py` | DELETE | tests deleted code |
| `tests/test_nrm_map.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_nrm_rules.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_oracle.py` | DELETE | tests deleted code |
| `tests/test_parking.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_planning_takeoff.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_plugin_package.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_prompt_bench.py` | DELETE | tests deleted code |
| `tests/test_prompt_bench_expected.py` | DELETE | tests deleted code |
| `tests/test_prompt_bench_keyset_fix.py` | DELETE | tests deleted code |
| `tests/test_public_api.py` | ASK | goes with takeoff/quantities.py (ADR 0062) |
| `tests/test_qty_compare.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_qty_groups.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_release.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_review.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_review_file_from_draft.py` | DELETE | tests deleted code |
| `tests/test_review_runner.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_review_stdlib.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_route_end_to_end.py` | DELETE | tests deleted code |
| `tests/test_run_speed.py` | DELETE | tests deleted code |
| `tests/test_schedules.py` | DELETE | tests deleted code |
| `tests/test_scorecard.py` | DELETE | tests deleted code |
| `tests/test_short_circuit.py` | DELETE | tests deleted code |
| `tests/test_split_calls.py` | DELETE | tests deleted code |
| `tests/test_stage_score.py` | DELETE | tests deleted code |
| `tests/test_step2.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_storey_join.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_sync.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_takeoff_loop.py` | DELETE | tests deleted code |
| `tests/test_tasks.py` | DELETE | tests deleted code |
| `tests/test_tech_golden_l1.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_tech_golden_l2.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_l2_rules.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_l2_specs.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_l3.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_l3s.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_l3s2.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w1100.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w1101.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w1102.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w1105.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w1107.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w1108.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w1110.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w1111.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w1113.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w1114.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w1116.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w1120.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w1121.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w1122.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w1123.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w1125.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w1127.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w1128.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w1130.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w1134.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w1139.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w159.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w163.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w164.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w167.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w169.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w173.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w175.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w179.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w180.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w181.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w182.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w183.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w184.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w186.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w187.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w191.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w192.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w193.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w195.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w197.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w198.py` | DELETE | tech golden of deleted code |
| `tests/test_tech_golden_w199.py` | DELETE | tech golden of deleted code |
| `tests/test_totals.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_trace.py` | DELETE | tests deleted code |
| `tests/test_wallpic.py` | DELETE | tests deleted code |
| `tests/test_wallruns.py` | DELETE | tests deleted code |
| `tests/test_where_topics.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/test_xlsx.py` | KEEP | tests kept code (gates, plugin core, scorer, BIM) |
| `tests/ui/live_view.html` | PLUGIN | live page UI tests (plugin live-view) |
| `tests/ui/roundtrip.js` | PLUGIN | live page UI tests (plugin live-view) |
| `tests/ui/suite.js` | PLUGIN | live page UI tests (plugin live-view) |
| `tools/demo_pack.py` | DELETE | old demo pack |
| `tools/dropbox_map.py` | DELETE | Dropbox discovery, done once (ADR 0015/0016) |
| `tools/dropbox_read.py` | DELETE | Dropbox discovery, done once (ADR 0015/0016) |
| `tools/dropbox_score.py` | DELETE | Dropbox discovery, done once (ADR 0015/0016) |
| `tools/gates.py` | KEEP | gates and loop tools |
| `tools/gates_boot.py` | KEEP | gates and loop tools |
| `tools/golden_build.py` | DELETE | Dropbox discovery, done once (ADR 0015/0016) |
| `tools/index.py` | KEEP | gates and loop tools |
| `tools/mock_dropbox.py` | DELETE | Dropbox discovery, done once (ADR 0015/0016) |
| `tools/next_id.py` | KEEP | gates and loop tools |
| `tools/night.py` | ASK | night run (ADR 0039/0040): still used 15 Dec? Florin decides |
| `tools/night/manager.v1.md` | ASK | night run (ADR 0039/0040): still used 15 Dec? Florin decides |
| `tools/night/manager.v2.md` | ASK | night run (ADR 0039/0040): still used 15 Dec? Florin decides |
| `tools/night/manager.v3.md` | ASK | night run (ADR 0039/0040): still used 15 Dec? Florin decides |
| `tools/night/worker.v1.md` | ASK | night run (ADR 0039/0040): still used 15 Dec? Florin decides |
| `tools/parking.py` | KEEP | gates and loop tools |
| `tools/release.py` | KEEP | gates and loop tools |
| `tools/review.py` | KEEP | gates and loop tools |
| `tools/review/code.md` | KEEP | push review prompt and schema (gates) |
| `tools/review/context.md` | KEEP | push review prompt and schema (gates) |
| `tools/review/findings.schema.json` | KEEP | push review prompt and schema (gates) |
| `tools/review/system.md` | KEEP | push review prompt and schema (gates) |
| `tools/where.py` | KEEP | gates and loop tools |
| `uv.lock` | KEEP | repo basics |

</details>
