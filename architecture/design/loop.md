# Loop engineering

> Where am I: [map](../README.md) → **loop**.

How the work is done: who decides, who builds, and the checks on the way. The same pattern as planning-harvest,
smaller.

## Who does what

```mermaid
flowchart LR
    f["Florin<br/>decides, says yes"] <--> m["Manager session<br/>plans, briefs, reviews, merges"]
    m -->|"brief with item ID"| s["Stream sessions<br/>(cloud)"]
    m -->|"short side task"| fk["Forks and helper agents<br/>research, search, review"]
    s -->|"report"| m
    fk -->|"summary"| m
    s --> b[("branch")]
    m --> b
    b -->|"PR, every check green:<br/>Andrei merges (ADR 0011)"| main[("main")]
```

- **Florin** owns decisions. The manager says what it will do in a few lines and waits for a yes.
- **Manager** keeps the [work plan](../../requirements/workplan.md), writes briefs, reviews, merges branches.
- **Stream sessions** do one item at a time from a brief, and report back: what changed, tests, what is left.
- **Forks and helper agents** do short side tasks: web research, searching stored documents, blind reviews.
  Their summaries go to the manager; their mistakes are checked before use.
- All sessions run in the cloud. Firms' laptops run only the Claude app and the plugin.

## The loop for one work item

```mermaid
flowchart LR
    b["Brief<br/>(item ID)"] --> d["1 diagram, doc"]
    d --> c["2 skill or code<br/>3 tests"]
    c --> cm{"git commit gate:<br/>item ID, blocked files,<br/>secrets, gate files,<br/>parking-lot priority"}
    cm -- no --> x1["blocked, reason"]
    cm -- yes --> p{"git push gate:<br/>push alone in its call,<br/>HEAD only, cap,<br/>commit checks,<br/>sync: pictures, docs"}
    p -- no --> x2["blocked, reason"]
    p -- yes --> wt["worktree at HEAD:<br/>pytest 1200 s,<br/>parallel (xdist);<br/>gate tests only if<br/>a gate file changed"]
    wt --> rv{"tools/review.py<br/>claude -p, 240 s<br/>ship?"}
    rv -- "fix first" --> x3["blocked, findings<br/>2 in a row: branch refused"]
    rv -- ship --> rec["commit reviews/&lt;tree&gt;.json"] --> ci["CI: gates.py ci<br/>same checks + record"]
    ci --> r["manager reads<br/>the diff"] --> mg["merge gate:<br/>test, actionlint green,<br/>head record ship<br/>(or skipped)"]
```

## The gates

Spec: [ADR 0005](../../decisions/0005-team-and-review-loop.md) section 3. Code: `tools/gates.py` (its docstring is
the full list), `tools/review.py`, rubrics in `tools/review/`. Every gate fails closed: a crash, bad input or a
timeout exits 2 with a reason. In `.claude/settings.json` the hook and SessionStart commands (through `tools/gates_boot.py`) end in `|| exit 2`,
so even a SyntaxError (exit 1) blocks. Stop does not: there a crash must end the turn, not loop.
A hook that Claude Code kills for time (1800 s) does not block: the command runs. So `gates_boot.py` ends the hook
itself at 1785 s with exit 2, after killing the gate's live pytest or review tree and dropping its push worktree
(10 s at most, so 1795 s, still under 1800 s); the gate kills the whole process tree of a run that overstays (on Windows, killing `uv` alone left
pytest holding the pipes; a push went out that way, P117). Gate paths are compared in any letter case.
git options that run a command or write a file (`--output`, `--open-files-in-pager`, `--ext-diff`, `--textconv`, `grep -O`) are refused in any short or quoted form, and `git-push` or `git-send-pack` by full path counts as `git push`.

