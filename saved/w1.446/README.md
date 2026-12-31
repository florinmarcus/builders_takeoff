# Notes for the next developer of PR 386 (W1.446) and W1.469

Saved only, never merged. Every value in the scripts is made up.

## PR 386, branch `claude/bim-w1.446-misses`, head 9263cce9
To do: mark (d) for door numbers with no letter ("101"). Page 1 is left out for a price, page 2 carries its table on without headings: page 2 is neither read nor named.
- Why: what goes on from what comes only from the openings reader (`Page.on`, `opening_schedule._overleaf`), and its `MARK` needs a letter. `_headless` in `schedule_sheets.py` uses `MARK` too.
- The review's idea: let `ds.read_pages` say which page's table went on from which. Use that in `open_and_shut` (left out, as it goes on from a page left out) and for the `headings()` pages in `proto/w1232/schedules.py` `_good`; or name the page as not read.
- Order, from the manager: the drawn case first and red, the mend, main joined, one whole suite, then the tester counts and times.

## The scripts, run from the top of a checkout (`uv run python ...`)
- `e2e.py clean|awkward OUTDIR`: a drawn house by hand, the whole run, in `OUTDIR/result.json`. Run it in a worktree of main and here, then `cmp`. OUTDIR must be new.
- `op.py NEWDIR TREE_OF_MAIN THIS_TREE`: the windows step with 1, 2, 1 and 0 sheets, says SAME or DIFFERENT.
- `same.py TREE`: a hash of the tables found on 400 random drawings. Main and 9263cce9 both gave f638d55f..., 354 with a table.
- `prof.py`: the search's time on drawn pages of 500, 2,000 and 6,000 lines.

Timings: 6,000 lines, 6.7 s a page before, 0.4 s after (under the profiler). The time went into `door_schedule._blocks`, done 5 times a page. Side by side only if the tester still measures a long wait (P1090).

## W1.469, branch `claude/saved-w1.469-stop1` (c0513673), after PR 386 merges
95 tests in `test_run_parts.py` and `test_run_schedules.py` passed there. Not reviewed. The search took 0.5 s on a drawn job of 3 pages, 0.65 s on 63.
1. Merge main. The P1146 row and a line of `bim-reader-job.md` may clash.
2. Carry the new keys of `found.json`: `after` of a sheet, `left_out`, `headless`. Show the last two at the question.
3. A page a person takes off is blanked in a copy: a page that goes on from it then loses its headings.
4. Let a person open a page left out: `open` in the floor's sheets file.
5. The test text "left out, for a price" becomes "left out, as a price is printed there".

To tell the manager with it: `Scripts.pages()` in the single run opens files named in `never_open.txt`, to count and draw pages (so before this work too); a door schedule with only a fire mark or a room is not proposed.
Agreed: a page with only a doubt on a tag counts as found. It does not merge before the tester's count is in with no wrong schedule taken without a doubt.
