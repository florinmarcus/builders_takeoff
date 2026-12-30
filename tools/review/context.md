# Context rubric (AGENTS.md, CLAUDE.md, briefs, skills, prompts, .claude/, loop and design docs, ADRs)

These files steer other Claude sessions and people. Look for these, and give each finding its kind (system prompt, rule 3):
1. Wrong or contradicts: a statement that is false, or that contradicts an accepted ADR, AGENTS.md or another doc.
2. Unclear to act on: a brief or skill a fresh session could not follow without guessing (missing inputs, missing
   done means, two readings of one rule).
3. Unsafe: text that lets a session skip a gate, send something to a firm or the outside, store firm data, quote
   NRM at length, or print a secret.
4. Breaks a repo rule: an accepted ADR rewritten instead of a new one; a released skill edited in place; long
   sentences or jargon where plain English would do (AGENTS.md rule 8) only when it would mislead.
5. Out of scope: changes the brief did not ask for, mixed into this change.
6. Doc drift: a diagram that no longer matches the text or the code it describes.

Most of these are remarks. Point 3 is a "leak". A measuring or scoring rule stated wrongly is a "wrong number".

Not findings: word choice taste, formatting, ideas for later.
