# The roof reading (W1.330), a prototype step

A Claude session reads one roof from pictures with line ids; code in `bim/reader/job/` does the rest. Design: [the reader, roofs](../../architecture/design/reader-heights.md#roofs).

1. Write `JOB.json` outside git: the roof plan (PDF, page counted from 0, its box in paper mm; `"scale"` or `"scale_id"` where the run stops and asks for it, and `"scale_sure": true` to stay with it) and every section and elevation. **Look at each page before you name it**: a wrong page gives no pitch, and looks like a hard job.
2. `python proto/w1330/roof.py look JOB.json OUT_DIR`: the pictures and lists.
3. A fresh session gets the pictures, [the prompt](prompts/roof.v2.md) and the check: `roof.py check JOB.json ANSWER.json`, 3 times at most. It sees rules broken and doubts, never a total.
4. `roof.py read JOB.json ANSWER.json READ.json`: what the BIM model then holds.
5. `score.py READ.json SEALED.json`: beside a measure by hand that was sealed first.
6. `roof.py show JOB.json ANSWER.json OUT_DIR`: the picks on the plan, for the person asked "Is this the roof?". Till they say yes, all of it is `assumed`.

`prompts/roof.v1.md` is the first round's, kept because its results are on record.
