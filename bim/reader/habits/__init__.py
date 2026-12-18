"""Drawing habits (L3): one file each, switched on by evidence (design: architecture/design/bim-reader.md, "Layers:
the core apart from drawing habits"). REGISTRY is the list the runner reads; the order inside a seam is this order.
"""
from bim.reader.habits.runner import SEAMS, Evidence, Habit, run_seam

REGISTRY: tuple[Habit, ...] = ()

__all__ = ["REGISTRY", "SEAMS", "Evidence", "Habit", "run_seam"]
