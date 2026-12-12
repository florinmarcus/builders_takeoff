# Stage 1: scan (transcribe)

Part of the [data dictionary contract](../README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026; no code yet.
Depends on: nothing before it. Next: [2-keyset.md](2-keyset.md).

```mermaid
flowchart LR
    pdf[("drawings, PDF")] --> scan["1 scan = transcribe (unchanged)<br/>Claude reads each page,<br/>one text per page"] --> st[("transcripts/&lt;ref&gt;.md")] --> ks["2 job key set"]
```

## Inputs and outputs

| Reads from the key set | Writes |
|---|---|
| nothing (it comes first) | one text per page, as transcribe does today |

## Must, Never, check

**Check** names the code check or test that fails when the rule is broken. **State**: `exists` (on this branch today, name given) or `to build` (the name the worker must use). A rule with no check yet is still binding.

| | Rule | Check | State |
|---|---|---|---|
| Must | one text per drawing page, written as today | `extract/transcribe.py`: an empty answer is asked once more, then the page is written with `error: true` and logged | exists |
| Never | measure, choose nodes, or skip a schedule | `test_scan_prompt_has_no_dictionary_input` (the transcribe prompt gets no dictionary and no node list) | to build |

## Definition of done

- Every row above passes its check; a `to build` check is built with its test in the same change.
- Every drawing page has one text, or is logged with `error: true`.
