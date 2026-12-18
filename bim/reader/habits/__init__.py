"""Drawing habits (L3): one file each, switched on by evidence (design: architecture/design/bim-reader.md, "Layers:
the core apart from drawing habits"). REGISTRY is the list the runner reads; the order inside a seam is this order.
"""
from bim.reader.habits import floor_pattern
from bim.reader.habits.runner import SEAMS, Evidence, Habit, run_seam

REGISTRY: tuple[Habit, ...] = (     # seam A, in this order
    floor_pattern.HABIT,
)

__all__ = ["REGISTRY", "SEAMS", "Evidence", "Habit", "run_seam"]