| Hook (`.claude/settings.json`) | What it does |
|---|---|
| SessionStart | Prints the brief for the branch's item ID, the branch and a rules digest. Saves the start HEAD in `.git/bt-session-<id>`. Installs the git commit hooks. |
| PreToolUse: Bash | Finds `git` anywhere a command can start (`bash -c`, `$( )`, quotes, `/usr/bin/git`, `--no-pager`, aliases). Commit gate, push gate (never while on `main`), no `git notes` writes, no plumbing that writes commits, no `gh api` writes to contents, refs or merges, except the one gated merge of a green PR into `main`. |
| PreToolUse: PowerShell | The gate reads bash only, so PowerShell gets an allowlist of reads (`Get-ChildItem`, `Get-Content`, `Select-String`, `git log/status/diff/show`...) and nothing else, on every branch: no `Set-Location` (PowerShell keeps its folder between calls), no `>`, no `&` or `.`. Use the Bash tool. |
| PreToolUse: Edit, Write | Gate files (`.claude/settings*.json`, `tools/gates.py`, `tools/gates_boot.py`, `tools/review.py`, `tools/review/`) change only on `claude/gates-*`. `reviews/` is written only by the push gate. **Where first** (W1.34): no Edit or Write to a file in the repo until this session has asked `tools/where.py` once (below). |
| Stop | Your own commits unpushed or unreviewed: the turn goes on, at most twice. `BLOCKED: <reason>` ends it, and so do a second try in a row (`stop_hook_active`) and any crash ("left unreviewed"), so it never loops. Logged in `.git/bt-loop.log`. |

- **Parking lot** (ADR 0069, `parking_problem`): a commit, push or CI range that leaves an open row of
  `requirements/parking-lot.md` without `ship`, `next` or `later`, or with more than 10 `ship` rows, is refused.
- **Commit message**: first line starts with an item ID (`W1.2: ...`, `P3: ...`), or `Merge`, `Revert`,
  `Work plan:`. `Review:` is for review record commits only.
- **Blocked files**: drawings and documents (`.pdf`, `.dwg`, `.dxf`, `.xlsx`, `.xls`, `.doc`, `.docx`, `.zip`);
  anything under `samples/`; take-off outputs (`review.v*.json`, `review.md`, `review.csv`, any `.csv`) outside
  `examples/` and `tests/`, except the score ledgers `evals/scores.csv` and `evals/totals.csv` (counts and
  ratios, no firm lines; ADR 0030); images (`.png`, `.jpg`, `.jpeg`, `.gif`, `.tif`, `.tiff`, `.webp`, `.bmp`, `.heic`)
  outside `architecture/img/`; anything that looks like a key or a password.
- **Push alone**: `git push` gets its own Bash call; only read-only commands (`git log`, `tail`...) may sit beside
  it. The hook runs before the call, so it checks the HEAD it sees then: a `commit && push` in one call pushed
  309bc5a with no review. Commit and merge first, then push in a new call. No `git -C`, `--git-dir` or `GIT_DIR=` with a push.
- **Push**: only HEAD, to the current branch. Every commit in the push passes the commit checks. Then pytest and the
  headless review run in a git worktree at HEAD. pytest gets 1200 s; the gate's own tests (marker gate_suite) run only when the push changes a gate file or their test files; otherwise the gate deselects what pyproject's addopts deselects, plus gate_suite (W1.152) (a git error or an empty file list counts as a change: fail closed), CI runs all (the full suite took 364 s on a 12-core laptop, 766 s in a fresh worktree under load;
  12 Dec 2026; 300 s killed it), and the whole push 1770 s (hook 1800 s; 12 Dec 2026: checks before pytest took about 180 s). A suite near its limit leaves no time for a fresh review:
  run `python tools/review.py` by hand first, and the push uses that cached verdict for the same tree.
