# The gates: what each one checks, and how

> Where am I: [architecture](../ARCHITECTURE.md) → [loop](loop.md) → **this page**. For a session that a gate has stopped, and for whoever changes a
> gate. How the work goes round: [loop](loop.md).

This shows where a gate stands on the way to `main`.

```mermaid
flowchart LR
    e["edit"] --> w{"where first,<br/>big picture first"} --> c["git commit"] --> cg{"commit gate"} --> p["git push"] --> pg{"push gate: checks, sync,<br/>pytest, review"} --> ci{"CI: the same checks,<br/>and the record"} --> m{"merge gate"} --> main[("main")]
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
| SessionStart | Prints the brief for the branch's item ID, the branch, the route in one line with the [principles](../ARCHITECTURE.md#principles) (read from the page, W4.2) and a rules digest. Saves the start HEAD in `.git/bt-session-<id>`. Installs the git commit hooks. |
| PreToolUse: Read | Takes a note of each page under `architecture/` that is opened. Never blocks (its command ends in `exit 0`). |
| PreToolUse: Agent, Task, Workflow, create_session; Edit, Write; `git commit` | **Big picture first** (W4.2): blocked until the pages that matter have been opened ([below](#big-picture-first-w42)). A new session also says what work it is ([open measuring work](#open-measuring-work-w1459)). |
| PreToolUse: Bash | Finds `git` anywhere a command can start (`bash -c`, `$( )`, quotes, `/usr/bin/git`, `--no-pager`, aliases). Commit gate, push gate (never while on `main`), no `git notes` writes, no plumbing that writes commits, no `gh api` writes to contents, refs or merges, except the one gated merge of a green PR into `main`. |
| PreToolUse: PowerShell | The gate reads bash only, so PowerShell gets an allowlist of reads (`Get-ChildItem`, `Get-Content`, `Select-String`, `git log/status/diff/show`...) and nothing else, on every branch: no `Set-Location` (PowerShell keeps its folder between calls), no `>`, no `&` or `.`. Use the Bash tool. |
| PreToolUse: Edit, Write | Gate files (`.claude/settings*.json`, `tools/gates.py`, `tools/gates_boot.py`, `tools/review.py`, `tools/review/`) change only on `claude/gates-*`. `reviews/` is written only by the push gate. **Where first** (W1.34): no Edit or Write to a file in the repo until this session has asked `tools/where.py` once (below). |
| PreToolUse: firm take-offs (Bash, PowerShell, Read, Grep, Glob, Edit, Write; W1.196) | A command or path naming a folder of firm take-off lines (S3 `takeoff/answer-key/`, `takeoff/bt-cloud/drawn-set-v2/`, `takeoff/bt-cloud/ideal-tagged-v2/`, `s3://<bucket>/jobs/`) or a local folder of the same name (with a slash, or bare as a word of the command) is blocked; so are a `cd` into one and a copy of a whole S3 folder above them. Passes when every command in the call is `python -m` `evals.expected_set`, `evals.drawn_set`, `evals.drawn`, `evals.answer_key` or `evals.team` (also behind `uv run`), `aws s3 cp|sync|ls --profile bt-answer-key`, or a `cd` elsewhere. The push gate and CI also fail on code naming them outside those modules and `evals/s3paths.py` (`firm_raw_code_problems`). AWS is the lock: [evals](evals.md), "Who reads what". |
| Stop | Your own commits (never those already on `main`) unpushed or unreviewed: the turn goes on, at most twice. `BLOCKED: <reason>` ends it, and so do a second try in a row (`stop_hook_active`) and any crash ("left unreviewed"), so it never loops. Logged in `.git/bt-loop.log`. |

- **Parking lot** (ADR 0069, `parking_problem`): a commit, push or CI range that leaves an open row of
  `requirements/parking-lot.md` without `ship`, `next` or `later`, or with more than 10 `ship` rows, is refused.
- **Commit message**: first line starts with an item ID (`W1.2: ...`, `P3: ...`), or `Merge`, `Revert`,
  `Work plan:`. `Review:` is for review record commits only.
- **Blocked files**: drawings and documents (`.pdf`, `.dwg`, `.dxf`, `.xlsx`, `.xls`, `.doc`, `.docx`, `.zip`);
  take-off outputs (`review.v*.json`, `review.md`, `review.csv`, any `.csv`) outside
  `tests/`, except the score ledgers `evals/scores.csv`, `evals/totals.csv` and `evals/history.csv` (numbers
  only, no firm lines; ADR 0030); images (`.png`, `.jpg`, `.jpeg`, `.gif`, `.tif`, `.tiff`, `.webp`, `.bmp`, `.heic`)
  outside `architecture/img/`; anything that looks like a key or a password.
