# builders-takeoff plugin

The gateway on the firm's laptop. The Claude app loads it; it brings the skills and rules. Connectors to the
firm's files are added by the firm in the Claude app (parking lot P3).

```mermaid
flowchart LR
    app["Claude app<br/>(firm's laptop)"] --> pl["plugin"]
    pl --> sk["skills/draft-takeoff<br/>reads drawings, measures, writes the draft"]
    sk --> f[("firm's cloud folder<br/>(firm's connector)")]
    sk --> pc[("planning connector")]
    pl --> rc["skills/review-check<br/>runs the review check<br/>and makes the views<br/>(standard library only)"]
    sk --> rc
    pl --> rt["skills/review-takeoff<br/>step 2 with the builder,<br/>saves the next version"]
    rt --> rc
```

| Part | State |
|---|---|
| `skills/draft-takeoff/SKILL.md` | v0 (W1.5): step 1, reads drawings, writes `review.v1.json`, checks it and makes the views with the review-check kit |
| `skills/review-takeoff/` | v0 (W1.14): step 2, goes through the draft with the builder, `save_answers.py` saves `review.vN+1.json` and the views |
| `skills/review-check/` | runtime kit (W1.5a): runs the review check (`--views` writes `review.md` and `review.csv`); steps in `TRY-IT.md` |
| Agents | none yet |
| Connectors | none bundled yet (P3) |

Check: `claude plugin validate ./plugin`.
