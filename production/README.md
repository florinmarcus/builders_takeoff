# Production

> Where am I: [AGENTS.md](../AGENTS.md) → **this page**.

**Nothing ships to a firm today.** The old plugin, its live page and its install steps were removed
([ADR 0095](../decisions/0095-clean-slate-for-the-bim-model-route.md), 17 Dec 2026). The product will ship again from
the BIM-model route ([ADR 0094](../decisions/0094-route-builds-a-bim-model.md)) once it drafts a take-off that scores
well on the drawings-only golden set.

```mermaid
flowchart LR
    r["BIM reader<br/>(building)"] --> q["quantities from<br/>the BIM model"] --> d["draft take-off"] --> s{"scores on the<br/>work set and holdout"}
    s -- "good enough<br/>(Florin decides)" --> ship(["first customer"])
```

Open question for Florin: what score on the holdout is good enough to ship, and to whom first?