- **File names are read as they are** (W1.449, `name_status`, `names`): git puts a name with a dash, an accent or a quote mark in quotes and escapes unless
  asked with `-z`; read that way, such a drawing did not end in `.pdf` and passed. 30 Dec 2026: found by the push review; no such file is in the history.
- **Push alone**: `git push` gets its own Bash call; only read-only commands (`git log`, `tail`...) may sit beside
  it. The hook runs before the call, so it checks the HEAD it sees then: a `commit && push` in one call pushed
  309bc5a with no review. Commit and merge first, then push in a new call. No change of folder with a push (`cd`, `git -C`, `--git-dir`,
  `env -C`, `GIT_DIR=`), but for one `cd /full/path` at the very start.
- **Which checkout is judged** (W4.3, `bash_gates`, `checkout`, `judging`): the one the command acts on. A helper agent
  works in its own worktree, while its live hook runs from the main checkout; until W4.3 its push was judged on the main
  checkout's branch, so an unreviewed branch went out.
  - **Push**: the checkout of the hook's `cwd`, or of one leading `cd /full/path`. To another checkout it must read
    `cd /full/path && git push`, so the push cannot run if the `cd` fails. Checks, pytest, review and record
    are all that branch's. The reviewer is the `review.py` beside the running gate, never one the
    branch brings.
  - **Commit**: the `cwd`'s checkout, and also the one of a leading `cd`. A merge may bring review records in; git is asked
    for that checkout's own merge, as a worktree keeps its `MERGE_HEAD` in its own folder.
  - **Gate files, `reviews/`, where first**: the checkout the file is in, with that checkout's branch. A shell path is
    looked at from the `cwd`, the leading `cd` and both checkouts' tops; beside any other change of folder, from every
    checkout's top. Code (`python -c`) that names a gate file is also judged by the main checkout's branch, as it can
    build any folder.
  - **Stop**: the main checkout, and the `cwd`'s. It runs for the main agent only: there is no Stop hook for a helper agent.
  - No `cwd`, or a `cwd` in no repo or another repo: the main checkout, as before.
