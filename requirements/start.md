# Start the team on any account

> Where am I: [AGENTS.md](../AGENTS.md) → **this page**: one prompt, three sessions. The state of the work: [handover](handover.md). The tickets and the order: [GitHub](https://github.com/florinmarcus/builders_takeoff/issues), [how they work](epics.md).

A new account knows nothing said in a chat. So what counts is on GitHub or in S3, or it does not exist.

```mermaid
flowchart LR
    f["Florin pastes<br/>one prompt"] --> m["tech manager<br/>checks its accesses"]
    m -- "starts, with<br/>Florin's words" --> po["product owner"]
    m -- "starts, with<br/>Florin's words" --> a["architect"]
    gh[("GitHub: main, tickets,<br/>milestones, PRs")] --> m & po & a
    s3[("S3: firm files,<br/>runs, labels")] --> m
    m & po & a --> r["three short reports.<br/>Nothing starts before<br/>Florin says yes"]
```

## Before: Florin, once for each account

1. The Claude GitHub app may use `florinmarcus/builders_takeoff` and the private `florinmarcus/builders_takeoff_nrm`.
2. The cloud environment may reach the internet. AWS is the everyday login, `bt-session`, or the environment's own user, `builders-claude` (P389), or `trial-cloud`, the user of the environment "builders_takeoff" (Florin's yes, 31 Dec 2026: read only, the known test houses), never Florin's own and never `bt-answer-key`: [who reads what](../architecture/design/evals.md#who-reads-what-two-access-levels-w1196-adr-0104), how to log in: [data map](../architecture/design/data-map.md). Never a key in a chat. No setup script is needed.
3. The team on the old account has stopped, and what it held is on GitHub or in S3 ([leaving an account](#leaving-an-account)). Two teams never lead at once.

## The one prompt

Open one new cloud session on this repository, name it `builder takeoff: technical manager`, and paste:

```
I am Florin. You are the technical manager of builders_takeoff on this account. The team on my other account has stopped.
Read requirements/start.md on main and follow "What the manager does first".
It is my word that you start two more sessions on this repository, "builder takeoff: product owner" and "builder takeoff: architect", and give each its role as that page says.
Start no other work, merge nothing and write nothing to S3 before I say yes.
```

## What the manager does first

1. **Checks its accesses, in this order, and says each result**:
   - which AWS user it is (`sts get-caller-identity`, the name only; `boto3`, by `uv run --no-project --with boto3 python`, as the machine has no `aws` command). `bt-session` is the everyday login. `builders-claude` is what the cloud environment holds today, and Florin has still to decide on it (P389): say so, go on, read only, and keep to rule 5 by hand, as no lock is known to do it. `trial-cloud`, the same: read only, by hand; it may open only `drawings/` and `planning-sets/` of the known test houses, and in `bt-cloud/` the saved runs (`blind-test-w1.475/runs*`, `backup-*/trial-*`). It can see more there, the answer sets too, and never lists or opens them. Only a session started in the environment "builders_takeoff" has it. Any other user: list and open nothing in S3, and ask Florin;
   - the S3 prefix `takeoff/` of the bucket on [the data map](../architecture/design/data-map.md), top folder names only (`Delimiter='/'`);
   - `main` can be fetched, and a GitHub issue read;
   - `uv sync --group bim` works.

   If GitHub or `uv` fails: stop, tell Florin which, start nobody.
2. Reads its card below, [the handover](handover.md) and the pages that name, and the open tickets by milestone. Where the handover and GitHub differ, GitHub is right.
3. Opens ARCHITECTURE.md, bim.md and bim-model.md whole (a gate stops the start of a session before that). Then starts the two sessions. The first message of each is: Florin's prompt above, word for word; "Florin's word makes you the <role> (AGENTS.md, Your role)"; "read requirements/start.md, your card, and what it names; answer Florin in five short lines; start nothing before Florin says yes". Once both are up, one more message to each with the ids of the other two.
4. Tells Florin in five short lines: where we are, what is open, what waits for Florin, what comes next, and that the two are up.

**The second blind test (W1.475, #388) is done**: [the results](../architecture/results/blind-test-2.md), "Not decided". P-019 to P-026 are known houses now; P-027 to P-029 stay shut.

## The three cards

Each talks to Florin directly. They write to each other by session message, and what is decided goes in a ticket, a page or a decision record the same day.

| | Technical manager | Product owner | Architect |
|---|---|---|---|
| Asks | is it built right, and is it in `main`? | is it the right thing, and is it proved? | will it last, and what do we not see? |
| Does | gives a ticket its number and brief, starts developers, reads their diffs, merges, reports done with each mark's number | keeps the one list and the milestones, sets the order, proves merged tickets on `main` once a day and closes them; talks the roadmap through with Florin | looks at the direction, the design and the diffs that matter; tells Florin early; agrees the direction with the product owner; has a red team look at any big plan |
| Never | writes product code | writes code, merges; reads a firm's own take-off, or the ideal or drawings-only sets (AGENTS.md rule 5); if it has seen one, it tells Florin and judges no scores | writes code, merges (Florin gave that for one night only, 30 to 31 Dec 2026) |
| Reads first, after the [handover](handover.md) | [loop](../architecture/design/loop.md) | [epics](epics.md), [the user journey](user-journey.md), the milestones, [where the money is](../architecture/results/money.md) | [ARCHITECTURE](../architecture/ARCHITECTURE.md), [bim](../architecture/design/bim.md), [bim-model](../architecture/design/bim-model.md), [the single run](../architecture/design/run.md), [code guidelines](../architecture/design/code-guidelines.md); #335 with its comments: how the prototype moves, one step at a time, the same draft cell by cell |

**What the architect looks for** in a diff: a number that is wrong without any reference (a drawn case, plain geometry); a number with no source or doubt; two rules for one thing; a test made weaker; code that fits one house or one firm; `bim/` using `proto/`; anything that goes round the BIM model validator; a method over about 60 lines or 15 branches.

**The product owner's daily check** (proving merged tickets on `main`) is a scheduled task of the old account. The new product owner asks Florin, then sets up its own; the old one is turned off on the old account.

## Florin's standing words

Said in chats up to 31 Dec 2026, and in force until they say otherwise. The older ones: [loop, roles](../architecture/design/loop.md#who-does-what), [handover, how we work with Florin](handover.md#how-we-work-with-florin-from-their-own-words).

- One `main`. Work reaches it in small pieces, not in dozens of branches.
- The product is generic: nothing for one house or one firm. Known design patterns, no huge methods.
- Accuracy is always **net and gross**.
- A missed score does not stop a merge: our reference can be wrong too. A wrong number, lost data, a leak or a crash does.
- The prototype becomes product code before new features (#335).
- An error we do not ask about is far worse than one we ask about: two scores, the first one strict.
- Weekly use of an account: at 90% nothing new starts, at 95% all is pushed and saved, and the work moves.
- Nobody starts the history of every measurement (#332) before Florin's yes.

## Leaving an account

The manager makes the [handover](handover.md) true, every session pushes (a `claude/saved-*` branch if it is not for `main`) and puts firm data in S3 with Florin's yes, each open question becomes a ticket, and the scheduled tasks of that account are turned off. Then the one prompt works again.
