"""Drawing habits (L3): one file each, switched on by evidence (design: architecture/design/bim-reader.md, "Layers:
the core apart from drawing habits"). REGISTRY is the list the runner reads, in seam order; the order inside a seam is this order.
"""
from bim.reader.habit_runner import SEAMS, Evidence, Habit, check_order, run_seam
from bim.reader.habits import floor_pattern, glass_line, window_frame

REGISTRY: tuple[Habit, ...] = (     # seam A, in this order
    floor_pattern.HABIT,
    glass_line.HABIT,               # seam A, after floor_pattern: reads the lines it left
    window_frame.HABIT,             # seam B; after floor_pattern: it reads the finders, which skip the dashes
)
check_order(REGISTRY)

__all__ = ["REGISTRY", "SEAMS", "Evidence", "Habit", "run_seam"]
