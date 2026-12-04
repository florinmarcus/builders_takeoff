# 0013. The take-off core as a versioned library

Date: 2026-12-02. Status: **accepted** by Florin on 2026-12-02, in chat with Andrei ("Yes"); Victor (planning-harvest) agrees with revision 2. Asked for by Florin,
passed on by Victor. Extends [ADR 0006](0006-one-core-two-hosts.md).

## Context

planning-harvest's council connector will use the take-off core like a jar: pinned, versioned, imported, never
copied by hand. Florin: it must not block either side. Start with what exists today, upgrade as it improves.

## Decision

```mermaid
flowchart LR
    src["builders-takeoff<br/>takeoff/ (standard library only)"] -->|"version bump merged to main"| ci["CI: build wheel,<br/>tag vX.Y.Z, GitHub release"]
    ci --> whl[("takeoff-X.Y.Z-py3-none-any.whl")]
    whl -->|"pinned, vendored in the Docker build"| ph["planning-harvest server<br/>(no GitHub credentials)"]
    whl -->|"bundled copy, as today"| pl["plugin skills"]
```

### 1. Packaging and release

- The installable package is `takeoff` (distribution `builders-takeoff-core`), standard library only, Python 3.11+.
- Version in `pyproject.toml`, semantic versioning:
  - **0.y.z until the estimator sessions settle the review schema (W2.4).** In 0.x, a breaking change bumps y.
  - From 1.0.0: major only for a breaking change to the public API or the review schema; minor for additions;
    patch for fixes.
- **Release:** when a pull request that changes the version merges into `main`, a CI workflow builds the wheel,
  creates the tag `vX.Y.Z` and a GitHub release with the wheel attached. No session pushes tags (the push gate
  forbids it); CI does it from `main` only.
- **planning-harvest installs** by downloading the wheel from the release once, committing it to its own repo
  (vendored), pinning the exact version, and installing it in the Docker build. The server never needs GitHub
  credentials.
- `CHANGELOG.md` in this repo lists each version, says "breaking" where it is, and marks every change to the
  output of `floor_area` or `summary`, even within 0.x (planning-harvest's size eval watches them).
- The wheel is built with `uv build` (ADR 0014). planning-harvest vendors it under `vendor/` and pins it by path.

### 2. Public API: the only names planning-harvest imports

All in `takeoff.api`, pinned by a test (`tests/test_public_api.py`) that fails if a name, a signature or a return
shape changes without a version bump.

| Name | In | Out |
|---|---|---|
| `validate(review)` | review dict | `list[str]` problems; empty means valid |
| `floor_area(review)` | review dict | `None`, or `{"m2" (total), "measure", "floors": [{"level", "m2", "basis", "source": {"drawing", "page"}, "confidence"}]}` |
| `summary(review)` | review dict | per section: `status`, `lines`, `open_questions`, `confidence` (the four dimensions) |
| `SCHEMA_VERSION` | | the review schema this release writes, `"review.v0"` today |
| `READS` | | the review schema versions this release reads, `("review.v0",)` today |
| `RULES` | | the measurement rules as data (ADR 0006): one entry per section, our own words, NRM section numbers only |

`floor_area` notes (the API's own output words, mapped from the review file; no schema change):
- It reads the latest version, after builder changes. Each floor is one line with unit `m2` that is not removed:
  the first such line in `ground_floor` (level `"ground"`), and each such line in `frame_upper_floors` (level
  `"upper"`, then `"upper 2"` ...). `m2` is the sum of the floors. If there is no ground floor line, or the review is
  not valid, it returns `None`. A single-storey job has one floor in the list, so the caller always sees whether
  upper floors were counted.
- Each floor's `source` is its line's main drawing and page (none for a builder figure).
- `basis` maps the line's basis: `dimensioned` or `builder` gives `"written"`; `scaled` gives `"scaled"`; anything
  else (`assumed`, `counted`, `provisional`) gives `"derived"`.
- `measure` is `"GIA"` only when every floor line says it is net of walls or internal; otherwise `"GEA"`. Today's
  drafts measure to the outer face, so they give `"GEA"`. We never pass a GEA off as a GIA, and never convert one.
  (planning-harvest stores it as "about X m², external, from the take-off".)
- Each floor's `confidence` is its section's weakest confidence dimension.

`RULES` starts small (today's rules in the skill, as data) and grows with W1.9. Adding rules is a minor version.

### 3. No host assumptions

Nothing in `takeoff.api` reads files, calls a network, or knows about plugins or connectors: dict in, dict or text
out. The file helpers that exist today (`load`, `versions`, `check_folder`) move out of the public surface into
`takeoff.files`, used by our own tools only.

### 4. Compatibility rule

A release reads every schema version in `READS`. A new schema version is added to `READS` before any release
writes it, so planning-harvest can always read what the plugin writes. Dropping a version from `READS` is breaking.

## Options considered

1. planning-harvest copies the code. Rejected: the two would drift (ADR 0006).
2. Install from a private git URL. Rejected: the server would need GitHub credentials.
3. A public package index. Rejected: private repo.

## Consequences

- W1.24 (take-off builder): `takeoff.api`, the API test, `takeoff.files`, `floor_area`, `summary`, `RULES` v0,
  `CHANGELOG.md`, version 0.1.0.
- W1.25 (loop engineer): the release workflow. It changes `.github/`, so Florin merges that pull request (ADR 0012).
- planning-harvest pins 0.1.0 and upgrades when it chooses.
