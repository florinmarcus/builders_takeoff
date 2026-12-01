# Parking lot

Shortcuts and open gaps. Next free: P16. IDs are never reused. Remove a row when it is done.

| ID | Area | Shortcut or gap | Plan |
|---|---|---|---|
| P1 | gates | Push gate runs only pytest; no diagram rendering or doc-drift check yet. | Add when there are diagrams for the phone and code worth checking. |
| P2 | gates | The secrets check is a short list of patterns, not a full scanner. | Add a proper scanner in CI if the repo grows. |
| P3 | plugin | No connector for firms' cloud folders in the plugin yet; the firm adds its own in the Claude app. | Decide after W2.1 discovery. |
| P4 | quality | No take-off evals yet; v0 is checked by eye. | W3.1. |
| P5 | review file | The spreadsheet is a CSV in our own columns, not the firm's layout or an .xlsx. | After estimator review session 2 (W2.4). |
| P6 | review file | In step 2 the builder can change lines, add lines, notes, questions and answers, but not the header (drawings, scale check) or a section's status and confidence. | Add header and section changes when step 2 is built (W1.5) or the estimator asks. |
| P7 | review file | No register file yet (ADR 0004, decision 9). | With the first firm pilot. |
| P8 | review file | NRM 1 codes are checked for shape only, not against the NRM list in our private store. The example uses group-element codes. | Check against a code list kept outside git. |
| P9 | review file | The code needs the jsonschema package and lives in `takeoff/`, not in the plugin. Not yet checked where step 2 will run it. | ADR 0006: standard library only; W1.5a proves it in the Claude app; then ship it in the plugin. |
| P10 | review file | Units (m, m2, m3, nr, item, t) and the basis words are our guess. | Estimator review session 2, question 2. |
| P11 | review file | The sum in "how measured" is not checked against the quantity. | Add a simple check if step 1 gets sums wrong in W1.6. |
| P12 | loop | No rule for when a skill is "released" (DoD 5); only SKILL.md is loaded. | Own ADR: plugin.json version plus a git tag; the gate refuses edits to a tagged release. |
| P13 | loop | No Claude review in CI on pull requests to main. | Needs a GitHub secret (API key or OAuth token): Florin decides. |
| P14 | loop | `main` has no branch protection; Florin's merge is the gate. | Needs a paid GitHub plan for a private repo: Florin decides. |
| P15 | loop | Small gaps from review 1: next_id adr ignores git history; the secret check skips gates.py and its tests wholesale; "Next free" is typed by hand. | Loop engineer, after W1.8. |
