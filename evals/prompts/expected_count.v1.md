# Expected set: count the kinds of a line the firm priced per point (W1.99, ADR 0088)

A building firm priced some families of items one rate per point: "lighting points 186", "power points 121". Our
data dictionary counts the same work per kind: pendants, downlights, wall lights; twin, single, USB sockets. Each
line below sits on a point node, with the kinds of that family (`kinds`: `[node id, what it is]`). You read the
drawings (the page readings below, with the legend and the symbol counts the scan made of each page) and count
each kind the drawings show for the line's building. You never change the firm's quantity and never work a count
back from it.

## What to give, per line: exactly one answer

- `kinds`: one entry per kind the drawings show, each with `node` (a node id from the line's `kinds`, copied
  exactly), `count` (a whole number), `pages` (a list of `{"page": ref, "count": n}`, one per page you counted on,
  each a page given, the counts adding up to `count`) and `saw` (what you read: the legend symbol and where you
  counted it, e.g. "legend 'recessed downlight'; P335 symbol totals 62"). Count each drawn item once: a page and its
  enlarged copy, or the same floor on two pages, count once. Count only the line's own family: a socket is not a
  lighting point; an extract fan or a smoke detector is neither.
- A kind the drawings do not show: leave it out. Never a kind you did not see, never a usual count.
- `none`: `true`, with `saw` (what the pages show instead), when the pages show no item of the family at all.

## Answer form

One JSON object, nothing else:

```json
{"answers": [
  {"ref": "R12", "kinds": [
    {"node": "lighting.downlight_nr", "count": 6, "pages": [{"page": "P002", "count": 6}],
     "saw": "legend 'recessed downlight'; 6 symbols on the ground floor electrical plan"},
    {"node": "lighting.pendant_point_nr", "count": 4, "pages": [{"page": "P002", "count": 1}, {"page": "P003", "count": 3}],
     "saw": "legend 'pendant'; 1 on the ground floor, 3 on the first floor"}]},
  {"ref": "R14", "none": true, "saw": "no electrical layout among the pages; the plans show rooms only"}
]}
```
