# New and standing walls by their colour on the plan (W1.596)

**Purpose:** how our code finds the colour of each part of an inside wall on the plan, so that a person can say once of each colour what it is.

> Where am I: [architecture](../ARCHITECTURE.md) → [the type of an inside wall](wall-types.md) → **this page**. Code: `bim/reader/job/wall_colour.py` (the colour of each part of a wall). Tests: `tests/test_wall_colour.py`.

Many plans tell new walls from standing ones by a fill. Today the session looks at the plan and writes down each wall by its number. Here the code finds the colours and measures the metres, so that the person will say one word a colour. The AI has no part in it, and no key is needed. **Our code never says which colour is new**: on the jobs that were counted greys mean opposite things.

```mermaid
flowchart LR
    h["inside walls<br/>as held"] --> c["each wall's clip<br/>drawn to pixels,<br/>slice by slice"] --> p["its parts,<br/>by colour"]
    p --> g["groups of a floor:<br/>A, grey, 31 m<br/>B, no fill, 20 m"]
    p --> n["not clear:<br/>a hatch, many colours"]
    g --> q{"the second stop:<br/>what is each letter?"}
    q -- "stands already" --> s["its metres alone,<br/>in no area"]
    q -- "new" --> w["new, the type<br/>by number or not given"]
    q -- "not clear, or<br/>no word" --> d["counted as new,<br/>in doubt"]
    n --> d
```

## The colour of a wall

The page is drawn round each wall with no blending of colours, `ACROSS` pixels from face to face whatever the scale, and looked at in slices across the wall. What is seen counts: a fill under a white shape is not there. The walls are held on the sheet as it is shown, also where its page is turned (`displayed`, before a strip is kept), and so is the picture. Off the sheet nothing is seen: not clear.

```mermaid
flowchart TD
    s["a slice, from<br/>face to face"] --> e["leave out the line of each face:<br/>it stands as far inside as outside,<br/>and goes less than half the way"]
    e --> m{"one colour on more<br/>than half of it?"}
    m -- "a colour" --> c["that colour"]
    m -- no --> n["not clear"]
    m -- white --> i{"anything<br/>drawn in it?"}
    i -- no --> w["no fill"]
    i -- yes --> o{"lines alone, that go on past both faces<br/>by the wall's thickness, each further<br/>than that from the next?"}
    o -- "yes: of sizes, or the grid" --> w
    o -- "no: a hatch, boards, a word" --> a["not clear, from end<br/>to end of this white"]
```

- **A group is one exact colour.** Two near greys are two groups, and the person may give both the same word. Nothing is joined by nearness. The word beside a colour, as "dark grey", is for reading alone.
- **A piece shorter than the wall is thick** between two of one colour takes it, the shortest first; at an end, its neighbour's: a word, a line, another wall's corner. Between two colours it goes half to each. Short pieces in a row that are longer together have no colour: not clear.
- **Where a door or a window is held** the wall is drawn open. Its metres take the colour on both sides, or at the wall's end the one beside. Two colours: not clear.
- **A hatch is never "no fill".** White has strokes in it, and white between them, so all of it is not clear. Its strokes stop at the faces or run over a little; where they have no clip they stand close together. So lines of sizes and of the grid are told from it, however many cross the wall: each is one straight line, followed by its own colour past both faces; the tint of a room, or another wall beside it, is none. The price: a word printed over a white wall costs that stretch.
- The parts make up each wall.

## Not built

The question to the person and what follows in the draft are the next piece of W1.596: until then nothing calls this step. Hatches are not read. The key of a sheet is not read: step B, the AI ties its words to a group.