- **Push**: only HEAD, to the current branch. Every commit in the push passes the commit checks. Then pytest and the
  headless review run in a git worktree at HEAD. pytest gets 1200 s; the gate's own tests (marker gate_suite) run only when the push changes a gate file or their test files (`GATE_SUITE_FILES`; a marked file missing from it fails a test that every push runs, W4.3b); otherwise the gate deselects what pyproject's addopts deselects, plus gate_suite (W1.152) (a git error or an empty file list counts as a change: fail closed), CI runs all (the full suite took 364 s on a 12-core laptop, 766 s in a fresh worktree under load;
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
  reviewed against an older shared branch, 904 KB of diff, over the 400 KB cap. Fetch first, so the base is
  current. The gate reads git and gh output as UTF-8 (Windows cp1252 crashed it on a commit message).
- **Review**: rubric by files (code: `bim/`, `ai/`, `takeoff/`, `tools/`, `tests/`, `evals/`, with rule 7, the
  [code guidelines](code-guidelines.md), ADR 0067; context: the rest). Sonnet for every
  review, never haiku (ADR 0065, 14 Dec: haiku spent its 6 turns reading and gave no verdict). The diff goes in as a file; the
  system prompt says it is data. Verdict `ship` or `fix first` ([what stops a change](#the-gates)). Cached by tree: a by-hand `python tools/review.py`
  run is used by the push gate only for the same tree, the same base and the models the rule picks (pytest still
  runs). Tools cannot write `.git/bt-*`. The diff shows a deleted file by name only and a moved file as a rename
  with its edits (W1.152: a clean-up deleting 6 MB was 6,228 KB of diff). In a modified Markdown doc each run of removed lines is one marker line, `-[... N lines removed ...]`,
  and the reviewer's prompt says so; code files keep every removed line (W1.153: the clean slate's trimmed docs were 616 KB). Caps: 400 KB of diff, 240 s, 16 turns a call (W1.39: 20 sonnet
  reviews used 3 to 10; the old 6 failed 7 of 20; the prompt names the cap, each record part logs its turns,
  [rules register](rules-register.md)); no cost cap (ADR 0035). This is the only Claude review: no GitHub review (ADR 0072). Work plan
  or parking lot only: skipped.
- **A file that somebody else wrote** (W1.582, [ADR 0271](../../decisions/0271-a-made-file-is-known-by-its-hash.md); `MADE`, `made_on_main`, `not_read` in `tools/review.py`): a library that ships with us is too big for the cap and nobody reads it usefully. One short
  list says path, what, version, licence, where from, recipe and sha256. Where the file's bytes give that hash, the reviewer gets those words in place of its text, and the record keeps them (`not_read`).

```mermaid
flowchart LR
    f["a changed file"] --> l{"on the list,<br/>as main has it?"}
    l -- no --> full["read, and counted<br/>in full: 400 KB"]
    l -- yes --> h{"its bytes give<br/>the list's hash?"}
    h -- "no: one byte is enough" --> full
    h -- yes --> n["told by name, size, hash,<br/>source and recipe:<br/>its text is NOT read"]
```

  **What the gate no longer sees**: the text of a listed file. Nobody reads it at the push: what is in it rests on whoever put the hash on the list. The checks for firm files, keys and passwords still read it.
  Only main's list counts, never the branch's own, and the list is in a gate file: so a file goes on it in a PR that Florin merges, and comes in with a later one. A test holds the list to the files that are in
  (`test_our_own_list_is_data_says_all_that_is_asked_and_holds_the_files_that_are_there`); that the recipe gives these bytes is run by hand, as it needs the network.
- **Briefs**: the reviewer gets every brief named by the item IDs of the commits in the push (newest first;
  review records skipped), so a follow-on item on the same branch is judged by its own brief. The branch
  name is the fallback. A shared brief counts (`W1.13-W1.12.md`). A big diff is split by file; every part
  gets the full list of changed files, so a file in another part is not reported as missing.
- **Records**: `reviews/<tree>.json`, committed by the push gate (the git proxy refuses notes refs), signed when `commit.gpgsign` is set, like a normal commit. The tree is the
  commit's tree without `reviews/`, so the record commit does not change it. Records are never changed or deleted.
- **Reviewer down**: the push is blocked. On `claude/gates-*` only, it goes through as `unreviewed`.
- **Saved branches** (W1.448, [ADR 0210](../../decisions/0210-unfinished-work-goes-up-on-a-saved-branch.md); `saved_problems`): unfinished work, or work the review turned down, goes up as it is on `claude/saved-<name>`.

```mermaid
flowchart LR
    w["unfinished work"] --> s{"claude/saved-*:<br/>firm files, secrets, gate files,<br/>false records, in every commit"}
    s -- "found" --> x["refused"]
    s -- "none" --> gh["safe on GitHub:<br/>no tests, no review"]
    gh -. "never merged:<br/>CI red, merge gate refuses" .-> main[("main")]
    gh -- "picked up again" --> n["new claude/* branch:<br/>tests and the full review"] --> main
```

  Every file under `reviews/` is read too: it must be a record of the tree it is named after, with no secret in it (`saved_record_problems`). A made-up
  record in the right form is not told apart, as on any branch (P17). A branch cut from saved work is reviewed against `main`, never against the saved branch (`default_base` in `tools/review.py`), so nothing slips in
  unreviewed. The CI of a saved branch is always red: that is its sign, not a fault. The Stop hook asks for the push, not for a review.
- **What stops a change** (W1.450, [ADR 0211](../../decisions/0211-a-review-stops-only-real-harm.md)): the reviewer gives each finding a kind; `check_verdict` gives the verdict, never the model.

```mermaid
flowchart LR
    f["a finding"] --> k{"its kind"}
    k -- "wrong number, lost data,<br/>leak, crash" --> x["fix first:<br/>mend, push again,<br/>as often as needed"]
    k -- "remark: a missing test,<br/>scope, doc drift, words" --> l["kept in the record;<br/>the change goes on"] --> r["python tools/review.py<br/>--remarks: the list"]
```

  No cap on tries any more: a second "fix first" does not close the branch name. `main` takes no pushes at all.
- **CI** (`.github/workflows/ci.yml`): pytest in two halves side by side, [no test left out for a missing tool](#no-test-is-left-out-for-a-missing-tool-w1473), then, when both are green, `python tools/gates.py ci <base>..<head>`: the commit checks on
  every commit, a passing record for the pushed tree (not on `main`), and gate-file changes only from
  `claude/gates-*` commits. A gate commit on any other branch is refused, so its PR's `test` check is red and the
  merge gate never takes it.
  **On `main`** (W1.157, `pr_brought`): only PR merges write `main`, and each PR's own CI judged its commits under
  its head branch's name. So CI on `main` passes a gate change that a PR merge brought in (off `main`'s first-parent
  chain), and the PR's merge commit when each gate file it changes equals that file in one of its parents (the merge
  adds no gate change of its own). A plain gate commit on the chain was made on `main` itself: refused. Before
  W1.157 every gates PR left `main` red (the rule wanted a `Principal-Review` merge on the old integration branch).
  **What is on `main` has passed** (W1.43, `not_on_main`, `main_merge`): only the gated pull request merge writes
  `main` (ADR 0011), so the push gate and CI leave out every commit already on `origin/main` (off `main` only; CI on
  `main` judges its whole range). A branch's own merge of `main` passes when each gate file it changes (against its
  first parent) is byte for byte the one in a parent on `origin/main`; a merge already on `main` is not judged by
  this rule. 14 Dec 2026: every branch that merged `main` after PR #11 and #12 was refused on 808c399 and
  762e979 (gate commits that reached `main` by cherry-pick, no `Principal-Review` merge names them), so no branch
  could take `main` in. A gate commit made on the branch itself, or a merge that rewrites a gate file: still refused.
  The push gate applies the same rule (one function, `range_problems`). A range wholly on `origin/main` prints
  `range on main: skipped` (W1.157). A pinned `actionlint` job checks the workflows.