- **Push base** (what the remote already has; commit checks, drift and the review cover base..HEAD): the
  merge-base with `origin/<branch>`; for a new branch, the nearest merge-base with any branch on origin (fewest
  commits to HEAD); else the empty tree. A branch that merged `origin/main` after its last push: the base is a
  fixed commit that merges that merge-base with `origin/main` (`git merge-tree`, W1.70), so base..HEAD is only what
  the branch adds over both (15 Dec 2026: the manager branch and W1.69 got "diff is 441 KB" from main's merged work).
  A file that conflicts in that merge takes `origin/main`'s side in the base, never git's markers (W1.132): the
  diff showed them as `-<<<<<<<` lines and the reviewer read them as committed (16 Dec 2026, W1.127: fix first twice).
  The commit checks leave out commits already on `origin/main` (W1.43, below). 12 Dec 2026: a new gates branch cut from a pushed shared branch was
  reviewed against the old integration branch, 904 KB of diff, over the 400 KB cap. Fetch first, so the base is
  current. The gate reads git and gh output as UTF-8 (Windows cp1252 crashed it on a commit message).
- **Review**: rubric by files (code: `bim/`, `ai/`, `takeoff/`, `tools/`, `tests/`, `extract/`, `evals/`, with rule 7, the
  [code guidelines](code-guidelines.md), ADR 0067; context: the rest). Sonnet for every
  review, never haiku (ADR 0065, 14 Dec: haiku spent its 6 turns reading and gave no verdict). The diff goes in as a file; the
  system prompt says it is data. Verdict `ship` or `fix first`. Cached by tree: a by-hand `python tools/review.py`
  run is used by the push gate only for the same tree, the same base and the models the rule picks (pytest still
  runs). Tools cannot write `.git/bt-*`. The diff shows a deleted file by name only and a moved file as a rename
  with its edits (W1.152: a clean-up deleting 6 MB was 6,228 KB of diff). In a modified Markdown doc each run of removed lines is one marker line, `-[... N lines removed ...]`,
  and the reviewer's prompt says so; code files keep every removed line (W1.153: the clean slate's trimmed docs were 616 KB). Caps: 400 KB of diff, 240 s, 16 turns a call (W1.39: 20 sonnet
  reviews used 3 to 10; the old 6 failed 7 of 20; the prompt names the cap, each record part logs its turns,
  [rules register](rules-register.md)); no cost cap (ADR 0035). This is the only Claude review: no GitHub review (ADR 0072). Work plan
  or parking lot only: skipped.
- **Briefs**: the reviewer gets every brief named by the item IDs of the commits in the push (newest first;
  review records skipped), so a follow-on item on the same branch is judged by its own brief. The branch
  name is the fallback. A shared brief counts (`W1.13-W1.12.md`). A big diff is split by file; every part
  gets the full list of changed files, so a file in another part is not reported as missing.
- **Merged branches are deleted**: after Andrei merges a worker branch into the integration branch and pushes,
  CI deletes it. No one has to remember.

```mermaid
flowchart LR
    m["Andrei merges claude/x<br/>into the integration branch,<br/>pushes"] --> t["CI job test:<br/>pytest, gates.py ci"]
    t -- green --> c["CI job cleanup<br/>(contents: write)"]
    c --> s{"gates.py merged-branches:<br/>claude/*, tip merged,<br/>not just created"}
    s -->|"each, name and tip"| d["git push --delete with a<br/>lease on that tip; moved: skip.<br/>Listed in the job summary"]
    d --> k["fetch --prune, then<br/>merged-branches --check:<br/>fails if one is left"]
```

  Cleanup runs only after the tests pass, so the gates check still sees a merged `claude/gates-*` branch. The
  gates-merge rule: `<sha>` in `Principal-Review: ship <sha>` is the merge's second parent, and it must be a push-gate
  record commit whose `reviews/<tree>.json` names a `claude/gates-*` branch. While that branch is on the remote, it
  must hold the gate commits. After the delete, the head counts only if an earlier `Principal-Review` merge already
  on the integration branch merged it (so a pull request into `main` passes). Fails closed: a record naming an
  invented or deleted branch with no earlier merge fails, and so does a re-run of the very integration push that
  holds the merge, once its branch is gone. A forged merge of another branch fails. Never deleted: the integration branch, `main`, branches outside `claude/`,
  unmerged branches, and a branch whose tip is on the integration branch's first-parent chain (just created, no
  work yet). Each delete carries a lease on the tip that was checked: if a worker pushed new work since, git
  refuses and the job skips it. Fallback by hand, in its own Bash call:
  `git push --force-with-lease=refs/heads/<b>:<sha> origin --delete <b>`, with `<b> <sha>` from
  `python tools/gates.py merged-branches`; the gate fetches, allows it only for branches the same rule selects
  with that exact tip, and logs each delete in `.git/bt-loop.log`.
