# Code rubric (bim/, ai/, takeoff/, tools/, tests/, evals/)

Look for these, and give each finding its kind (system prompt, rule 3):
1. Wrong: the code does not do what its docstring, its design doc or the brief says; an obvious bug; an edge case
   that breaks (empty input, missing file, bad JSON, timeout).
2. Fails open: a check or gate that lets something through on a crash, bad input or timeout.
3. Untested: a new behaviour or a fixed bug with no test that would catch it coming back.
4. Breaks a repo rule: firm data, a drawing, NRM text, a personal name or a secret written into the repo; a model
   called from server code; a quantity made up with no source.
5. Out of scope: changes the brief did not ask for, mixed into this change.
6. Doc drift: the code changed in a way its design doc or diagram no longer describes.
7. Breaks the code guidelines (architecture/design/code-guidelines.md, ADR 0067) in NEW or CHANGED code only: a
   version or rung in a new module or function name; a new function or module with a second job; a stage that checks
   another stage's state in its own code; a rule with no test; a silent default (`x or "default"`) where an unknown
   value should raise; domain code that reads files or calls a model. Old code the change did not touch is never a
   reason.
8. Says one thing, does another: a line under the brief's "Principles that apply" that the diff does not bear out
   (the principles: architecture/ARCHITECTURE.md, "Principles").

A missing test, scope, doc drift, the guidelines and the brief's words are remarks, unless the fault behind them is one of the
four kinds that stop.

Not findings: naming taste beyond rule 7, formatting, comments, small refactors, ideas for later.
