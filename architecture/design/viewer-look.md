# The look of the BIM model viewer (W1.547)

**What this page is for:** the colours, signs, moves and words of [the viewer's page](viewer.md#the-page). Made by the designer. Florin chose the page "Take me round" and the **Warm pastel** palette, 1 Jan 2027 ([#542](https://github.com/florinmarcus/builders_takeoff/issues/542)).

> Where am I: [architecture](../ARCHITECTURE.md) → [the viewer](viewer.md) → **this page**. Values: `bim/viewer/page/palettes.js`. "Cool pastel" stays behind a switch for now.

```mermaid
flowchart LR
    w["whole house"] --> f["each floor:<br/>rooms, then walls and doors"] --> n["floor by floor,<br/>what is not counted"] --> t["thrown out<br/>by our checks"] --> d["the three<br/>biggest doubts"] --> e["what is not<br/>in here"]
    f -. "one button" .-> o["the drawing laid over,<br/>with a handle to drag"]
```

## Colours

| What | Value | Means |
|---|---|---|
| Ground | `#fbf2da` | nothing |
| Living | `#ffd665` | living, family, dining, study |
| Kitchen | `#a6e2a4` | a kitchen, also with dining |
| Sleeping | `#d3c0ff` | bedrooms |
| Wet | `#a3f3fb` | bath, shower, utility |
| Halls | `#fff3c6` | hall, landing, porch, boot room |
| Storage | `#c495f1` | cupboard, pantry, dressing room |
| A wall that is new; stands already; a screen | `#ea8a18`; `#612c06`; `#2982e9` | where the house says so of any wall: then these take the place of the two browns below |
| A wall not clear by the old plan, or of which nobody said it | `#929292` | its card says which of the two |
| Outside walls | `#6c3f1c` | a tenth lighter when the height is not known |
| Inside walls | `#c8935a` | the same |
| Doors | `#2f7d74` | an inside door |
| Stairs | `#7f4aa3` | only the place is known |
| Picked, and dark labels | `#16191b` | the thing you clicked |

| Sign | Means |
|---|---|
| **Red** `#e0122f` | a gap: we have nothing there. **Used for nothing else.** So no room is pink, peach or salmon |
| **Yellow and black stripes** `#ffd21f` `#1b1b1b` | we saw it, and did not count it; the reason is on its card |
| **Small crosses on white**, dashed label | we read it, and our own checks threw it out; the reason is on its card |
| **Small "?"** | in doubt by a question of its own; one about the whole floor stands on the floor's label, and is told on its card. One sign for all; where labels lie close, a room with one of the five biggest doubts keeps its own |
| **Dashed box: "We have not worked out what is missing"** | the gaps were not worked out, so no red does not mean that all is there |
| **Low wall, 1 m** | its height is not known |
| **Pale house, a few things in colour** | the things that one number is made of |
| **White sheet with black lines** | the architect's drawing. Black lines outside our colours: we missed something |

Rules: a thin dark edge round each room, and its name on it, as pastels lie close together for a colour-blind eye. Text is dark on a
near-white plate. 3D and from above have the same colours. A room whose kind is not known is
stone grey, `#d8d0c0`; a thing of a kind that the page does not know is grey, `#a9a9a4`, with its name.

## Layers, in this order

Floor areas, rooms, outside walls, inside walls, inside doors, stairs, not counted, thrown out by checks, ceilings. All on at the
start but ceilings, which are see-through. Gaps are always shown. Greyed, with no tick: windows, outside doors, roof,
foundations, kitchen and bathroom fittings, as they are not measured.

## Moves

- Drag to turn, wheel or two fingers to zoom, click a thing for its card. What is picked stays picked between 3D and from above.
- Each stop of the tour turns the house by itself. "Stop 4 of 16" says where you are, **never that something was checked**.
- At each floor stop, "Lay the drawing over it": from above, the drawing left of the handle, ours right. Once more: away again.
- The floors hang apart. The gap is for looking and is no height.

## Words

| Say | Not |
|---|---|
| Nothing here | missing, error |
| Not counted, and why | excluded |
| Thrown out by our checks, and why | rejected, invalid |
| In doubt; In doubt only as its whole floor is; No doubt found; By your answer; Read by eye | confidence, status |
| not known; not measured | 0, or an empty place |
| stands beside | not aligned |
| What we read; The drawing | model, source |

"BIM model viewer" stands small under the title. No other word of BIM, and no id, is on the page. The house is shown as it was read, never tidied.
