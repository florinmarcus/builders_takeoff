# 0025. The method ships in the plugin as rule cards in our words; the NRM text stays outside

Date: 2026-12-03. Status: **accepted** 2026-12-03 by Florin. For building the rule cards: "do it". For shipping them
in the plugin: "agreed with licence". Builds on ADR 0021 (every step measures to the method) and changes one point
of it: "no extraction, no run" becomes "no cards, no run". Closes parking lot P74.

## Context

ADR 0021 made NRM 1 the method at every step. The plugin held only a thin map (`nrm1-map.v1.json`: 15 sections to
53 codes, line ranges, a one-line rule). The real rules were in the private extraction (`nrm1-v2.md`), copied into
each job's `method/` folder. A firm that installs the plugin has no extraction, so its drafter could only ask
questions (P74). NRM is RICS copyright: its text never goes in git (AGENTS.md rule 2).

## Decision

```mermaid
flowchart LR
    nrm[("NRM 1 extraction<br/>laptop only, not in git")] -. "read once,<br/>restated" .-> cards["nrm1-rules.v1.json<br/>one card per code<br/>our words"]
    cards --> plugin["plugin<br/>draft-takeoff/method/"]
    map["nrm1-map.v1.json<br/>section -> codes"] --> plugin
    plugin --> d["drafter"] & r["reviewer"]
    nrm -. "optional<br/>deeper check" .-> d & r
```

1. **Rule cards in the plugin.** `plugin/skills/draft-takeoff/method/nrm1-rules.v1.json` holds one card per NRM 1
   element code we use: element, our section, unit (ours), what to measure and how, what is deducted, what is
   included, what is excluded and the code it goes to instead, how to split, related codes, the NRM reference
   (part 4 and the code), the PDF page and the line range in the extraction.
2. **Our words only.** Each card restates the rule; nothing is copied. A test fails if any card field shares a run
   of 7 or more words with the NRM text in its line range (on a machine that has the extraction).
3. **Cards first, full text optional.** The drafter and the reviewer read the card for each element. The full text
   is a deeper check on the laptop, used only when it is there.
4. **No cards, no run.** The loop copies the cards and the map into `method/` every time, and the extraction only
   when it finds one. Without the extraction it runs on the cards. Without the cards it refuses to start.
5. **Licence.** Florin's answer to the RICS licence question (P74): "agreed with licence". Nothing more is recorded
   here.

## Consequences

- A firm gets the method with the plugin. No NRM text leaves our private store.
- The cards are a summary. They leave out NRM's percentage additions (testing and commissioning), most of the
  "details to be stated" lists, and codes a house or extension job does not use (P98).
- When a rule is in doubt, the laptop can still check the full text by the card's `lines`.
- A new NRM edition means new cards (a new `nrm1-rules.vN.json`), checked again against the new text.
