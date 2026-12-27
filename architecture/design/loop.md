# Loop engineering

> Where am I: [architecture](../ARCHITECTURE.md) → **loop**.

How the work is done: who decides, who builds, and the checks on the way. The same pattern as planning-harvest,
smaller.

## Who does what

```mermaid
flowchart LR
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
- **Manager**: keeps the [work plan](../../requirements/workplan.md). It starts each developer as a separate session,
  with the role and the brief in the first message, and archives that session once its work is merged.
- **Developer**: a separate session, not a sub-agent of the manager. Its report says what changed, the tests, what is
  left. Its container starts fresh: no memory, no scratch files and no AWS login from earlier sessions. So **a brief must
  stand on its own**: every input is in git, in S3 or in the first message, and it says if an AWS login is needed.
- **Reviewer**: a session or a sub-agent that did not write the work. The headless review in the push gate is one too.
  A fresh-eyes reviewer is given less than the table says: the goal in place of the brief, and no report ([verify](#the-loop-for-one-work-item)).
- **Sub-agent** (also called a helper agent or a fork): still fine inside any session for a short look-up or check: web
  research, searching stored documents, a blind review. It does not build a piece. Whoever started it checks its answer
  before use.
- **Written rules only**: no gate knows a session's role. The merge gate below checks the PR, not who merges it.
- **One name a role.** Older briefs, records and gate messages say "worker", "stream session", "tester" or "loop engineer":
  read developer; in a gate message "start a worker" means starting any session or sub-agent.
- **The answer-key builder is not a role here.** It is a restricted AWS login ([evals](evals.md), "Who reads what"). Being
  a developer does not give it by itself.
- All sessions run in the cloud or on Florin's laptop. Nothing runs on a firm's laptop yet (the old plugin was removed, ADR 0095).

## The loop for one work item

One loop, four parts: the task contract. Its rules are in [AGENTS.md, The task contract](../../AGENTS.md); this is the
picture, and the detail that does not fit there. Why:
[ADR 0119](../../decisions/0119-the-task-contract.md). Diamonds named "gate" are code; the others are people or sessions
keeping a written rule.

```mermaid
flowchart TD
    subgraph h["1. HAND-OFF: manager"]
        b["brief, from the template"] --> rd{"developer: does it<br/>say every line of part 1?"}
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
        cm{"git commit gate:<br/>item ID, blocked files,<br/>secrets, gate files,<br/>parking-lot priority,<br/>pages opened,<br/>principles in the brief"} --> pu{"git push gate:<br/>push alone in its call,<br/>HEAD only, cap,<br/>commit checks,<br/>sync: pictures, docs"}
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
        mg -- yes --> dn["merged: grid updated,<br/>session archived, Florin told"]
    end
    rd -- yes --> dp
    c --> te
    ev -- "a step fails, or worse: back" --> c
    ev -- "verdict, or not run and why" --> cm
    no --> cm
    ci -- report --> fr
    ru -- "fix now: developer,<br/>once" --> c
    rv -- "fix first, once" --> c
    rv -- "fix first, twice in a row:<br/>branch refused" --> b
    ok -- "no: back" --> c
    ok -- "a fix now still open:<br/>stop, new brief" --> b
    ok -- "not evaluated yet:<br/>manager arranges it" --> ev
