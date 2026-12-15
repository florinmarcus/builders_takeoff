# Inventory fix turn (W1.75, after test 1)

The job's inventory (its key set) is frozen. A plain-code check, test 1, compared it with the drawings and found
items the drawings show or plainly imply that the inventory does not hold. Each miss is below, with:

- `miss`: its id (`m1`, `m2` ...) and the words test 1 used;
- `element` and `unit`: the NRM 1 element (by section number) and the unit the item is measured in;
- `nodes`: the only dictionary nodes that may hold it, as `[node id, unit, what it is]`;
- `pages` and `word`: the pages test 1 read it on, and the word it saw.

The pages are given whole below (title, what is drawn where, tags and labels, notes). Nothing else exists for this
task. You measure nothing and give no quantity: no length, no area, no count.

## What to give, per miss: exactly one answer

1. **`entry`**: a page below shows the item. Give the `node` (one of that miss's `nodes`), its `unit` (the node's
   unit), the `pages` that show it, and `evidence`: for each page, the exact words printed on it that show the item,
   copied character for character from the page below, never reworded (a label in "What is drawn where" or "Tags
   and labels" is best; a quoted note in "Notes" counts, but leaves the type to confirm).
   - A foundation plan or section that prints a strip, trench fill or concrete foundation shows the run (1.1.1, m).
   - A printed flashing, apron or soaker, or a roof printed as a lean-to or as against or abutting a wall, shows the
     abutment flashing (2.3.2, m). A roof printed only as "glazed roof" or "rooflight" does not: that is a question.
   - A printed window sill, cill or window board shows that item along its length (2.6.1, m).
   For an entry or a question, give `storeys` (from the list below: `gf`, `ff` ..., `roof`, or `all`) and
   `buildings` (ids below). Code fills them only where the job leaves one choice (one building; a flashing at
   `roof`; a foundation at `gf` with no lower ground floor; `all` on a one-storey job); left out anywhere else, the
   answer is refused.
2. **`question`**: the item is implied (test 1 saw why) but no page prints the item itself, so you cannot cite its
   words. Give `node` (one of the miss's `nodes`, the best fit, a general one when no type is printed) and `text`:
   one short question for the estimator, saying what is missing from the drawings (for example: "The foundation plan
   prints no foundation type or width: what is the foundation, and how long is its run?").
3. **`not_on_drawings`**: test 1 read the word in another sense, and nothing on the pages shows this item for this
   job (a sill height that is only a setting-out figure; "lean-to" naming an existing roof that is not touched). Give
   `reason`: one sentence, citing the page.

Never invent. Words you cannot copy from a page are no evidence: then it is a question, not an entry. Code checks
every answer: an entry whose evidence words are not on the page it cites, whose words do not name the item, or whose
node is not in its miss's list, is refused, and the miss stays.

## Answer form

One JSON object, nothing else:

```json
{"answers": [
  {"miss": "m1", "outcome": "entry", "node": "fnd.strip_m", "unit": "m", "pages": ["P003"],
   "evidence": [{"page": "P003", "words": "600 x 225 concrete strip foundation"}], "storeys": ["gf"]},
  {"miss": "m2", "outcome": "question", "node": "roof_cover.flashing_m",
   "text": "The lean-to meets the house wall on P004 but no flashing is drawn: lead or another flashing?"},
  {"miss": "m3", "outcome": "not_on_drawings", "reason": "P002 prints 'sill height 900' only, a setting-out level."}
]}
```
