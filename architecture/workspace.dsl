/*
  C4 model, context and containers only (ADR 0005 s4). Detail lives in the flow docs, architecture/design/*.md.
  Pictures: architecture/img/<view>.svg, each with <view>.src.sha256 (the sha256 of this file). The push gate
  compares hashes only; it never renders. Change this file: render again and update the hashes
  (architecture/design/loop.md, "Specs and the sync gate").
*/
workspace "builders-takeoff" "Draft quantity take-offs for small UK building firms." {

    model {
        estimator = person "Estimator" "Works for a small building firm. Checks and prices the draft."
        florin = person "Product owner" "Decides scope. Merges into main."

        takeoff = softwareSystem "builders-takeoff" "Plugin, skills and plain-code core. Claude reads the drawings on the firm's own plan." {
            plugin = container "Plugin" "Skills the Claude app loads on the firm's laptop." "plugin/"
            core = container "Review file core" "Schema, checks, versions, views. Plain code, standard library." "takeoff/"
            gates = container "Gates and CI" "Commit and push checks, headless review, sync gate." "tools/, .github/"
        }

        claudeApp = softwareSystem "Claude app" "On the firm's laptop, on the firm's plan." "External"
        firmStore = softwareSystem "Firm's storage" "Drawings, past take-offs, review files. Never in our repo." "External"
        planning = softwareSystem "Planning connector" "Public council planning documents (planning-harvest)." "External"
        github = softwareSystem "GitHub" "Repo, CI, Claude review of pull requests into main." "External"

        estimator -> claudeApp "Asks for a draft take-off"
        claudeApp -> plugin "Loads"
        plugin -> firmStore "Reads drawings, saves review files"
        plugin -> planning "Reads public drawings"
        plugin -> core "Runs its own copy of the check"
        gates -> github "Runs in CI"
        gates -> core "Tests"
        florin -> github "Merges into main"
    }

    views {
        systemContext takeoff "context" {
            include *
            autolayout lr
        }
        container takeoff "containers" {
            include *
            autolayout lr
        }
        styles {
            element "Person" {
                shape person
            }
            element "External" {
                background #999999
            }
        }
    }
}
