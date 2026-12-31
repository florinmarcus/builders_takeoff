import sys; sys.path.insert(0, sys.argv[1])
from tests import joblist_house as d
from tests.test_joblist_not_counted import read, as_stair, drafted, F
from bim.joblist import held as h, lines as li, floor_said as fs, not_counted as nc
from dataclasses import replace
def show(x):
    for l in x.lines: print(l.line.storey[:6], l.line.item, '|', l.line.what, '|', round(l.line.quantity,2), l.state, '|', l.how, '|', *l.words)
low, high = read(as_stair(d.upper(), names=("Void",)))
pl=nc.asked(h.hold([low,high]))[0]["space"]
for m2 in (None, 12.5, 0):
    print("=====", m2); show(drafted([low, replace(high, floor_said=(fs.FloorAnswer(pl, m2, True, "2026-03-02T09:02:00+00:00"),))]))