- **Records**: `reviews/<tree>.json`, committed by the push gate (the git proxy refuses notes refs), signed when `commit.gpgsign` is set, like a normal commit. The tree is the
  commit's tree without `reviews/`, so the record commit does not change it. Records are never changed or deleted.
- **Reviewer down**: the push is blocked. On `claude/gates-*` only, it goes through as `unreviewed`.
- **Failed-review cap**: two `fix first` in a row on a branch refuse the next push. Report
  `BLOCKED: review failed twice`; the manager decides. Not on the integration branch or `main`: there `fix first`
  blocks that push only.
- **CI** (`.github/workflows/ci.yml`): pytest, then `python tools/gates.py ci <base>..<head>`: the commit checks on
  every commit, a passing record for the pushed tree (not on `main`), and gate-file changes only from
  `claude/gates-*` commits. Off a gates branch they need a merge commit (not on a gates branch) with the line
  `Principal-Review: ship <sha>`, where `<sha>` is the merge's second parent: the gates head the principal engineer
  reviewed. The merge must not change gate files itself. A later gates commit needs a new review.
  **Merges that add no gate change** (W1.23, `checked_merge`): GitHub's "Merge pull request" commit on `main`,
  brought back into the integration branch, has no `Principal-Review` line. It passes when every parent is on
  `origin/main` or `origin/<integration>`, and each gate file it changes (against its first parent) is byte for
  byte the one in a parent already on `origin/<integration>`, where it passed the gates. A gate file the merge
  edits itself, a parent on neither branch, or no integration ref: refused.
  **What is on `main` has passed** (W1.43, `not_on_main`, `main_merge`): only the gated pull request merge writes
  `main` (ADR 0011), so the push gate and CI leave out every commit already on `origin/main` (off `main` only; CI on
  `main` judges its whole range). A branch's own merge of `main` passes when each gate file it changes (against its
  first parent) is byte for byte the one in a parent on `origin/main`; a merge already on `main` is not judged by
  this rule. 14 Dec 2026: every branch that merged `main` after PR #11 and #12 was refused on 808c399 and
  762e979 (gate commits that reached `main` by cherry-pick, no `Principal-Review` merge names them), so no branch
  could take `main` in. A gate commit made on the branch itself, or a merge that rewrites a gate file: still refused.
  The push gate applies the same rule (one function, `range_problems`), so a reviewed merge can be pushed. Fetch
  the gates branch first (`git fetch origin claude/gates-<item>`). A pinned `actionlint` job checks the workflows.
- **No Claude review on GitHub** ([ADR 0072](../../decisions/0072-reviews-run-in-the-push-gate-only.md), W1.48,
  supersedes ADR 0005 s3a and ADR 0010). The push gate's review is the only one; its record
  (`reviews/<tree>.json`, verdict `ship`) is what CI and the merge gate check. **Forgery gap (P17)**: the session
  being reviewed writes that record, so a session set on cheating could forge one. Mitigation: the manager reads
  every diff before a merge. `main` has **no branch protection** (no paid plan), so GitHub does not stop a merge:
  the merge gate below refuses a red check or a missing record.

- **Andrei merges a green pull request into `main`** ([ADR 0011](../../decisions/0011-manager-merges-to-main.md),
  W1.22). One command, alone in its Bash call, and nothing else under `pulls/*/merge`:

