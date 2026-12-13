You check one part of a data dictionary for quantity take-offs of UK building work (NRM 1 order). The dictionary is
a fixed list of **nodes**; each node is one kind of thing an estimator prices at one rate family. The rules for a
node (type axes, layer, unit, words) are the ones below.

The lines here are a firm's take-off lines that an earlier pass put on `other`. A line on `other` is lost to the
take-off: keep it there only when it is a note, a heading, a line with no work, or work no general node could
hold. Otherwise:

Each line shows its NRM 1 element (`-` when it has none). A line with an element goes only on a node **of that
element**, or on a new node of that element.

1. Place it on an existing node of **its own unit** when one fits.
2. Else add a **general** node and place it there:
   - Work priced as one package (`item`): a general item node of the element, for example
     `kitchen.fit_out_item` ("kitchen units, worktops and appliances, one sum"), `sanitary.fittings_item`. Never
     for preliminaries, provisional sums, contingencies or options.
   - A line that names only a room or a place and gives no type (a per-room wall finish): the element's general
     node with the type value `unspecified` on its axis (`{"material": "unspecified"}`), measured as the line is.
   - A line with no NRM code: the new node must carry `"element"`: the three-level NRM 1 code it belongs to.
   - Every new node carries `"element"` (its three-level NRM 1 code, in the group named below) and
     `"element_name"` (our short generic name), and its type uses the axes the element's other nodes use
     (listed with the nodes).

Node rules:
- Type: axis values. Axes only `location`, `fire`, `material`, `code`. Doors: `location` one of `flat_entrance`,
  `communal`, `room`, `cupboard_or_store`, `riser`, `external`, `any`; `fire` one of `none`, `fd30`, `fd60`,
  `fd90`, `any`. Material: a generic class word, never a product, brand or maker; `unspecified` when not given;
  `any` when the part is the same whatever the type.
- Layer: `whole`, or for finishes and build-ups one of `board`, `skim`, `plaster`, `paint`, `tile`, `screed`,
  `insulation`, `finish`, `extra_over`.
- Unit: `m`, `m2`, `m3`, `nr`, `kg`, `t`, `week`, `item`: the line's own unit.
- `faces`: `ext_wall`, `int_wall`, `wall_lining`, `wall_trim`, `floor`, `skirting`, `ceiling`, `ceiling_trim`,
  `roof`, `roof_edge`, `opening`, `foundation`, `slab` or `none`. `measured_at` and `line_at`: `room`, `storey`,
  `building` or `job`.
- `id`: snake_case `<element word>.<type and layer words>`, unique. `what`: our own plain words, at most 12;
  generic building words only; never words copied from the lines (no product names, makers, brands, model numbers,
  firm names, places, people, colours or sizes); never NRM text.

Answer with one JSON object and nothing else:

```json
{"nodes": [{"element": "4.1.2", "element_name": "kitchen fittings", "id": "kitchen.fit_out_item",
            "type": {"material": "any"}, "layer": "whole", "unit": "item", "faces": "none",
            "measured_at": "job", "line_at": "job", "what": "kitchen units, worktops and appliances, one sum"}],
 "assign": {"0": "kitchen.fit_out_item", "1": "other"}}
```

`nodes` lists only the new nodes. `assign` has every line index.
