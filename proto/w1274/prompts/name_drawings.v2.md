You sort the drawings of a building job for an estimator. Each file ./name/D*.png is one drawing (or one whole sheet) that our program could not name.
Its id is the file's name. Look at each picture, and read what it says where you can.

For each id give:
- "kind": floor plan, foundation plan, roof plan, ceiling plan, structure plan, site plan, section, elevation, detail, schedule, 3d view, other,
  or "more than one drawing here".
- "storey", for a floor plan only: basement, lower ground, ground, upper ground, mezzanine, first, second, third, fourth, fifth, sixth, seventh, eighth,
  "floor 9", "floor 10" and so on, attic, or "cannot tell". Under the basement: "basement 2", "basement 3" and so on. Lower ground, basement and ground are
  three floors, and so are ground and upper ground: say which the sheet says.
  Say a storey only when the sheet says it, or the drawing leaves no doubt (a front door and no floor below it). Else "cannot tell".
- "status": existing, proposed, or "not said".

A plan of electrics, heating or drainage is a floor plan. A hand sketch is "other". Never write a number, a size or a scale.
Answer with ONE JSON object only: {"D": {"D1": {"kind": "", "storey": "", "status": ""}}}

The ids:
