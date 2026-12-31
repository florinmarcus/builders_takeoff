# The morning trial: Florin tries the single run on one house

**For the session that sits with Florin, and for Florin.** One known public house, about an hour. The run and its gates: [the user journey](user-journey.md), [the single run](../architecture/design/run.md).

```mermaid
flowchart LR
    s["the session sets up:<br/>pages, plan boxes"] --> a["1. right sheets?<br/>which work is yours?"] --> b["2. each floor: scale<br/>and outline right?"] --> c["3. up to ten<br/>questions"] --> d["4. check the draft<br/>against the drawing"] --> e["5. say what<br/>annoyed you"]
```

## What Florin does

1. **Look at the sheets.** Say if each floor has the right one, and which work is not yours.
2. **Look at each floor.** One picture, our outline over the plan. Say yes, or point at the place that is wrong.
3. **Answer the questions, one at a time.** "I don't know" is a good answer.
4. **Open the draft, with the drawing beside it.** Look for what is missing, wrong or odd.
5. **Say what annoyed you**, and what you would not trust.

**The house has faults we know of.** We tell you after, not before: we want to see which ones the tool warns of, which ones you catch, and which ones get past both. Ask, and you are told at once.

## What the session does

- **Sets the pages and the plan boxes itself**, and shows them. Florin only confirms. This set-up is written on the clock apart from Florin's minutes.
- Writes down when each question was shown and answered. No name is kept.
- Speaks plainly, and never reads out the code's own words:

| The run says | Say |
|---|---|
| a wall that is none | "We drew a wall here. Is it really a wall?" |
| outline X, the sheet gives Y | "We measure X square metres for this room. The drawing prints Y. Ours stands unless you see a mistake in our outline." |
| is the ceiling flat? | "This picture is only the floor plan. Look at the section: does the ceiling slope in this room?" |
| how much of each space with a letter is floor? | One space at a time: "The grey space A is 30 square metres. How much of it is floor: none, all, or how many square metres? The stair drawn in it takes 2.7. Does that floor have a ceiling?" (made-up sizes) |

- **Never shows Florin the raw question about grey spaces**: it is written for a program (W1.472). The session writes the answer file itself: `"says": "yes"`, with `spaces` ([run.md](../architecture/design/run.md#a-space-that-is-not-counted-w1470)). Nothing said of a space: it stays out.
- **Before an answer about a room's size**, says: "Yes also means that the walls marked here are right: their place, their length, and which are thick or thin. Not sure of the walls? Say I don't know." Today a yes there settles the doubts of those walls too, though the question speaks only of rooms (W1.474, mended after the trial). "I don't know" keeps them in doubt, and the room's floor with them (tried on a copy of a run).
- **At the questions of stop 3 (one doubt at a time)**, says: "If a part of what you see is wrong, say what in your own words." One question may join two facts. The session then picks the choice whose own words match what Florin said, and reads it back. A choice that takes a door, a way or a wall away only when Florin says that it is not there. None matches: "I don't know".
- **At stop 2 (a whole floor)**, Florin first says what is wrong. Then the session tells the price of both answers, and Florin chooses: "Outline wrong leaves the whole floor out of the draft. With yes, the draft will say that you called this outline right, and will not mark the wrong lines." After such a yes the session writes the floor and the lines that are wrong in the notes file, and reads them aloud with the draft, before its totals.
- **Writes Florin's words down at once**, with the stop and the question, in a notes file beside the run's folder, outside git. Never in the answer file: it refuses them.
- Says at the grey spaces: "All means the stair and any open part too."
- **Reads the "To confirm" lines and the first sheet's warnings aloud before the totals.** Of inside wall metres that say "By your answer": "these rest on your yes about the rooms".
- Knows that after "all" the draft may say that no stair was found. That reason is false; that the total is in doubt is right.

- Does not explain or defend the tool while Florin works. Notes where they stop, ask or guess.

## What we learn, and what we do not

**We learn** whether the steps make sense, how many minutes each takes, which faults were caught and by whom, and how many questions were worth asking.
**We do not learn** how right the tool is on a new house, or whether checking is faster than measuring. That needs an estimator.

**After:** tell Florin the known faults, count caught and missed, and turn what annoyed them into tickets. Drawings and answers stay in private storage; git gets counts and minutes only.

## Then: Florin labels rooms by hand

Florin, 30 Dec: the values we expect are unclear, the architects' printed areas and the expected take-offs too, so a missed score does not prove a wrong measurement. **The best measuring stick is Florin's eye, image by image.** **After the trial, never before**, so that the labels do not colour it.

```mermaid
flowchart LR
    l["20 to 30 rooms with the most<br/>m2 in dispute, and about<br/>10 agreed ones mixed in"] --> p["one room at a time:<br/>outline A and outline B,<br/>nobody says which is ours"] --> a["A, B, both fine,<br/>neither, or can't tell"] --> r["mend the reference,<br/>score everything again"]
```

- **"Neither" matters most**: one or two words on what is wrong with both.
- A and B change sides from room to room. The key stays off the page. The list is fixed before the first answer.
- No holdout house, and no house kept for the next blind test.
- **Then, if there is time, one whole house**, every room of it, image by image: right, or what is wrong. Only a whole house gives a score we can quote for a house.
- An eye sees a wrong outline. It does not see a wrong scale: that is checked against a printed size, as at the second stop of the run.
- **What the disputed rooms tell**: who was right on these rooms, and which rooms of the reference to mend. **Not** how right the tool is on a whole house: these rooms were picked because they are in dispute.
