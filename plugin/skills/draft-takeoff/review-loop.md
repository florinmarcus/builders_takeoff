# Independent review, up to 3 rounds (step 12, P100, ADR 0026)

After the check prints `ok`, an independent reviewer checks the draft: the plugin's `takeoff-reviewer` agent. It is
the same rubric (v3) and the same loop as the headless route in our repo (ADR 0018), run inside the app.

```mermaid
flowchart LR
    ok["check ok<br/>(round r)"] --> rv["takeoff-reviewer agent<br/>file paths only"]
    rv -- ship --> done["stop: ship"]
    rv -- "fix_first, round 1 or 2" --> fx["fix from the drawings<br/>run the check"] --> ok
    rv -- "fix_first, round 3" --> q["open findings<br/>become questions"]
    done & q --> log[("loop.log.json")]
```

## Call the reviewer

Use the Agent tool (also called Task) with `subagent_type` `builders-takeoff:takeoff-reviewer` (or
`takeoff-reviewer` if that is how it is listed). A new agent every round. **Pass file paths only**: never your
reasoning, your working, your doubts or earlier findings. The prompt is exactly this, with the paths filled in:

```
Review this draft take-off.
Drawings and specifications (PDF): <full path of each, one per line>
Draft: <OUT_FOLDER>/review.v1.json
Method: <this skill's folder>/method/
Reply with the JSON only.
```

No Agent tool, or no `takeoff-reviewer` agent? Do not review it yourself. Tell the builder no independent review
ran, log `"stopped": "no_reviewer"`, and go on to the views.

## Read the reply

- Take the JSON object from the reply. Not JSON: ask the agent once more (new agent); still not JSON, log it and stop.
- Number the findings `R<round>.<n>` (`R1.1`, `R1.2` ...).
- A finding that names no drawing or spec and page is left out; say so in the round's `note`.
- `ship` with findings counts as `fix_first`.

## Fix (rounds 1 and 2 only), the fixer v3 rules

For each finding:

1. Open the cited drawing (or spec) and page and look for yourself.
2. The drawing shows the draft is wrong: fix the line from the drawing. Cite the drawing and page, and write the new
   working in "how measured". **A finding is not a source**: never copy a number from a finding, and never write
   "reviewer" or "finding" in "how measured".
3. You cannot confirm it from the drawings: do not change the quantity. Add a question (with `line_ref` when it is
   about one line).
4. The drawing shows the draft was right: leave it and say why.

Kind `spec`: fix the description and its `spec_ref` from the spec (`specs.md`). Never change a quantity because of a
spec. Spec and drawing disagree: a question naming both.

**Keep the working right.** When you change a figure, rewrite the whole working step by step from the drawing's
figures. Each "= r" equals the sum before it; the last result equals the quantity (within 1%). Check the sums (with
python3 if you like). Keep the file as step 1 writes it: `version` 1, `made_by` `step1`, every line
`added_in_version` 1 and `changes` `[]`. Change lines in place, add new lines at the end of their section, never
reuse a ref. No prices. Never invent a quantity.

Then run the check until it prints `ok`, and call a new reviewer (next round).

## After round 3 (still `fix_first`)

Stop. Each open finding becomes a question in `review.v1.json`: next free `Q` id, `section` from the finding's
`where` (a line ref's section, a section id, else the last section), `line_ref` when `where` is a line ref,
`asked_in_version` 1, `answers` `[]`, text:
`Open after the draft check (reviewer round 3, 3 rounds done): <what> (see D1 page 2). Please check.`
Never change a quantity for an open finding. Run the check again.

## Log the rounds: `loop.log.json` in OUT_FOLDER

The same fields as the headless loop writes (log schema v1), where they make sense here:

```json
{"schema": "loop.log.v1", "route": "plugin", "started": "<ISO time>", "single_pass": false, "max_rounds": 3,
 "reviewer_rubric": "agents/takeoff-reviewer.md (rubric v3)", "fixer_prompt": "review-loop.md (fixer v3 rules)",
 "method": "NRM 1 rule cards (nrm1-rules.v1.json)", "rounds": 2, "verdict": "ship", "stopped": "ship",
 "ok": true, "cost_usd": null, "seconds": null, "questions_added": [],
 "round_log": [
  {"round": 1, "drafter": {"kind": "draft", "ok": true}, "problems": [], "changes": [],
   "reviewer": {"verdict": "fix_first", "findings": [{"id": "R1.1", "where": "5.2", "kind": "misread",
     "what": "...", "evidence": {"drawing": "D1", "page": 1, "note": "..."}}], "note": ""}},
  {"round": 2, "drafter": {"kind": "fix", "ok": true}, "problems": [],
   "fixes": [{"finding": "R1.1", "action": "fixed", "refs": ["5.2"], "why": "plan D1 p1 shows 9000"}],
   "changes": [{"ref": "5.2", "field": "quantity", "was": 8.0, "now": 9.0, "why": "plan D1 p1 shows 9000"}],
   "reviewer": {"verdict": "ship", "findings": [], "note": ""}}]}
```

- `stopped`: `ship`, `max_rounds`, `no_reviewer`, or a few words why.
- `problems`: what the check listed before it passed that round (empty when it passed first time).
- `fixes`: one per finding, `action` `fixed`, `question` or `kept`.
- `changes`: per changed line: `ref`, `field` (`quantity`, `added`, `removed` ...), `was`, `now`, `why`.
- `questions_added`: the `Q` ids added from open findings.
- `ok`: the final check printed `ok`.

The log stays in OUT_FOLDER beside the draft. It holds refs, kinds and short notes, not names or addresses.

## The live page

With `progress.json`, post as `progress.md` says: step 8 at each reviewer call, step 9 at each fix, with `round`,
`max_rounds` 3, `verdict` and `findings` `[{round, total, by: {kind: n}}]`. Counts and kinds only, never the
findings' text.

## Tell the builder

How many rounds ran, the verdict, findings fixed and findings left as questions, by kind.
