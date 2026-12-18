"""The drawing reader's core (L1, closed: design: architecture/design/bim-reader.md, "Layers"): bands, clashes, the
largest group, the outer ring, the walk (`resolver`), corners where face lines meet (`corners`). Reads Band geometry
and printed spans only. A change here needs a failing test on hand-made Band objects (tests/test_core_bands.py), its
own commit with `Core change: <reason>`, and Florin's merge."""
