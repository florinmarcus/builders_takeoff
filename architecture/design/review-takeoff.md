# Review the take-off with the builder, step 2 (W1.14)

> Where am I: [map](../README.md) → plugin side → **this page**.

Step 2 of [ADR 0004](../../decisions/0004-review-file-and-two-steps.md): Claude goes through the step 1 draft with
the builder and saves their answers as the next version, beside the original values. Skill:
[plugin/skills/review-takeoff/SKILL.md](../../plugin/skills/review-takeoff/SKILL.md).

```mermaid
flowchart LR
    vn[("review.vN.json")] --> st["save_answers.py FOLDER<br/>check, open questions,<br/>review order"]
    st --> talk["Claude and the builder<br/>missing first, then partial;<br/>clear sections: confirm all"]
    talk --> a[("answers.json<br/>change, remove, answer,<br/>add_line, note, ask")]
    a --> sv["save_answers.py FOLDER answers.json"]
    sv --> core["takeoff/step2.py<br/>next_version + apply"]
    core --> chk{"check_folder<br/>each version valid,<br/>N+1 append-only on N"}
    chk -- ok --> vn1[("review.vN+1.json<br/>review.xlsx, review.md, review.csv")]
    chk -- problems --> none["nothing saved;<br/>fix the action"]
```

- Copies of `takeoff/step2.py` sit in each skill that bundles the core, `planning-takeoff` too (W1.27, ADR 0031);
  `run_check.py --sync` keeps them the same.
- `takeoff/step2.py` is plain code with no file paths ([ADR 0006](../../decisions/0006-one-core-two-hosts.md)):
  `next_version` copies the file as N+1; `apply` turns actions into changes (was, now, why), answers, builder
  lines, notes and new questions. `was` is always the value as it stands, so v3 builds on v2.
- A quantity the builder changes gets basis `builder` (one more change, same why), unless it already is.
- `save_answers.py` is the host part: it reads and writes the job folder. It writes nothing unless every action
  applies and the whole folder passes its check.
- Review order: each section's weakest confidence level; `missing`, then `partial`, then `good`; build order inside.
- A test rebuilds the made-up example's hand-made v2 from scripted answers, byte for byte in the views.
