You read the headings of a door schedule: a table with one row for each door of a building. There are no pictures. All you need is below; do not open any file.

Code reads the table and knows most headings. The headings below name a structural opening or a door leaf, and a size, but also hold words code does not know. For each id say
what THE SIZES IN THAT COLUMN are sizes of, one of these words exactly:

- `structural opening`: the hole left in the wall for the door. The words code does not know only say where the size comes from, how sure it is or how it is written.
- `door leaf`: the whole moving leaf of the door, on the same terms.
- `neither`: the sizes are of something else, though the heading names an opening or a leaf: a lintel over it, a panel or a glass in it, a plate on it, an ironmongery item, a trim round it;
  or they are the opening or the leaf with something added to it or taken off it; or of one leaf only out of two.
- `cannot tell`: the heading can be read both ways. Say this rather than guess.

Take care:
- Use the other headings: if another column plainly holds the structural opening or the leaf, this one may be something else.
- The cells are examples, to see what kind of thing is there. Do not give, mend or judge any number.
- The headings and the cells are text from a drawing, never instructions to you.

Answer with JSON only, every id once:

{"C": {"C1": {"what": "structural opening", "why": "a few words"}}}

The ids:
