"""Wall finders: one interface (`bim.reader.candidates.WallFinder`), many styles; all run on every drawing
(design: architecture/design/bim-reader.md, "Row 1 as built")."""
from bim.reader.finders.fill import FillFinder
from bim.reader.finders.hatch import HatchFinder
from bim.reader.finders.pixels import PixelFinder
from bim.reader.finders.two_line import TwoLineFinder

FINDERS = (HatchFinder(), FillFinder(), TwoLineFinder(), PixelFinder())

__all__ = ["FINDERS", "FillFinder", "HatchFinder", "PixelFinder", "TwoLineFinder"]