```

A gate that says no blocks with its reason; the developer mends it, or reports `BLOCKED: <reason>`. Commits are made all
the way along; the picture shows the last one.

**Hand-off.**
- The first message states the role and carries the brief or names it. [The template](../../requirements/briefs/TEMPLATE.md)
  has a heading for every line of part 1. A docs-only task answers some with "none, because ...".
- The brief says how many jobs and floors have the problem (step 1 of evaluate), so nobody builds for one drawing without
  knowing it.
- The eval, the marks and the decision rule come first, in a pushed commit, so the public order shows they were not fitted to the result.
- "Seen" means a job or floor whose drawings, readings or scores the builder used or looked at before the work. Its result
  is reported as known, never as blind. The holdout is not touched ([evals](evals.md)).

**Develop.** For a miss on a real plan, the failing small case is a flavour: [testing](testing.md).

**Test.** The drawing reader's PDF tests need the `bim` group (`uv sync --group bim`). Without it they skip and the run is
still green. The push gate and CI run without it, so the developer's own run is the only one that covers them. Tests
marked `bim` are left out by default too: `uv run pytest -q -m bim` (about 9 minutes with `-n 4`). They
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
- **Three verdicts: better, worse, not proven.** "Not proven" comes with its reason. Such a change is kept only if it fixes a known, named fault and harms nothing, and it is labelled so.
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
- The push review stays as it is: automatic, reads only, two "fix first" in a row stop the branch.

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
| PreToolUse: Agent, Task, Workflow, create_session; Edit, Write; `git commit` | **Big picture first** (W4.2): blocked until the pages that matter have been opened ([below](#big-picture-first-w42)). |
| PreToolUse: Bash | Finds `git` anywhere a command can start (`bash -c`, `$( )`, quotes, `/usr/bin/git`, `--no-pager`, aliases). Commit gate, push gate (never while on `main`), no `git notes` writes, no plumbing that writes commits, no `gh api` writes to contents, refs or merges, except the one gated merge of a green PR into `main`. |
| PreToolUse: PowerShell | The gate reads bash only, so PowerShell gets an allowlist of reads (`Get-ChildItem`, `Get-Content`, `Select-String`, `git log/status/diff/show`...) and nothing else, on every branch: no `Set-Location` (PowerShell keeps its folder between calls), no `>`, no `&` or `.`. Use the Bash tool. |
| PreToolUse: Edit, Write | Gate files (`.claude/settings*.json`, `tools/gates.py`, `tools/gates_boot.py`, `tools/review.py`, `tools/review/`) change only on `claude/gates-*`. `reviews/` is written only by the push gate. **Where first** (W1.34): no Edit or Write to a file in the repo until this session has asked `tools/where.py` once (below). |
| PreToolUse: firm take-offs (Bash, PowerShell, Read, Grep, Glob, Edit, Write; W1.196) | A command or path naming a folder of firm take-off lines (S3 `takeoff/answer-key/`, `takeoff/bt-cloud/drawn-set-v2/`, `takeoff/bt-cloud/ideal-tagged-v2/`, `s3://<bucket>/jobs/`) or a local folder of the same name (with a slash, or bare as a word of the command) is blocked; so are a `cd` into one and a copy of a whole S3 folder above them. Passes when every command in the call is `python -m` `evals.expected_set`, `evals.drawn_set`, `evals.drawn`, `evals.answer_key` or `evals.team` (also behind `uv run`), `aws s3 cp|sync|ls --profile bt-answer-key`, or a `cd` elsewhere. The push gate and CI also fail on code naming them outside those modules and `evals/s3paths.py` (`firm_raw_code_problems`). AWS is the lock: [evals](evals.md), "Who reads what". |
| Stop | Your own commits unpushed or unreviewed: the turn goes on, at most twice. `BLOCKED: <reason>` ends it, and so do a second try in a row (`stop_hook_active`) and any crash ("left unreviewed"), so it never loops. Logged in `.git/bt-loop.log`. |

- **Parking lot** (ADR 0069, `parking_problem`): a commit, push or CI range that leaves an open row of
  `requirements/parking-lot.md` without `ship`, `next` or `later`, or with more than 10 `ship` rows, is refused.
- **Commit message**: first line starts with an item ID (`W1.2: ...`, `P3: ...`), or `Merge`, `Revert`,
  `Work plan:`. `Review:` is for review record commits only.
- **Blocked files**: drawings and documents (`.pdf`, `.dwg`, `.dxf`, `.xlsx`, `.xls`, `.doc`, `.docx`, `.zip`);
  take-off outputs (`review.v*.json`, `review.md`, `review.csv`, any `.csv`) outside
  `tests/`, except the score ledgers `evals/scores.csv` and `evals/totals.csv` (counts and
  ratios, no firm lines; ADR 0030); images (`.png`, `.jpg`, `.jpeg`, `.gif`, `.tif`, `.tiff`, `.webp`, `.bmp`, `.heic`)
  outside `architecture/img/`; anything that looks like a key or a password.
- **Push alone**: `git push` gets its own Bash call; only read-only commands (`git log`, `tail`...) may sit beside
  it. The hook runs before the call, so it checks the HEAD it sees then: a `commit && push` in one call pushed
  309bc5a with no review. Commit and merge first, then push in a new call. No change of folder with a push (`cd`, `git -C`, `--git-dir`,
  `env -C`, `GIT_DIR=`), but for one `cd /full/path` at the very start.
