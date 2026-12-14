# Road to production

**Goal: ship the product to the first customer.** Florin's order, 10 Dec 2026. Every coding session reads this first
and works on the top open blocker, unless Florin says otherwise. Anything else waits.

```mermaid
flowchart LR
    b1["1 Answers reach<br/>the take-off"] --> b2["2 Plugin runs the<br/>live page itself"]
    b3["3 Work saved<br/>in git"] --> b2
    b2 --> b5["5 Install kit"]
    b6["6 Dependencies per<br/>machine + doctor check"] --> b5
    b4["4 Holdout quality<br/>check"] --> ship(["First customer"])
    b5 --> ship
```

## Blockers

| # | Blocker | Why it matters | Done when | State |
|---|---|---|---|---|
| 1 | Answers don't reach the take-off. On F-007, 17 changes were agreed and 8 were lost: walls stayed 242 m2 gross with insulation "not printed". | The questions are the product's value. If answers vanish, the customer gets a wrong draft. | Every agreed change shows in `takeoff.csv`, with `was` on changed lines. A test covers it. | done 10 Dec: all 17 F-007 changes now listed first (`tests/test_live.py`). Double counting fixed: one check names the draft lines each answer replaces; they move to "Z Replaced by your answers (not counted)" (F-007: 26 lines). Left: when unsure it keeps both, e.g. FF ceilings 115 m2 agreed beside the 196 m2 all-ceilings line |
| 2 | The live page is run by hand: Claude copies each question to the page and each answer back to the run. | A customer has no one doing that. | The plugin writes the trace to the page and reads answers back, with no hand steps. | built 14 Dec, not yet tried by a person (W1.41, ADR 0071): the page reads `~/Take-offs/<job>/` itself and appends each answer to `answers.jsonl`; the run's reader fails closed on a bad line. Checked: `pytest -m ui` runs the real page headless with a stand-in for the desktop app's file access, on a fake `~/Take-offs`: question 1 answered Yes, question 2 typed, both read back by the run, take-off table shown. Left for a person in Claude Desktop (P100): the skill publishes the page from the firm's account, Install as app, Allow access, answer one question by button, text and voice |
| 3 | Work not saved in git: live page, trace, questions, `evals/live.py`, UI tests. | It could be lost, and nobody can install it. | Committed and pushed on the branch; full `pytest` passes. | done 10 Dec: 4d2cac6, 1132 tests pass |
| 4 | Quality on unseen jobs unknown. The holdout check is running. | We don't know if it is good enough to sell. Target: 95% coverage. | Holdout score read and logged in the experiment log. | done 11 Dec (E9): coverage 87%, target 95% not met; quantities on same pairs 45% (split-aware view: about 57% within 25%). Quality work continues |
| 6 | No clear list of what each machine needs. Tonight a step failed because PIL was missing on the laptop. | Every machine must run the same way: our laptop, cloud sessions, the customer's laptop. | One file lists, per machine kind, every dependency with its version (Python, uv, Python packages, claude CLI, PDF tools, browser for UI tests). One check command (`python tools/doctor.py`) says pass or names what is missing. | open |
| 5 | Install for a customer: plugin, setup steps, first-run guide. | They must get it working without us. | A new person installs it and gets a take-off from one job, from the guide alone. | open |

## Rules while shipping

1. One blocker at a time, top down. Done means the "Done when" column, checked, not claimed.
2. Every page change runs the UI tests first: `uv run pytest -m ui` (or serve the repo with `python -m http.server`
   and open `tests/ui/live_view.html`); all checks pass before publishing.
3. Nothing new outside this list without Florin's yes. New findings go in the parking lot.
4. Update the State column in the same commit that changes it.

## Open question for Florin

Who is the first customer, and by when?