```mermaid
flowchart LR
    cmd["gh api -X PUT repos/&lt;owner&gt;/&lt;repo&gt;/pulls/&lt;n&gt;/merge<br/>-f merge_method=merge<br/>(optional -f sha=&lt;head&gt;)"] --> sh{"exact shape,<br/>alone in its call,<br/>this repo?"}
    sh -- no --> x["blocked"]
    sh -- yes --> pr{"gh api GET the PR:<br/>open, base main,<br/>head claude/* of this repo?"}
    pr -- no --> x
    pr -- yes --> fl{"gh api GET compare:<br/>under 300 files,<br/>nothing in .github/?"}
    fl -- no --> x
    fl -- yes --> ck{"gh api GET check runs on the head sha:<br/>all completed, success or skipped;<br/>test, actionlint green"}
    ck -- no --> x
    ck -- yes --> rc{"gh api GET the head's tree and<br/>reviews/&lt;review tree&gt;.json:<br/>verdict ship or skipped<br/>for that tree?"}
    rc -- no --> x
    rc -- yes --> m["merge runs; logged in<br/>.git/bt-loop.log"]
    m --> cl["CI merged-pr-cleanup:<br/>merged-head check, then delete<br/>the head branch, lease on its tip"]
```

  The gate reads the PR, its files and its checks itself, with `gh api` GETs (30 s each), and fails closed: an API
  error, an odd answer, a pending, failed, cancelled or missing check, more than 100 check runs, or another merge
  method blocks. `skipped` counts only for jobs that do not run on that event (the integration cleanup); the two
  named checks (`test`, `actionlint`) must be `success`, from GitHub Actions. Then the head's push-gate record
  (ADR 0072): the gate reads the head's tree (`git/commits`, `git/trees`), makes its review tree (without
  `reviews/`) with `git mktree --missing`, and reads `reviews/<review tree>.json` at the head (`contents`). Missing,
  unreadable, another tree, or a verdict other than `ship` or `skipped` (`unreviewed` included): refused. A PR that changes `.github/` changes the checks themselves:
  the gate refuses it, and Florin merges it. `-f sha=<head>` makes GitHub refuse the merge if new commits land
  after the check. `gh pr merge` stays blocked. **No direct pushes to `main`**: the push gate refuses any push while
  on `main`, and a push from another branch goes only to that branch.
- **The merged head branch is deleted** (`.github/workflows/merged-pr-cleanup.yml`): when a PR into `main` closes
  merged, CI runs the merge commit's `python tools/gates.py merged-head <branch> <sha>`: a `claude/*` branch of this
  repo, its tip on `main`. Then `git push --force-with-lease=refs/heads/<branch>:<sha> origin --delete <branch>`.
  This deletes the integration branch too (ADR 0011 amends ADR 0008); the ordinary cleanup above still never does.
  Work goes on in a fresh `claude/*` branch from `main`.

## Packaging and release (W1.25)

Specs: [ADR 0014](../../decisions/0014-uv-for-python-packaging.md) (uv) and
[ADR 0013](../../decisions/0013-takeoff-core-as-a-library.md) section 1 (release).

```mermaid
flowchart LR
    py["pyproject.toml<br/>only dependency list;<br/>uv pinned"] --> lock[("uv.lock<br/>committed")]
    lock --> pg["push gate:<br/>uv run --locked pytest"]
    lock --> ci["CI: uv lock --check,<br/>uv run --locked pytest"]
    mg["push to main"] --> chk{"tools/release.py check:<br/>tag vX.Y.Z for the<br/>version at the push?"}
    chk -- "tagged, same version<br/>as before the push" --> none["no release"]
    chk -- "error, bad version,<br/>tagged but version changed" --> red["job fails, no release"]
    chk -- "no tag: X.Y.Z" --> b["job build (read-only, no token on disk):<br/>uv build --wheel<br/>builders_takeoff_core-X.Y.Z"]
    b -->|"artifact"| rel["job release (contents: write,<br/>no checkout, no uv):<br/>gh release create vX.Y.Z"]
```