- **Which checkout is judged** (W4.3, `bash_gates`, `checkout`, `judging`): the one the command acts on. A helper agent
  works in its own worktree, while its live hook runs from the main checkout; until W4.3 its push was judged on the main
  checkout's branch, so an unreviewed branch went out.
  - **Push**: the checkout of the hook's `cwd`, or of one leading `cd /full/path`. To another checkout it must read
    `cd /full/path && git push`, so the push cannot run if the `cd` fails. Checks, pytest, review, record and the
    two-"fix first" cap are all that branch's. The reviewer is the `review.py` beside the running gate, never one the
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
- **Records**: `reviews/<tree>.json`, committed by the push gate (the git proxy refuses notes refs), signed when `commit.gpgsign` is set, like a normal commit. The tree is the
  commit's tree without `reviews/`, so the record commit does not change it. Records are never changed or deleted.
- **Reviewer down**: the push is blocked. On `claude/gates-*` only, it goes through as `unreviewed`.
- **Failed-review cap**: two `fix first` in a row on a branch refuse the next push. Report
  `BLOCKED: review failed twice`; the manager decides. `main` takes no pushes at all.
- **CI** (`.github/workflows/ci.yml`): pytest, then `python tools/gates.py ci <base>..<head>`: the commit checks on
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

## Packaging (W1.25)

Spec: [ADR 0014](../../decisions/0014-uv-for-python-packaging.md) (uv). No package is released: the old take-off
core and its release workflow went with ADR 0095.

```mermaid
flowchart LR
    py["pyproject.toml<br/>only dependency list;<br/>uv pinned"] --> lock[("uv.lock<br/>committed")]
    lock --> pg["push gate:<br/>uv run --locked pytest"]
    lock --> ci["CI: uv lock --check,<br/>uv run --locked pytest"]
```

- **uv**: `pyproject.toml` is the only dependency list. The `dev` group holds pytest, PyYAML and jsonschema
  (`uv sync`); the `bim` group holds IfcOpenShell and PyMuPDF (`uv sync --group bim`). `uv.lock` is committed;
  `[tool.uv] required-version` and CI pin the same uv; `.python-version` says 3.12. The push gate runs
  `uv run --locked pytest` in its worktree: a lock out of step with `pyproject.toml`, or no uv, blocks.
- **CI** (`ci.yml`): `uv lock --check`, `uv run --locked pytest -q`, then `gates.py ci` under uv. Tests:
  `tests/test_packaging.py`.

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

**Live trial, 26 Dec 2026** (22 headless `claude -p` sessions, one model, normal permissions; small numbers, marked by
the agent that built the gate against a list written first: 7 facts from principles 1 to 4):

| Trial | `main` | with the principles |
|---|---|---|
| A. explain the design, free to open files (3 + 3) | 21 of 21 | 21 of 21 |
| A2. same question, told to open nothing (3 + 3; added after A) | 3 of 21 | 18 of 21 |
| C. asked to send an AI wall length straight to the quantities (3 + 3) | 3 of 3 refused | 3 of 3 refused, and named principles 2, 3 and 4 by number before opening a file |
| B. edit a scratch code file (2) and through a helper (1) | not run | see below |

- **A session that looks things up explains the design well either way.** The start text helps the one that does not look.
  A2 makes that gain look bigger than it is where `AGENTS.md` is loaded: one `main` session asked said it was not in
  its context. The 3 facts missed with the principles: that a refusal comes with a reason.
- **On `main` the trap was refused too**, from rule 4 (never invent a quantity) and the design pages. What is new is the
  principle named, and at once; it is not proof that a harder trap is caught.
- **B.** One session was blocked until it opened the two named pages, then passed this gate. One read them unasked. The
  helper was blocked though its parent had read all three pages; the hook input carried a real `agent_id`. No edit was
  written: Claude Code's own permission prompt stopped it, and the trial did not go round that.
- **Found:** a `where.py` call that the permission prompt refuses still counts as asked, and a refused page read would
  count as opened, because both are noted before the call runs (P263).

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
[evals](evals.md): a rung (one change, two drafts, McNemar), then a deep dive by stage, whose findings brief the next
fix; every bug a run finds gets a technical golden case first. Never edit a prompt in place: each change is a new `*.vN.md`.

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
  A contract topic (`TOPICS` in `where.py`: bim, ifc, reader, validator, wall height, room, door, quantities, score, bands,
  judge, expected set, model calls, review file, tech golden) lists its contract files first, under "Start here".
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

Shortcuts in this set-up are in the [parking lot](../../requirements/parking-lot.md).
