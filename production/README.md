# Production

> Where am I: [CLAUDE.md](../CLAUDE.md) → [AGENTS.md](../AGENTS.md) → **this page**. Solid: built; dashed: not built yet.

**Nothing ships to a firm today.** The old plugin, its live page and its install steps were removed
([ADR 0095](../decisions/0095-clean-slate-for-the-bim-model-route.md), 17 Dec 2026). The product will ship again from
the BIM-model route ([ADR 0094](../decisions/0094-route-builds-a-bim-model.md)) once it drafts a take-off that scores
well on the drawings-only golden set.

```mermaid
flowchart LR
    r["BIM reader<br/>(walls today)"] -.-> q["quantities from<br/>the BIM model<br/>built in part"] --> d["draft take-off<br/>a workbook, for what<br/>the quantities hold;<br/>drawn houses, and six real ones once"] -.-> s{"scores on the<br/>work set and holdout"}
    s -. "good enough<br/>(Florin decides)" .-> ship(["first customer"])
    classDef todo stroke-dasharray: 5 5
    class q,ship todo
```

To whom first: both pilot firms, and what both need is built first
([ADR 0112](../decisions/0112-both-pilot-firms-first.md)). Open question for Florin: what score on the holdout is
good enough to ship?
