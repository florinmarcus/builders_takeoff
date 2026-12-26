# proto/w1228: a rough reading of new partitions on one plan (scratch, not the drawing reader)

Step 1 of [inside the building](../../architecture/design/bim-model-inside.md#build-order), brief
[W1.228](../../requirements/briefs/W1.228.md). No firm content here: paths and page names come from a config outside git.

1. `measure.py`: the drawing reader's finders, as they are; strips in a legend row's colour become candidates C1 ...;
   code measures where each strip is really painted and names the gaps G1 ...; pictures with the ids for the AI.
2. `label.py`: a fresh AI session labels the ids (never a number for a found run), says which section cuts a run, and
   traces only what no id covers and the existing walls a new run lies beside.
3. `build.py`: offers everything to the BIM model; on a refusal code looks again once; writes the model's answers.
4. `sheet.py`: the list as review-file lines and a spreadsheet, every number read from the BIM model.
