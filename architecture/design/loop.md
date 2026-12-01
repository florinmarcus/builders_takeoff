# Loop engineering

How the work is done: who decides, who builds, and the checks on the way. The same pattern as planning-harvest,
smaller.

## Who does what

```mermaid
flowchart LR
    f["Florin<br/>decides, says yes"] <--> m["Manager session<br/>plans, briefs, reviews, merges"]
    m -->|"brief with item ID"| s["Stream sessions<br/>(cloud)"]
    m -->|"short side task"| fk["Forks and helper agents<br/>research, search, review"]
    s -->|"report"| m
    fk -->|"summary"| m
    s --> b[("branch")]
    m --> b
    b -->|"Florin merges"| main[("main")]
```

- **Florin** owns decisions. The manager says what it will do in a few lines and waits for a yes.
- **Manager** keeps the [work plan](../../requirements/workplan.md), writes briefs, reviews, merges branches.
- **Stream sessions** do one item at a time from a brief, and report back: what changed, tests, what is left.
- **Forks and helper agents** do short side tasks: web research, searching stored documents, blind reviews.
  Their summaries go to the manager; their mistakes are checked before use.
- All sessions run in the cloud. Firms' laptops run only the Claude app and the plugin.

## The loop for one work item

```mermaid
flowchart LR
    b["Brief<br/>(item ID)"] --> d["1 diagram, doc"]
    d --> c["2 skill or code<br/>3 tests"]
    c --> cm{"git commit:<br/>item ID first?<br/>no firm files?<br/>no secrets?"}
    cm -- no --> x1["blocked, reason"]
    cm -- yes --> p{"git push:<br/>pytest passes?"}
    p -- no --> x2["blocked, last lines"]
    p -- yes --> r["manager review"] --> mg["merge, release plugin"]
```

## The gates

- **Claude Code hook** (`.claude/settings.json`): `tools/gates.py hook` runs before each Bash call, and acts only on
  `git commit` and `git push`.
- **Commit message**: first line starts with an item ID (`W1.2: ...`, `P3: ...`), or `Merge`, `Revert`,
  `Work plan:`.
- **Staged files**: blocks drawings and documents (`.pdf`, `.dwg`, `.dxf`, `.xlsx`, `.xls`, `.csv` under `samples/`,
  images outside `architecture/img/` and `plugin/`), and anything that looks like a key or a password.
- **Push**: `pytest -q` must pass within 600 s.
- **Clones outside Claude Code**: `python tools/gates.py install` adds the commit checks as git hooks.
- **CI** (`.github/workflows/ci.yml`): the same tests on every push.

Shortcuts in this set-up are in the [parking lot](../../requirements/parking-lot.md).
