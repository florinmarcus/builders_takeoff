# Parking lot

Shortcuts and open gaps. Next free: P41. IDs are never reused. Remove a row when it is done.

| ID | Area | Shortcut or gap | Plan |
|---|---|---|---|
| P2 | gates | The secrets check is a short list of patterns, not a full scanner. | Add a proper scanner in CI if the repo grows. |
| P3 | plugin | No connector for firms' cloud folders in the plugin yet; the firm adds its own in the Claude app. | Decide after W2.1 discovery. |
| P4 | quality | No take-off evals yet; v0 is checked by eye. | W3.1. |
| P5 | review file | The spreadsheet is a CSV in our own columns, not the firm's layout or an .xlsx. | After estimator review session 2 (W2.4). |
| P6 | review file | In step 2 the builder can change lines, add lines, notes, questions and answers, but not the header (drawings, scale check) or a section's status and confidence. | W1.14 (step 2 v0) did not add them. Add when the estimator asks. |
| P7 | review file | No register file yet (ADR 0004, decision 9). | With the first firm pilot. |
| P8 | review file | NRM 1 codes are checked for shape only, not against the NRM list in our private store. The example uses group-element codes. | Check against a code list kept outside git. |
| P9 | review file | The check is standard library only (W1.5a), but not yet run in the Claude app by a person; each skill that runs it carries its own copy (W1.19), kept the same by a test. | Florin runs `TRY-IT.md` once; then W1.5 uses the same copy for step 2. |
| P10 | review file | Units (m, m2, m3, nr, item, t) and the basis words are our guess. | Estimator review session 2, question 2. |
| P11 | review file | The sum in "how measured" is not checked against the quantity. | Add a simple check if step 1 gets sums wrong in W1.6. |
| P12 | loop | No rule for when a skill is "released" (DoD 5); only SKILL.md is loaded. | Own ADR: plugin.json version plus a git tag; the gate refuses edits to a tagged release. |
| P15 | loop | Small gaps from review 1: next_id adr ignores git history; the secret check skips gates.py and its tests wholesale; "Next free" is typed by hand. | Loop engineer, after W1.8. |
| P16 | gates | Bash writes to gate files are caught by shape (`>`, `sed -i`, `cp`, `rm`, `git checkout --`, `python -c`). A script file or `curl` to the GitHub API can still write; the commit gate, push gate and CI catch the commit, not the write. | Widen when a real slip shows up. |
| P17 | gates | The review record and the branch name are written by the session being reviewed, so a session set on cheating can forge a record or name its branch `claude/gates-*`. | W1.13: the review runs in GitHub, where no session can touch it. |
| P18 | gates | CI accepts a `skipped` record without re-checking the skip rule, and checks no record on `main` (Florin's merge is the gate there). | Recheck the skip rule in CI with W1.13. |
| P19 | gates | A merge into the integration branch makes a new tree, so it is reviewed again in full even when both sides were reviewed. | Measure the cost in the one-week report; skip if both parents have ship records and the merge is clean. |
| P20 | gates | The failed-review cap counts committed records. Before a push, a worker could rewrite local history to drop its `fix first` records. Once pushed, CI refuses changes to records. | Keep the count in GitHub with W1.13. |
| P21 | gates | A SyntaxError in `tools/gates_boot.py` itself still locks the session out (every hook call fails, Edit too). | Write the boot file to a temp path, `py_compile` it, then move it into place; or a CI-only test. |
| P22 | gates | The Principal-Review merge rule (push gate and CI) needs the reviewed `claude/gates-*` branch in `origin/` refs. The merging session must `git fetch origin claude/gates-<item>` first, or the push is refused. | Say it in the merge step of the brief template, or fall back to checking the merge's second parent only. |
| P23 | take-off | When wall thickness is not written, lengths are on the outer face of the walls (foundations, wall area), not the centre line, and internal areas use a guessed thickness with a question. | Measurement rules in W1.9. |
| P24 | take-off | Window and door openings are not deducted from wall areas when their sizes are not written; the line says so. | Measurement rules in W1.9. |
| P25 | review file | W1.10 added required drawing fields (file, sha256, pages) but kept the schema name `review.v0`: no review file exists outside our tests yet. | Name a new schema version once "released" is defined (P12). |
| P26 | take-off | The draft-takeoff skill's output is checked only by the core check and the tester's blind measurement; no eval suite. | W3.1 (with P4). |
| P27 | take-off | Step 2 leaves `answers.json` in the job folder after saving, and the builder's spoken answers are summarised by Claude, not recorded word for word. | Decide with the estimator (W2.4) whether to keep, rename per version, or delete it. |
| P29 | gates | `python3 -c` code that only reads a path under `reviews/` (or a gate path) is treated as a write and blocked. Safe, but a false positive. | Parse the code for open-for-write calls, or leave it: reads work with `cat`/`grep`. |
| P30 | gates | A claude/* branch merged by fast-forward has its tip on the integration branch's first-parent chain, so the cleanup takes it for "just created" and never deletes it. Merges are `--no-ff` today. | Track branch creation points, or refuse fast-forward merges in the merge step. |
| P31 | gates | Review-record commit 031d5ca (W1.13 fix first) was made before records were signed, so GitHub shows it as Unverified. It is kept: review records are never rewritten. | None; records from b40d465 on are signed. Ignore the Stop hook's re-sign advice for it. |
| P32 | gates | A CI re-run of the integration push that holds a `Principal-Review` merge fails once its `claude/gates-*` branch is deleted: the gates rule fails closed and counts only merges already on the integration branch before that range (accepted by Andrei, W1.13b). Later pushes and PRs into `main` pass. | Re-run before the cleanup, or keep proof that the branch held the commit (for example in the integration push record). |
| P33 | gates | The push review diffs against the branch's last push. After merging the integration branch, other items' work lands in the diff and is judged against their briefs (W1.13b got a fix first on W1.21). | Diff against the merge-base with the integration branch as well, and review only commits not on it. |
| P34 | specs | No C4 pictures yet: running a downloaded renderer (Structurizr CLI, PlantUML) was refused in the cloud session, so `architecture/img/` is empty and the hash check has nothing to check. | Render the two views where a renderer is allowed (or in CI), commit `context.svg`, `containers.svg` and their `.src.sha256`; then require a picture for each view. |
| P35 | specs | The drift check covers only paths in `architecture/flows.md`; a new code file outside every row is not checked. `tools/next_id.py` and `tests/` have no row. | Add a check that every file under `takeoff/`, `tools/` and `plugin/` matches a row. |
| P36 | specs | Docs waivers are logged (`.git/bt-loop.log`, CI job log) but not counted in a weekly report; there is no weekly report yet. | Count `docs waiver` lines when the weekly report is built. |
| P37 | specs | The drift check reads `architecture/flows.md` at HEAD, so a push that deletes a row and changes that row's code path is not checked for it (principal engineer, W1.12). The deleted row shows in the diff for the review. | Also read the map at the base and check each path against both maps. |
| P38 | specs | A `.src.sha256` can be updated by hand without rendering again: the hash proves which source the file names, not that the picture was made from it (principal engineer, W1.12). | Render in CI and compare, or record the renderer's output hash next to the source hash. |
| P39 | gates | The merge gate (W1.22) checks the PR, then the merge runs: without `-f sha=<head>`, a commit pushed in between could be merged unchecked. | Make `-f sha=` required once ADR 0011's command is amended. |
| P40 | gates | After ADR 0011 deletes the integration branch, `review.INTEGRATION_BRANCH` still names `claude/modest-gates-qavxkg`: the next batch must recreate it from `main` under that name. | New ADR: name the integration branch per batch, or work from `main`. |
