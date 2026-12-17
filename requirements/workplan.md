# Work plan

Item IDs: `W<area>.<n>`. The manager edits this file. Finished items are removed (git keeps them). Next free:
`python tools/next_id.py w`. Since the clean slate ([ADR 0095](../decisions/0095-clean-slate-for-the-bim-model-route.md))
only items for the BIM-model route, the scoring and the gates stay here.

## Area 1: the BIM-model route and its scoring

| ID | Item | Who | State |
|---|---|---|---|
| W1.151 | BIM reader: PDF drawings to a BIM model, saved as an IFC file ([ADR 0094](../decisions/0094-route-builds-a-bim-model.md), [bim reader](../architecture/design/bim-reader.md)) | worker | in progress (increment 2: walls on the generated Duplex plans) |
| W1.152 | Clean slate: remove the old route, the old plugin and the night run; docs, ADRs and lists cleaned ([ADR 0095](../decisions/0095-clean-slate-for-the-bim-model-route.md)) | principal engineer | in progress (17 Dec) |
| W1.159 | Always-valid BIM model: one add API; every add checked by plain code and refused with a reason (a door in a wall and narrower than it, wall ends join, rooms close and match the printed area, a storey's room areas sum to its floor area) ([ADR 0094](../decisions/0094-route-builds-a-bim-model.md) decision 5) | worker | next: not built, no design doc yet |
| W1.160 | Quantities from the BIM model: plain code from geometry under our NRM-based measuring rules, one named rule per quantity, each with its source ([ADR 0094](../decisions/0094-route-builds-a-bim-model.md) decision 4) | worker | next: not built, no design doc yet; after W1.159 |
| W1.86 | Expected set ([ADR 0085](../decisions/0085-expected-set-in-our-terms.md)): the firm's drawings-only take-off rewritten once in our terms, approved by Florin, then the static answer key | worker | built on invented jobs; first real job next |
| W1.16 | Eval runner and scorer on Florin's laptop ([evals](../architecture/design/evals.md)) | manager | built; no default drafter until the BIM route drafts |
| W1.11 | NRM 8-word-run hash list from the private copy, for the commit gate (ADR 0049) | loop engineer | later |

## Area 3: quality

| ID | Item | Who | State |
|---|---|---|---|
| W3.1 | Eval: compare a draft with an estimator's own take-off, element by element | tester | later |