- **No Claude review on GitHub** ([ADR 0072](../../decisions/0072-reviews-run-in-the-push-gate-only.md), W1.48,
  supersedes ADR 0005 s3a and ADR 0010). The push gate's review is the only one; its record
  (`reviews/<tree>.json`, verdict `ship`) is what CI and the merge gate check. **Forgery gap (P17)**: the session
  being reviewed writes that record, so a session set on cheating could forge one. Mitigation: the manager reads
  every diff before a merge. `main` has **no branch protection** (no paid plan), so GitHub does not stop a merge:
  the merge gate below refuses a red check or a missing record.

- **The manager merges a green pull request into `main`** ([ADR 0011](../../decisions/0011-manager-merges-to-main.md),
  W1.22). One command, alone in its Bash call, and nothing else under `pulls/*/merge`:

```mermaid
flowchart LR
    cmd["gh api -X PUT repos/&lt;owner&gt;/&lt;repo&gt;/pulls/&lt;n&gt;/merge<br/>-f merge_method=merge<br/>(optional -f sha=&lt;head&gt;)"] --> sh{"exact shape,<br/>alone in its call,<br/>this repo?"}
    sh -- no --> x["blocked"]
    sh -- yes --> pr{"gh api GET the PR:<br/>open, base main,<br/>head claude/* of this repo?"}
    pr -- no --> x
    pr -- yes --> fl{"gh api GET the PR's files,<br/>page by page (up to 3000):<br/>nothing in .github/,<br/>no gate file?"}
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
  method blocks. `skipped` counts only for jobs that do not run on that event; the two
  named checks (`test`, `actionlint`) must be `success`, from GitHub Actions. Then the head's push-gate record
  (ADR 0072): the gate reads the head's tree (`git/commits`, `git/trees`), makes its review tree (without
  `reviews/`) with `git mktree --missing`, and reads `reviews/<review tree>.json` at the head (`contents`). Missing,
  unreadable, another tree, or a verdict other than `ship` or `skipped` (`unreviewed` included): refused. A PR that changes `.github/` or a gate file
  (`.claude/settings*.json`, `tools/gates.py`, `tools/gates_boot.py`, `tools/review.py`, `tools/review/`; W1.157)
  changes the checks themselves: the gate refuses it, and Florin merges it. `-f sha=<head>` makes GitHub refuse the merge if new commits land
  after the check. `gh pr merge` stays blocked. **No direct pushes to `main`**: the push gate refuses any push while
  on `main`, and a push from another branch goes only to that branch.
- **The merged head branch is deleted** (`.github/workflows/merged-pr-cleanup.yml`): when a PR into `main` closes
  merged, CI runs the merge commit's `python tools/gates.py merged-head <branch> <sha>`: a `claude/*` branch of this
  repo, its tip on `main`. Then `git push --force-with-lease=refs/heads/<branch>:<sha> origin --delete <branch>`.
  Work goes on in a fresh `claude/*` branch from `main`.
- **The board** (`.github/workflows/board.yml`, `tools/board.py`, W1.483) is no gate: it moves the cards of the project board after the labels of the tickets, and stops nothing. Its one key,
  `BOARD_TOKEN`, reaches boards and no code, and the GitHub environment `board` gives it to `main` alone. How: [epics, the board](../../requirements/epics.md#the-board). Tests: `tests/test_board.py`.

## Packaging (W1.25)

Spec: [ADR 0014](../../decisions/0014-uv-for-python-packaging.md) (uv). No package is released: the old take-off
core and its release workflow went with ADR 0095.

```mermaid
flowchart LR
    py["pyproject.toml<br/>only dependency list;<br/>uv pinned"] --> lock[("uv.lock<br/>committed")]
    lock --> pg["push gate:<br/>uv run --locked pytest"]
    lock --> ci["CI: uv lock --check,<br/>uv run --locked --group bim pytest"]
```

- **uv**: `pyproject.toml` is the only dependency list. The `dev` group holds pytest, PyYAML and jsonschema
  (`uv sync`); the `bim` group holds IfcOpenShell and PyMuPDF (`uv sync --group bim`). `uv.lock` is committed;
  `[tool.uv] required-version` and CI pin the same uv; `.python-version` says 3.12. The push gate runs
  `uv run --locked pytest` in its worktree: a lock out of step with `pyproject.toml`, or no uv, blocks.
- **CI** (`ci.yml`): `uv lock --check`, `uv run --locked --group bim pytest -q -n auto --no-missing-tools --half 1` and `--half 2` side by side, then `gates.py ci` under uv. Tests:
  `tests/test_packaging.py`.

## No test is left out for a missing tool (W1.473)

Until 31 Dec 2026 CI and the push gate installed no `bim` group. About 200 tests skipped themselves, the whole run from PDF to draft among them, and the check was
green. GitHub's job is the wall now, and why: [ADR 0220](../../decisions/0220-a-test-left-out-for-a-missing-tool-is-a-failure.md).

```mermaid
flowchart LR
    t["a test or a whole file<br/>skips itself"] --> o{"--no-missing-tools?<br/>(CI)"}
    o -- "no: the push gate,<br/>a person's machine" --> s["skipped; the push gate<br/>says how many"]
    o -- yes --> r{"the reason: could not import ...,<br/>or missing tool: ..."}
    r -- yes --> f["fails, and names the tool"]
    r -- "no: Windows only,<br/>an old git" --> s
```

- **Two halves** (jobs `tests`, then `test`): each test is in one half, by its name (`half_of`). `test`, the check the merge gate wants, starts only when both
  halves are green; a red half leaves it skipped, and the merge gate refuses that. In one job GitHub took 8 min 40 s to 12 min 59 s, against 6 min 25 s to 9 min 34 s before;
  in two halves 6 min 43 s and 8 min 28 s (two runs, 31 Dec 2026), and then under half a minute for `test`.

```mermaid
flowchart LR
    p["a push"] --> a["tests: half 1"] & b["tests: half 2"] --> t["test: the gate's<br/>own checks"] --> m{"merge gate:<br/>test green?"}
```

- **Where**: `tests/conftest.py`. A test that needs a Python package uses `pytest.importorskip`; one that needs a program skips with `missing tool: <name>`.
- **The push gate** installs no `bim` group, so a push waits no longer than before. After a green run it says in one line, also in `.git/bt-loop.log`, how many tests or
  whole files it left out for a missing tool (`LEFT_OUT`, `run_pytest`). So a push can pass and GitHub still be red: the merge gate wants GitHub green.
- **Still by hand**: the tests marked `bim`, `uv run pytest -q -m bim`. They are deselected, not skipped, so this rule does not see them. They take 7 min 41 s alone on 4 cores, so a job
  of their own would make a push wait for them (P314).
- **Time**, the same 4-core machine, 31 Dec 2026: all other tests 7 min 58 s with the `bim` group, 3 min 56 s when about 200 were left out.
- Tests: `tests/test_missing_tools.py`.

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
  (BIM model, reader, bands, pair judge, expected set). `tests/test_where_topics.py` checks today's topics resolve.

## Big picture first (W4.2)

A session, or a helper agent, cannot change or hand out work before it has opened the design. Before W4.2 one
`where.py` query opened every edit, and shell edits and hiring were not covered. Why:
[ADR 0113](../../decisions/0113-big-picture-first.md).

```mermaid
flowchart LR
    s(["session starts"]) --> pr["prints the route<br/>and the principles<br/>(ARCHITECTURE.md)"]
    rd["Read, or a plain cat,<br/>sed, head of a page<br/>under architecture/"] --> log[(".git/bt-opened.log<br/>session, agent, page")]
    e["edit of a repo file"] --> g{"opened: ARCHITECTURE.md<br/>+ the page flows.md<br/>maps to the file?"}
    c["git commit"] -- "every file in it" --> g
    w["start a session<br/>or sub-agent"] --> h{"opened: ARCHITECTURE.md,<br/>bim.md, bim-model.md?"}
    log --> g
    log --> h
    g -- no --> x["blocked: names<br/>the pages to open"]
    h -- no --> x
    g -- yes --> ok["goes through"]
    h -- yes --> ok
    c --> b{"code changed: does the item's<br/>brief name a principle by number<br/>and how the task keeps it?"}
    b -- no --> y["blocked: names<br/>the line to add"]
    b -- yes --> ok
```

- **Opened** (`note_opened`): the Read tool, or `cat`, `sed`, `head`, `tail`, `less` of a page with no pipe and no
  redirect, by a path that is plain from the call's folder (or full, when the call changes folder). A helper agent has its own `agent_id` in the hook input, so it opens the pages itself. The copy in any
  checkout of this repo counts. Taking the note never blocks, even when it crashes: nobody is locked out of reading.
- **Edits and commits** (`big_picture`): the design page is the one of the longest matching row in
  [flows.md](../flows.md). No row, or a page not written yet: ARCHITECTURE.md only. A commit is judged in the checkout
  it runs in, on every changed or untracked file there, so an edit made by the shell is caught too. That checkout is the
  one of the folder the hook input names. One `cd /full/path &&` may start the call: then both folders are judged. Any
  other change of folder beside a commit (`cd`, `git -C`, `env -C`, `GIT_DIR=`, also in `( )` or `bash -c`) is refused:
  commit in its own call. The gate does not follow a `cd` through a shell line; a call with no commit is never blocked.
  A merge leaves out what it takes unchanged from the other side.
- **Starting a session or sub-agent**: the Agent, Task and Workflow tools and any `create_session`. Free: the read-only helpers `Explore`,
  `web-fetch`, `claude-code-guide`, `statusline-setup`.
- **Brief** (`brief_problem`; git commit-msg hook, push gate, CI): a commit that changes `bim/`, `ai/`, `takeoff/`,
  `tools/`, `tests/` or `evals/` (not the score ledgers) needs a brief for its item with `## Principles that apply` and
  a line `- Principle 4: <how the task keeps it>`. Briefs are read as they are at the end of the push, so a brief put
  right later is right. Exempt: briefs on `main` before the merge that brought ADR 0113; merges; `git revert`; CI on
  `main`. The review checks that the lines are true of the diff (code rubric, rule 8).
- **Not checked**: hook input with no `session_id` (not Claude Code), files outside the repo. The headless review runs
  with hooks off; the prototype's `claude -p` calls have no tools, so they only see the SessionStart text.
- **What it cannot do**: it proves a page was opened, not that it was read to the end or understood. It does not see a
  session started by a scheduled task or by `claude -p` in the shell (P261), nor a commit made by `git merge`,
  `cherry-pick` or `rebase` (the push gate still judges those briefs), nor one inside a script it cannot find.
  The live hook is the main checkout's `gates.py`, so the gate is on once that checkout holds it.

Tried on 26 Dec 2026: [the result](../results/gates.md).

## Open measuring work (W1.459)

At most **four** pieces of measuring work are open at once, so that work lands before more is started. All other work is free. Why:
[ADR 0214](../../decisions/0214-at-most-four-pieces-of-measuring-work-open.md).

```mermaid
flowchart LR
    s["open a session"] --> w{"first message:<br/>Work: ..."}
    w -- "no such line" --> x["refused: names<br/>the open pieces"]
    w -- "other, what it is" --> ok["goes through"]
    w -- "measuring, W1.2" --> b{"its item is open already,<br/>or a place is free?"}
    p["git push"] --> sv{"claude/saved-*?"} -- "yes: it goes up,<br/>and holds a place" --> ok
    sv -- no --> f{"changes bim/ or proto/,<br/>against main?"}
    f -- no --> ok
    f -- yes --> o{"its item is open already,<br/>or a place is free?"}
    b -- no --> x
    b -- yes --> ok
    o -- no --> x
    o -- yes --> ok
```

- **Open** (`open_work`): a `claude/*` branch on GitHub that changes `bim/` or `proto/` and is not on `main`. `claude/saved-*` counts: parking frees nothing. Branches with the same item ID are one piece (`pieces`).
- **Saving is never refused** (ADR 0210): unfinished work goes up on `claude/saved-*` with all places taken. It is counted, but over the limit it gives its piece no place: a session or another branch for it waits. Read afresh each time; GitHub out of reach blocks: a git call gives up after 60 s, and the hook has 600 s.
- **A place comes free** when the branch is merged, or Florin deletes it. A gate refuses a session that tries to delete one.
- **Old branches**: those last touched before 30 Dec 2026, 14:00 UTC, are not counted until someone picks one up again.
- **Starting** (`session_problem`; any `create_session`): the line is read from the first message. The push does not trust it: it looks at the files.
- **What it cannot do**: see work that is on no branch on GitHub: five sessions started in one go all pass, and the fifth is stopped at its push, where it can still save; on this machine or in a helper agent; tell whether two open pieces measure the same thing (the manager sees to that); see a session
  Florin starts by hand or a scheduled task (its push is still judged).

## Specs and the sync gate (W1.12)

Spec: [ADR 0005](../../decisions/0005-team-and-review-loop.md) section 4. Specs first, kept in step with the code.

```mermaid
flowchart LR
    src["a diagram source"] -.->|"developer renders"| img["architecture/img/&lt;view&gt;.svg<br/>+ &lt;view&gt;.src.sha256<br/>(none today)"]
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
  A contract topic (`TOPICS` in `where.py`: bim, ifc, reader, validator, wall height, room, door, quantities, score, bands, metrics, accuracy,
  judge, expected set, model calls, review file, tech golden, measurement, definition of done) lists its contract files first, under "Start here".
- **Every pointer lands (W4.9,** `tests/test_doc_pointers.py`**).** A link, a section named in quotes after a page, or a topic whose word is not on
  the page it starts at: the test fails. A moved section takes its pointers with it.
- **Speed (W1.34).** Every session runs where.py first, so it must be quick (timings: experiment E83).

    ```mermaid
    flowchart LR
        q["where.py query"] --> st["one git status:<br/>tree key"] --> same{"key = index.json's?"}
        same -- "yes" --> ans["answer from the index<br/>no file read, no gates import"]
        same -- "no" --> fp{"content fingerprint<br/>unchanged?"}
        fp -- "yes" --> store["store the new key"] --> ans
        fp -- "no" --> inc["rebuild only files<br/>whose hash changed"] --> ans
    ```
- **Pictures, no renderer**: each picture in `architecture/img/` (none today; the folder is empty, and images
  elsewhere stay blocked) has `<name>.src.sha256`, one line of `sha256sum <diagram source>` output. The gate
  compares hashes only. Change a source: render the picture again and update its hash file. A picture with no hash file, a stale hash, or a hash with no picture blocks.
- **Drift**: each code path in [flows.md](../flows.md) has its flow doc. Over the push (base...HEAD), a mapped path
  changed with its doc unchanged blocks, unless a commit that changes that path says, on a line of its own,
  `Docs: no change, because <reason>`. Each waiver is logged in `.git/bt-loop.log` (in CI: the job log). A row
  naming a doc that is not there blocks. Paths not in the map are not checked.
- One function, `sync_problems` in `tools/gates.py`, in the push gate and in `gates.py ci`, so they agree. Whether
  the code still matches the diagram is a judgement: the review rubric (doc drift), not this gate.
- Fails closed: any git failure (an unknown base or head, a crash, a timeout) blocks with
  "sync gate could not read git". Only a map or picture that is really not in the commit counts as absent.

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
  change away with `git checkout -- tools/gates.py`. On any other branch everything is blocked: tell the manager.
- A runtime bug in the Bash parser blocks every Bash call. Start a fresh session on a `claude/gates-fix-<item>`
  branch: Edit and Write still work on gate files there.
- The Stop hook never blocks when `gates.py` is broken: the turn ends.
