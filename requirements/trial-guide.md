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

- Does not explain or defend the tool while Florin works. Notes where they stop, ask or guess.

## What we learn, and what we do not

**We learn** whether the steps make sense, how many minutes each takes, which faults were caught and by whom, and how many questions were worth asking.
**We do not learn** how right the tool is on a new house, or whether checking is faster than measuring. That needs an estimator.

**After:** tell Florin the known faults, count caught and missed, and turn what annoyed them into tickets. Drawings and answers stay in private storage; git gets counts and minutes only.
