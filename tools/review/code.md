# Code rubric (takeoff/, tools/, tests/)

Give "fix first" only for these:
1. Wrong: the code does not do what its docstring, its design doc or the brief says; an obvious bug; an edge case
   that breaks (empty input, missing file, bad JSON, timeout).
2. Fails open: a check or gate that lets something through on a crash, bad input or timeout.
3. Untested: a new behaviour or a fixed bug with no test that would catch it coming back.
4. Breaks a repo rule: firm data, a drawing, NRM text, a personal name or a secret written into the repo; a model
   called from server code; a quantity made up with no source.
5. Out of scope: changes the brief did not ask for, mixed into this change.
6. Doc drift: the code changed in a way its design doc or diagram no longer describes.

Not reasons for "fix first": naming taste, formatting, comments, small refactors, ideas for later.
