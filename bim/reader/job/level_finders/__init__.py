"""Level finders: one interface (`bim.reader.job.levels.LevelFinder`), all run on every elevation and section
(design: architecture/design/bim-reader-job.md, "Level finders as built")."""
from bim.reader.job.level_finders.dimensions import VerticalDimensionFinder
from bim.reader.job.level_finders.lines import LevelLineFinder
from bim.reader.job.level_finders.marks import LevelMarkFinder

LEVEL_FINDERS = (LevelMarkFinder(), VerticalDimensionFinder(), LevelLineFinder())

__all__ = ["LEVEL_FINDERS", "LevelLineFinder", "LevelMarkFinder", "VerticalDimensionFinder"]
