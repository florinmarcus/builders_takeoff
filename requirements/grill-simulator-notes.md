# Grill simulator and our-mistake fixes: working notes (not committed)

Status: notes only. No code, no model calls, no firm text. Nothing committed or pushed.

## 1. Grill simulator
- Simulator reads sheets, finds where one sheet looks incomplete against another (e.g. page 5 vs page 4).
- It asks the estimator the right question and presumes an answer only if the estimator says no or gives nothing.
- Presumed answers are tagged "assumed by simulator" on the line and scored in their own bucket.
- Headline score counts only drawing-supported lines and real human answers.
- Simulator will not replace the domain expert. It is one step forward and is measured as such.

## 2. Firm work not on the drawings
- Not counted against us in the score.
- Still logged, with the label checked against the drawing (not taken from the firm's habit).

## 3. Our mistakes (fix path)
| Mistake | Fix | Test |
|---|---|---|
| Items on sheets not in the draft (F-008 green wall 35 m2, block single skin 40 m2; F-009 cornices 628 m; F-011 gutters 49 m) | Per-sheet checklist: each element a sheet shows is a line or a question | Count how many named items the next draft picks up |
| F-009 screed one item, area known | Keep the measured area, ask spec as question (fix E, on hold) | Screed line has area |
| F-012 pitched roof 195 m2 vs 262 | Check roof plan area and pitch | Re-check that line |
| F-008 render girth partial | Vector outline (P121 step 6) | Compare to firm render |
| Undimensioned rooms (F-009 internal walls 92 vs 701 m2) | Ruler method (P118, not built). Vectors gave no gain (P121 7b) | Open gap: no fix yet |

## 4. Katana ML (katanaml/sparrow, Sparrow Parse)
- What it is: VLM/LLM document extraction toolkit. Schema-based extraction, table detection (TableDetector), table-only output.
- Helps: reading tables and schedules (door, window, finish schedules). Reading is already fine per Florin.
- Does not help: measuring to scale, partial rooms, net vs gross, missed items on sheets.
- Conclusion: little help for measurement mistakes. Only maybe for reading schedules that feed the house.
- Source: https://github.com/katanaml/sparrow ; https://pypi.org/project/sparrow-parse/

## Open
- Confirm simulator presumption tagging (section 1).
- Pick first mistake to fix (checklist is the clear one).
