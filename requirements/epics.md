# Epics and tickets: how they work

**The tickets are [GitHub issues](https://github.com/florinmarcus/builders_takeoff/issues), and nowhere else** (Florin, 30 Dec 2026; [ADR 0216](../decisions/0216-one-list-of-tickets-the-product-owner-orders-and-closes.md)). Eight [epics](https://github.com/florinmarcus/builders_takeoff/issues?q=is%3Aissue+label%3Aepic), each with its tickets under it. State, order and proof are kept in the issue; this page holds the rules and an index of the numbers.
**The priority is Florin's:** first everything in one `main` that looks like a product and can grow, all of it round the BIM model; the second measurement right after.

| Label | Means |
|---|---|
| `order 1` to `order 6` | what comes first, by the product owner |
| `ready` | the product owner, the architect and the manager agree on it: a developer may start, never before |
| `this iteration`, `next iteration` | what we do now, and what comes after it; the board shows both |
| `in work` | a developer is on it |
| `dev complete` | merged into `main`, **not yet proved on a real job**; so not done (Florin's word for it, W1.509; it was "to prove") |
| `proved on a real job`, `no house in it` | on a closed ticket: how it was proved. Its closing note says on how many jobs, and if we knew them or nobody had seen them: a known job proves less. The second is for the board, the tests and tidying, which no house can show |
| `waits for Florin` | only Florin can decide it or do it |

## The life of a ticket

```mermaid
flowchart LR
    p["proposed<br/>anyone"] --> o["ordered<br/>product owner"] --> rd["ready<br/>product owner, with architect<br/>and manager"] --> w["in work<br/>manager: number, brief,<br/>developer"] --> m["merged<br/>manager"] --> d["reported done<br/>manager: proof"] --> v{"product owner<br/>checks it on main"}
    v -- "holds" --> c["closed"]
    v -- "does not: the reason" --> w
```

**Merged is not closed.** The report says: the commit on `main`, each mark of the brief with its number, what was not run, what is left. The product owner closes a ticket only when all of these hold:

1. It is on `main`, and `main` is green.
2. Each mark is proved on `main`, by a result the product owner made or opened there. The product owner's session may have no login to the real houses: then the clear report of another session that did not write the code is proof, and the ticket says that it was read, not seen (Florin, 31 Dec 2026). A missed mark is said, and only Florin or the brief's own rule lets it pass.
3. **It is proved on real jobs** (Florin, 31 Dec 2026): real houses that have the case, named in the proof, as many as the case needs; never a holdout. What a person sees was looked at there: the picture, the question, the draft. No real house has the case: a drawn one, and the ticket says so. Drawn houses are the developers' tests.
4. What is left over has a ticket of its own, or a parking row.

**When: after the merge, in groups** (Florin, 30 Dec). The product owner tests what is on `main` at least once a day, not at every merge: all the merges since the last time together, one run of the tests and of a house, then ticket by ticket. Until a ticket is proved it stays open.

A ticket named `E1.2` has no `W` number yet: the manager gives it one with its brief, puts it in the issue's title, and adds it to the index below, where `tools/next_id.py` finds it.

The proof is written in the issue when it is closed. The repo is public: no firm's name, drawing or price in an issue.

**What a ticket looks like** (Florin, 31 Dec 2026), in plain words: the problem today; what you will see when it is done; "Done when", a list to tick; where it stands. What only a developer needs is folded under it.

## The board

Florin reviews on the project board of their GitHub account and moves no card (W1.483, [ADR 0221](../decisions/0221-the-board-follows-the-labels.md)). The labels are the state; the board only shows them.

```mermaid
flowchart LR
    l["a label changes, or a ticket<br/>opens or closes"] --> w["GitHub runs<br/>tools/board.py"] --> c{"all tickets against<br/>their cards"}
    c -- "in work,<br/>an epic with work begun" --> d["In Progress"]
    c -- "dev complete" --> p["Dev complete, if the board<br/>has that column;<br/>else In Progress"]
    c -- "closed" --> e["Done"]
    c -- "the rest" --> t["Todo"]
    w -- "no key, no column,<br/>two boards" --> x["says so,<br/>moves nothing"]
```

- **The key**: a classic GitHub token of Florin's with the scope `project` and nothing else. It is the secret `BOARD_TOKEN` of the GitHub environment `board`, whose deployment branch is `main` alone, so code on another branch never gets it. It can change all of their boards, and no code. When it runs out, the run is red and says so.
- **Tickets by us with no card get one.** A stranger's issue does not. With two boards, the repository variable `BOARD_NUMBER` says which.
- **Iterations** (W1.485, [ADR 0227](../decisions/0227-an-iteration-is-two-labels.md)): the board holds their dates, the product owner's two labels say what is in them. A ticket not closed when an iteration ends moves on at the next run; a closed one stays where it was done. None for today: the run says so, and the columns still move.

```mermaid
flowchart LR
    a["label<br/>this iteration"] --> n["the board's iteration<br/>that holds today"]
    b["label<br/>next iteration"] --> x["the one after it"]
    o["neither"] --> z["in no iteration"]
```

- **An archived card** is left alone. **A card moved by hand** goes back at the next change of any ticket. To move one, change its label.

## The wiki

Pages for reading, which would overload the repo, stand in the [wiki](https://github.com/florinmarcus/builders_takeoff/wiki) (Florin, 2 Jan 2027). Our cloud sessions cannot write there: they may push only to the repositories that they were given, and a wiki cannot be one. So a ticket holds the text, and a job of GitHub's carries it over (W1.594).

```mermaid
flowchart LR
    s["a session edits the ticket<br/>'Wiki: name of the page'"] --> j{"ours, and with<br/>the label wiki?"}
    j -- yes --> w["the page is written anew<br/>(.github/workflows/wiki.yml)"]
    j -- no --> n["nothing"]
```

The ticket is the one source: what is typed into that page by hand goes at the next edit. The wiki is public, as the repo is, and the same rules hold: no firm, no job's name, no price.

## The epics

```mermaid
flowchart LR
    e1["E1 rooms, walls, doors,<br/>windows, stairs"] --> e2["E2 measured twice,<br/>and compared"] --> e3["E3 from the PDFs<br/>to the draft"] --> e5["E5 proved, and it<br/>saves time"] --> e6["E6 the rest<br/>of the house"] --> e7["E7 at the two<br/>building firms"]
    e2 --> e4["E4 a warning where a<br/>number may be wrong"] --> e5
```

E8, clearing out old work, runs beside all of them. What the person sees and does: [the user journey](user-journey.md).

## The order: the milestones

Agreed with Florin on 31 Dec 2026; 7 and 8 are proposed, not gone through with them in detail. Each [milestone](https://github.com/florinmarcus/builders_takeoff/milestones) holds its test and its tickets.

```mermaid
flowchart LR
    m1["1 the truth, and<br/>is it worth it"] --> m2["2 one product,<br/>no prototype"] --> m3["3 it says where it<br/>may be wrong"] --> g{"do the estimators<br/>gain time?"} --> m4["4 inside walls,<br/>both firms"] --> m5["5 pilot, dry<br/>lining firm"] --> m6["6 the outside<br/>of the house"] --> m7["7 pilot, whole-<br/>house firm"] --> m8["8 its<br/>whole job"]
```

An epic says what a ticket is about, a milestone when it comes, `order` what comes first in it.

## Index of the numbers

- **[E1: Measure rooms, walls, doors, windows and stairs](https://github.com/florinmarcus/builders_takeoff/issues/305)**: [W1.452](https://github.com/florinmarcus/builders_takeoff/issues/313), [W1.463](https://github.com/florinmarcus/builders_takeoff/issues/314), [W1.468](https://github.com/florinmarcus/builders_takeoff/issues/315), [E1.2](https://github.com/florinmarcus/builders_takeoff/issues/316), [E1.3](https://github.com/florinmarcus/builders_takeoff/issues/317), [E1.4](https://github.com/florinmarcus/builders_takeoff/issues/318), [W1.437](https://github.com/florinmarcus/builders_takeoff/issues/319), [W1.447](https://github.com/florinmarcus/builders_takeoff/issues/320), [W1.446](https://github.com/florinmarcus/builders_takeoff/issues/321), [W1.469](https://github.com/florinmarcus/builders_takeoff/issues/322), [W1.424](https://github.com/florinmarcus/builders_takeoff/issues/323), [E1.9](https://github.com/florinmarcus/builders_takeoff/issues/324), [E1.10](https://github.com/florinmarcus/builders_takeoff/issues/325), [E1.11](https://github.com/florinmarcus/builders_takeoff/issues/326), [E1.12](https://github.com/florinmarcus/builders_takeoff/issues/327), [W1.462](https://github.com/florinmarcus/builders_takeoff/issues/328), [E1.15](https://github.com/florinmarcus/builders_takeoff/issues/329), [E1.16](https://github.com/florinmarcus/builders_takeoff/issues/330), [E1.17](https://github.com/florinmarcus/builders_takeoff/issues/331), [E1.18](https://github.com/florinmarcus/builders_takeoff/issues/332), [E1.19](https://github.com/florinmarcus/builders_takeoff/issues/333), [E1.14](https://github.com/florinmarcus/builders_takeoff/issues/334), [W1.458](https://github.com/florinmarcus/builders_takeoff/issues/335), [W1.457](https://github.com/florinmarcus/builders_takeoff/issues/336), [W1.451](https://github.com/florinmarcus/builders_takeoff/issues/373), [W1.473](https://github.com/florinmarcus/builders_takeoff/issues/383), [W1.481](https://github.com/florinmarcus/builders_takeoff/issues/391), [E1.21](https://github.com/florinmarcus/builders_takeoff/issues/396), [E1.22](https://github.com/florinmarcus/builders_takeoff/issues/397), [E1.23](https://github.com/florinmarcus/builders_takeoff/issues/399), [E1.24](https://github.com/florinmarcus/builders_takeoff/issues/421), [E1.25](https://github.com/florinmarcus/builders_takeoff/issues/426), [W1.482](https://github.com/florinmarcus/builders_takeoff/issues/430)
- **[E2: Measure every house twice, and compare](https://github.com/florinmarcus/builders_takeoff/issues/306)**: [W1.456](https://github.com/florinmarcus/builders_takeoff/issues/337), [E2.1](https://github.com/florinmarcus/builders_takeoff/issues/338), [W1.466](https://github.com/florinmarcus/builders_takeoff/issues/339), [E2.2](https://github.com/florinmarcus/builders_takeoff/issues/394)
- **[E3: Guide the estimator from the PDFs to the draft](https://github.com/florinmarcus/builders_takeoff/issues/307)**: [W1.479](https://github.com/florinmarcus/builders_takeoff/issues/340), [E3.2](https://github.com/florinmarcus/builders_takeoff/issues/341), [E3.3](https://github.com/florinmarcus/builders_takeoff/issues/342), [E3.4](https://github.com/florinmarcus/builders_takeoff/issues/343), [E3.5](https://github.com/florinmarcus/builders_takeoff/issues/344), [W1.464](https://github.com/florinmarcus/builders_takeoff/issues/345), [E3.6](https://github.com/florinmarcus/builders_takeoff/issues/401), [E3.7](https://github.com/florinmarcus/builders_takeoff/issues/414), [W1.478](https://github.com/florinmarcus/builders_takeoff/issues/422), [E3.9](https://github.com/florinmarcus/builders_takeoff/issues/423), [E3.10](https://github.com/florinmarcus/builders_takeoff/issues/424), [E3.11](https://github.com/florinmarcus/builders_takeoff/issues/425)
- **[E4: Warn the estimator where a number may be wrong](https://github.com/florinmarcus/builders_takeoff/issues/308)**: [E4.1](https://github.com/florinmarcus/builders_takeoff/issues/346), [E4.2](https://github.com/florinmarcus/builders_takeoff/issues/347), [E4.3](https://github.com/florinmarcus/builders_takeoff/issues/348), [W1.467](https://github.com/florinmarcus/builders_takeoff/issues/349), [W1.470](https://github.com/florinmarcus/builders_takeoff/issues/350), [W1.471](https://github.com/florinmarcus/builders_takeoff/issues/351), [W1.472](https://github.com/florinmarcus/builders_takeoff/issues/352), [E4.4](https://github.com/florinmarcus/builders_takeoff/issues/353), [W1.461](https://github.com/florinmarcus/builders_takeoff/issues/374), [W1.460](https://github.com/florinmarcus/builders_takeoff/issues/375), [W1.465](https://github.com/florinmarcus/builders_takeoff/issues/376), [E4.7](https://github.com/florinmarcus/builders_takeoff/issues/378), [W1.474](https://github.com/florinmarcus/builders_takeoff/issues/385), [E4.8](https://github.com/florinmarcus/builders_takeoff/issues/390), [E4.9](https://github.com/florinmarcus/builders_takeoff/issues/398), [W1.480](https://github.com/florinmarcus/builders_takeoff/issues/420)
- **[E5: Prove that it is right and saves an estimator time](https://github.com/florinmarcus/builders_takeoff/issues/309)**: [E5.1](https://github.com/florinmarcus/builders_takeoff/issues/354), [E5.2](https://github.com/florinmarcus/builders_takeoff/issues/355), [W1.453](https://github.com/florinmarcus/builders_takeoff/issues/356), [W1.454](https://github.com/florinmarcus/builders_takeoff/issues/357), [W1.475](https://github.com/florinmarcus/builders_takeoff/issues/388), [E5.3](https://github.com/florinmarcus/builders_takeoff/issues/392), [E5.4](https://github.com/florinmarcus/builders_takeoff/issues/393)
- **[E6: Measure the rest of the house: roof, floors, foundations, drains](https://github.com/florinmarcus/builders_takeoff/issues/310)**: [E6.1](https://github.com/florinmarcus/builders_takeoff/issues/369), [E6.2](https://github.com/florinmarcus/builders_takeoff/issues/370), [E6.3](https://github.com/florinmarcus/builders_takeoff/issues/371), [E6.4](https://github.com/florinmarcus/builders_takeoff/issues/372), [E6.5](https://github.com/florinmarcus/builders_takeoff/issues/409), [E6.6](https://github.com/florinmarcus/builders_takeoff/issues/410), [E6.7](https://github.com/florinmarcus/builders_takeoff/issues/411), [E6.8](https://github.com/florinmarcus/builders_takeoff/issues/412), [E6.9](https://github.com/florinmarcus/builders_takeoff/issues/413)
- **[E7: Get it running at the two building firms](https://github.com/florinmarcus/builders_takeoff/issues/311)**: [E7.1](https://github.com/florinmarcus/builders_takeoff/issues/358), [E7.2](https://github.com/florinmarcus/builders_takeoff/issues/359), [E7.3](https://github.com/florinmarcus/builders_takeoff/issues/360), [E7.4](https://github.com/florinmarcus/builders_takeoff/issues/361), [E7.5](https://github.com/florinmarcus/builders_takeoff/issues/362), [E7.6](https://github.com/florinmarcus/builders_takeoff/issues/395), [E7.7](https://github.com/florinmarcus/builders_takeoff/issues/400), [E7.8](https://github.com/florinmarcus/builders_takeoff/issues/402), [E7.9](https://github.com/florinmarcus/builders_takeoff/issues/403), [E7.10](https://github.com/florinmarcus/builders_takeoff/issues/404), [E7.11](https://github.com/florinmarcus/builders_takeoff/issues/405), [E7.12](https://github.com/florinmarcus/builders_takeoff/issues/406), [E7.13](https://github.com/florinmarcus/builders_takeoff/issues/407), [E7.14](https://github.com/florinmarcus/builders_takeoff/issues/408)
- **[E8: Clear out old work and decisions left open](https://github.com/florinmarcus/builders_takeoff/issues/312)**: [W1.459](https://github.com/florinmarcus/builders_takeoff/issues/363), [E8.1](https://github.com/florinmarcus/builders_takeoff/issues/364), [E8.2](https://github.com/florinmarcus/builders_takeoff/issues/365), [E8.3](https://github.com/florinmarcus/builders_takeoff/issues/366), [E8.4](https://github.com/florinmarcus/builders_takeoff/issues/367), [PR 121](https://github.com/florinmarcus/builders_takeoff/issues/368), [E8.5](https://github.com/florinmarcus/builders_takeoff/issues/415), [E8.6](https://github.com/florinmarcus/builders_takeoff/issues/416), [W1.483](https://github.com/florinmarcus/builders_takeoff/issues/432), [W1.485](https://github.com/florinmarcus/builders_takeoff/issues/436)