- **uv**: `pyproject.toml` is the only dependency list. The core has none (standard library); the `dev`
  dependency group holds pytest, PyYAML and jsonschema, and `uv sync` installs it. `uv.lock` is committed;
  `[tool.uv] required-version` and CI pin the same uv; `.python-version` says 3.12. The push gate runs
  `uv run --locked pytest` in its worktree: a lock out of step with `pyproject.toml`, or no uv, blocks.
- **CI** (`ci.yml`): `uv lock --check`, `uv run --locked pytest -q`, then `gates.py ci` under uv.
- **Release** (`.github/workflows/release.yml`, on a push to `main` only): `tools/release.py check <before>
  <after> --repo <owner/name>` reads the `[project] version` at the pushed commit, and asks GitHub for tag `vX.Y.Z`
  (`gh api .../git/matching-refs/tags/vX.Y.Z`; it matches by prefix, so only the exact ref counts). No tag yet:
  release it (so 0.1.0, on `main` before this workflow, is released when the workflow lands). Tagged, and the same
  version before the push: nothing to do. Tagged, but the version changed (or the earlier one cannot be read):
  refused, a release is never redone. Unreadable TOML, a version that is not `X.Y.Z`, or a GitHub error: refused.
- **No write token near build code**: two jobs. `build` has a read-only token, checks out with
  `persist-credentials: false`, and gives `GH_TOKEN` to the tag lookup step only. `uv build --wheel` runs the
  build backend (setuptools, pinned exactly in `[build-system]`) with no token in its step or on disk, must give
  exactly `builders_takeoff_core-X.Y.Z-py3-none-any.whl` (the wheel form of `builders-takeoff-core`), and hands it
  on as an artifact. `release` (`contents: write`) has no checkout and no uv: it downloads the wheel and runs
  `gh release create`, which makes the tag at the pushed `main` commit. No session pushes tags. A change to this
  workflow changes `.github/`, so Florin merges it (ADR 0012).

## Where first: where.py, logged and enforced (W1.34)

Every investigation and every brief starts with `python tools/where.py <topic>`. Florin's ask, 13 Dec: a cold
session must find today's method without digging, and must not edit before it has looked.

```mermaid
flowchart LR
    s(["session starts"]) --> q["python tools/where.py topic<br/>(Bash tool)"]
    q --> log[(".git/bt-where.log<br/>time, session, branch,<br/>topic, hits per section")]
    q --> ans["flow doc, doc sections,<br/>code lines, tests, ADRs"]
    e["first Edit or Write<br/>to a file in the repo"] --> g{"hook: a where.py<br/>query in this session?"}
    log --> g
    g -- no --> x["blocked: run where.py first"]
    g -- yes --> ok["edit goes through"]
```

- **Log**: `tools/where.py` appends one JSON line per query to `bt-where.log` in the git common dir (outside git,
  one log for every worktree; `BT_WHERE_LOG` overrides). The session is `CLAUDE_CODE_SESSION_ID`. A failed write
  warns and never costs the answer.
- **Gate** (`where_problem` in `tools/gates.py`): the first Edit, Write, MultiEdit or NotebookEdit of a file in the
  repo is blocked until the session has a line in the log, or the hook has seen a Bash call to `where.py` in this
  session (saved as `where` in `.git/bt-session-<id>`). Files outside the repo (memory, scratch, notes) are not
  checked; nor is hook input with no `session_id` (a caller other than Claude Code). Each block is logged in
  `.git/bt-loop.log` as `where-first`.
- **The message**: "edit <path>: this session has not run tools/where.py yet. Run `python tools/where.py <topic>`
  first (Bash tool), e.g. `python tools/where.py judge`. It names the flow doc, doc sections, code lines, tests and
  ADRs for the topic: read those, then edit. ..."
- **Topics resolve through headings.** where.py matches doc headings, so a decision gets a heading with its words
  (the method doc's headings: inventory, cheap tests, rungs, drawings only, sheet roles, NRM unit, deep dive, pair
  judge). `tests/test_where_topics.py` checks today's topics resolve.

