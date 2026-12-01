# builders-takeoff plugin

The gateway on the firm's laptop. The Claude app loads it; it brings the skills and rules. Connectors to the
firm's files are added by the firm in the Claude app (parking lot P3).

```mermaid
flowchart LR
    app["Claude app<br/>(firm's laptop)"] --> pl["plugin"]
    pl --> sk["skills/draft-takeoff<br/>reads drawings, measures, writes the draft"]
    sk --> f[("firm's cloud folder<br/>(firm's connector)")]
    sk --> pc[("planning connector")]
```

| Part | State |
|---|---|
| `skills/draft-takeoff/SKILL.md` | stub (W1.5 builds v0) |
| Agents | none yet |
| Connectors | none bundled yet (P3) |

Check: `claude plugin validate ./plugin`.
