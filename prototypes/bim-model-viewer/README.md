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

**The readings are wrong on purpose.** The drawings (`data/plans.json`) are the same for all three pages. Each `data/house-N.json` is a
made-up reading of them with five planted mistakes, in other places on each page, to test whether a person sees them. So the
readings differ from the drawings and from each other, and their totals follow the wrong reading. The pages do not flag them, as
the real tool would not know either. Which five they are is not written here: the product owner has the list.

**`viewer/` is the page on the contract of #549**: it reads one file, `house({...})`, and nothing else. It is a folder of plain files: the browser takes them as
they are, from a folder, with no server, no network and no build. Only the library is made, once: `three.js`, 609,262 bytes (`build.mjs` prints its hash).

```mermaid
flowchart LR
    f["the contract's file"] --> r["viewer/read.js:<br/>the one door in"] --> h["viewer/draw.js<br/>draws"] & u["viewer/ui.js, page.js<br/>cards, tour, numbers"]
    r -- "newer, or not ours" --> n["says so, shows nothing"]
```

In `viewer/examples/`: `whole.json`, a made-up house read right; `house.json`, the same one read wrong on purpose; `hard.json`, the hard
cases; `newer.json`, a file from a newer version. `HOUSEFILE=<a file> node build.mjs` puts any other into
the page. `viewer/check.cjs` opens the pages in a real browser and holds them against the file.

**Page 3 is the one that goes on** (Florin, 1 Jan 2027); pages 1 and 2 stay as they were. It has two pastel palettes, one warm and one cool, to switch between
(`src/palettes.js`), by kind of room. For the real tool the kind has to come from the room's name. The page that Florin tries has other planted mistakes than
`data/house-3.json`: that reading stays out of git until the test is done, as the answers could be read here. To build with another
house: `HOUSE=<folder with house.json and plans.json> ONLY=3 node build.mjs`.

The browser draws and works nothing out. So the red gaps come with the data: what lies inside the outside walls and is no
room, wall, stairs or space not counted.
