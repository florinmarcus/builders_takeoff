# 0014. uv for Python packaging

Date: 2026-12-02. Status: **accepted** by Florin on 2026-12-02, in chat with Andrei ("Yes"). Florin's choice of one Python package standard for both repos, passed on by
Victor (planning-harvest does the same in its ADR 0152).

## Decision

```mermaid
flowchart LR
    py["pyproject.toml<br/>(only list of dependencies)"] --> lock[("uv.lock, committed")]
    lock --> ci["CI: uv lock --check,<br/>uv run pytest"]
    py --> b["uv build -> wheel<br/>(ADR 0013 release)"]
```

1. `pyproject.toml` is the only list of dependencies. The core (`takeoff/`) stays standard library only, so the lock
   holds only dev tools (pytest, PyYAML for workflow tests).
2. `uv.lock` is committed. The uv version is pinned (in CI and in `pyproject.toml` `[tool.uv] required-version`),
   and `.python-version` names the Python version.
3. CI runs `uv lock --check` and `uv run pytest`. The release workflow (ADR 0013) builds the wheel with `uv build`.
4. Developer commands in AGENTS.md change from `pip install -e ".[dev]"` and `pytest -q` to `uv sync` and
   `uv run pytest -q`. The push gate runs tests the same way.

## Consequences

- Built by the loop engineer with the release workflow (W1.25). It changes `.github/`, so Florin merges that pull
  request (ADR 0012).