## Parking lot: priority, ship cap, weekly sweep (W1.37, ADR 0069)

Florin, 14 Dec: the parking lot was a pile (135 open rows, none ranked). Now every row is ranked and a session knows
what to pick up.

```mermaid
flowchart LR
    s(["session starts"]) --> b["top open blocker<br/>production/README.md"]
    b -- "none open or blocked" --> t["top ship row<br/>python tools/parking.py"]
    r["new parking-lot row"] --> g{"commit gate:<br/>priority set?<br/>ship rows at most 10?"}
    g -- no --> x["refused, reason"]
    w["weekly: parking.py --stale<br/>later rows unchanged 4 weeks"] --> d["Dropped section,<br/>unless someone argues"]
```

- **Priorities**: `ship` (first customer), `next` (score work), `later` (no rush). Stale or superseded rows move to
  the Dropped section with a reason and date; done rows are removed. IDs are never reused.
- **Ship cap**: 10, in order, most important first. One in means one done or moved down. Florin approves the list.
- **Every session**: the top open production blocker, then the top `ship` row.
- **Weekly sweep**: `python tools/parking.py --stale [--weeks N]` reads git blame dates of each `later` row's line;
  commits listed in `.git-blame-ignore-revs` (a whole-table reformat) are skipped so they do not reset the clock.
- **Transition (W1.40)**: the push gate and CI judge a commit's parking lot only if it, or its first parent's, has
  the Priority column (`parking_judged`). A commit on a base older than W1.37, old format on both sides, passes, so an
  old branch can still merge; the merge commit that brings it onto the new format is judged in full.
- **Code**: `parking_rows` and `parking_problem` in `tools/gates.py` (commit hook, push gate and CI);
  `tools/parking.py` (ship list, stale sweep). Tests: `tests/test_gates.py` (gate), `tests/test_parking.py` (tool,
  and the real file passes, ship rows first).

## Rungs and deep dives (the evals loop)

The work loop above builds code; the evals loop decides whether a change to the take-off is better. It lives in
[the method](method.md): cheap tests on the inventory first, then a rung (one change, two drafts, McNemar), then a deep
dive by stage, whose findings brief the next fix. Never edit a prompt in place: each change is a new `*.vN.md`.

## Specs and the sync gate (W1.12)

Spec: [ADR 0005](../../decisions/0005-team-and-review-loop.md) section 4. Specs first, kept in step with the code.

```mermaid
flowchart LR
    c4["architecture/workspace.dsl<br/>C4: context, containers"] -.->|"worker renders"| img["architecture/img/&lt;view&gt;.svg<br/>+ &lt;view&gt;.src.sha256"]
    fm["architecture/flows.md<br/>code path -> flow doc"] --> fd["flow docs<br/>architecture/design/*.md<br/>Mermaid first"]
    ix["tools/index.py<br/>ast + regex"] --> j[("index.json<br/>git-ignored")]
    wh["where.py topic"] -->|"rebuilds if out of date"| j
    j --> ans["flow doc, doc sections,<br/>code lines, tests, ADRs"]
    img & fm --> g{"sync gate<br/>push gate + CI"}
    g -- "hash stale, or code<br/>changed and doc not" --> x["blocked"]
    g -- "Docs: no change,<br/>because ..." --> lg["passes, logged in<br/>.git/bt-loop.log"]
```

- **Code map**: `python tools/where.py <topic>` before reading code. It rebuilds `index.json` (never committed)
  when any indexed file changed: docs and headings, ADRs and status, modules with functions and line ranges,
  skills, tests and the names they use, the flow map. Same files, same bytes.
  A contract topic (`TOPICS` in `where.py`: dictionary, keyset, scan, house, draft, judge, score, freeze, query,
  node, public api) lists its files of the [data dictionary contract](dictionary/README.md) first, under "Start here".
