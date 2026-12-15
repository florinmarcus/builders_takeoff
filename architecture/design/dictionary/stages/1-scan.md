# Stage 1: scan (transcribe + spec digest)

> Where am I: [map](../../../README.md) → [method](../../method.md) → [dictionary contract](../README.md) → [stage flow](README.md) → **this stage**.

Part of the [data dictionary contract](../README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026; no code yet.
Depends on: nothing before it. Next: [2-keyset.md](2-keyset.md).

The scan has **two outputs**, both from the job's own documents and both made by steps that exist today, unchanged
(changed 12 Dec after the deep dive, C1): `transcripts/` (drawing pages) and `specs.json` (the written documents:
spec, scope of works, schedules in prose). Wall-type codes, prelims, provisional sums and options often live only in
the spec.

```mermaid
flowchart LR
    pdf[("drawings, PDF")] --> tr["transcribe (unchanged)<br/>Claude reads each page,<br/>one text per page"] --> st[("transcripts/&lt;ref&gt;.md")] --> ks["2 job inventory"]
    docs[("spec, scope,<br/>written documents")] --> sp["spec digest (unchanged)<br/>extract/specs.py"] --> sj[("specs.json<br/>work items, page refs")] --> ks
```

## Inputs and outputs

| Reads from the inventory | Writes |
|---|---|
| nothing (it comes first) | one text per drawing page, as transcribe does today; `specs.json`, as the spec digest does today |

## Must, Never, check

**Check** names the code check or test that fails when the rule is broken. **State**: `exists` (on this branch today, name given) or `to build` (the name the worker must use). A rule with no check yet is still binding.

| | Rule | Check | State |
|---|---|---|---|
| Must | one text per drawing page, written as today | `extract/transcribe.py`: an empty answer is asked once more, then the page is written with `error: true` and logged | exists |
| Must | the written documents digested into `specs.json`, each item citing its page | `extract/specs.py` (ADR 0028); `extract/route.py` runs it when `specs.json` is missing | exists |
| Never | measure, choose nodes, or skip a schedule | `test_scan_prompt_has_no_dictionary_input` (the transcribe and spec prompts get no dictionary and no node list) | to build |

## Definition of done

- Every row above passes its check; a `to build` check is built with its test in the same change.
- Every drawing page has one text, or is logged with `error: true`; `specs.json` exists for the job.
