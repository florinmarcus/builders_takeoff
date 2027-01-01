# BIM model viewer: prototypes (W1.547, ticket #542)

Three pages to look over a house as the tool read it, and a small progress page. Prototypes only: the house, its drawings
and all its sizes are invented. Nothing here is product code and nothing is wired to a real BIM model.

| Page | Who leads | Source |
|---|---|---|
| 1, turn it | the person: turn, tick, click | `src/1.html` |
| 2, over the drawing | the drawing: drag a handle across | `src/2.html` |
| 3, take me round | the page: Back and Next, and all the numbers | `src/3.html` |
| progress | | `src/progress.html` |

```mermaid
flowchart LR
    d["data/: the made-up house,<br/>and its drawings"] --> b["build.mjs"]
    s["src/house.js draws,<br/>src/ui.js: cards and ticks"] --> b
    t["three.js 0.188.0,<br/>hash in package-lock.json"] --> b
    b --> o["build/: one file per page,<br/>opens with the network off"]
```

Make the pages: `npm ci && node build.mjs`. The pages and the library are not in git; each page carries the library's MIT licence.

The house is shown as it was read, never tidied: nothing is snapped, joined or cleaned. What the checks threw out is shown too.

The browser draws and works nothing out. So the red gaps come with the data: what lies inside the outside walls and is no
room, wall, stairs or space not counted.
