"""The drawing reader's tolerances, read from `tolerances.json` (data; design: bim-reader.md, "Row 1 as built")."""
from __future__ import annotations

import json
from pathlib import Path

TOL: dict = {k: v for k, v in json.loads((Path(__file__).with_name("tolerances.json")).read_text()).items()
             if not k.startswith("_")}