- **Speed (W1.34).** Every session runs where.py first, so it must be quick (timings: experiment E83).

    ```mermaid
    flowchart LR
        q["where.py query"] --> st["one git status:<br/>tree key"] --> same{"key = index.json's?"}
        same -- "yes" --> ans["answer from the index<br/>no file read, no gates import"]
        same -- "no" --> fp{"content fingerprint<br/>unchanged?"}
        fp -- "yes" --> store["store the new key"] --> ans
        fp -- "no" --> inc["rebuild only files<br/>whose hash changed"] --> ans
    ```
- **Pictures, no renderer**: each picture in `architecture/img/` has `<name>.src.sha256`, one line of
  `sha256sum <diagram source>` output. The gate compares hashes only. Change `workspace.dsl`: render the views again
  and update the hash files. A picture with no hash file, a stale hash, or a hash with no picture blocks.
- **Drift**: each code path in [flows.md](../flows.md) has its flow doc. Over the push (base...HEAD), a mapped path
  changed with its doc unchanged blocks, unless a commit that changes that path says, on a line of its own,
  `Docs: no change, because <reason>`. Each waiver is logged in `.git/bt-loop.log` (in CI: the job log). A row
  naming a doc that is not there blocks. Paths not in the map are not checked.
- One function, `sync_problems` in `tools/gates.py`, in the push gate and in `gates.py ci`, so they agree. Whether
  the code still matches the diagram is a judgement: the review rubric (doc drift), not this gate.
- Fails closed: any git failure (an unknown base or head, a crash, a timeout) blocks with
  "sync gate could not read git". Only a map or picture that is really not in the commit counts as absent.

## Night run (ADR 0039)

```mermaid
flowchart LR
    loop["tools/night.py<br/>plain code"] -->|"every 60 s check;<br/>questions: wake at most every 10 min"| mgr["manager<br/>night/manager.v2.md"]
    mgr -->|"next-brief.md"| loop
    loop -->|"starts"| wk["worker<br/>night/worker.v1.md"]
    wk -->|"questions/*.md<br/>goes on with a default"| loop
    wk -->|"worker/result.md"| loop
    mgr --> d[("decisions.md,<br/>morning report")]
```

Florin starts it on the laptop. The manager decides alone (scope inside its goal, keep or drop, every question)
and never waits. The loop reruns a worker's brief after a usage limit (at most twice); any other worker exit is
written as blocked and the manager decides the next step; a manager that exits runs again on its next wake (at most
every 10 min). It stops a worker after 4 hours and ends on
Florin's `STOP` file (or `--until HH:MM` if he gives one); the manager cannot end it (ADR 0040). State lives in `~/bt-night/<date>`, outside the repo. Hooks and gates stay on.
Tests: `tests/test_night.py` (fake manager and workers, no claude).

## When a gate is broken

`.claude/settings.json` calls `tools/gates_boot.py` (standard library, tiny), which imports and runs `gates.py`.

```mermaid
flowchart LR
    h["hook call"] --> bt{"gates_boot.py:<br/>gates.py imports?"}
    bt -- yes --> gt["gates.py runs<br/>as normal"]
    bt -- "no, on claude/gates-*" --> rp["only Edit/Write of a gate file,<br/>git checkout -- / git restore<br/>of a gate file; else exit 2"]
    bt -- "no, other branch" --> x["everything exit 2"]
    pb["runtime bug in the<br/>Bash parser"] --> fs["fresh session on<br/>claude/gates-fix-*:<br/>Edit does not use the parser"]
```

- A SyntaxError or ImportError in `tools/gates.py`: on a `claude/gates-*` branch, fix it with Edit, or throw the
  change away with `git checkout -- tools/gates.py`. On any other branch everything is blocked: ask the loop engineer.
- A runtime bug in the Bash parser blocks every Bash call. Start a fresh session on a `claude/gates-fix-<item>`
  branch: Edit and Write still work on gate files there.
- The Stop hook never blocks when `gates.py` is broken: the turn ends.

Shortcuts in this set-up are in the [parking lot](../../requirements/parking-lot.md).
