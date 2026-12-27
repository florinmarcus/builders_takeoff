"""W1.273: the simulation of two verdict rules. The rule by count of jobs is worked out by hand; the numbers it prints are not tested, only
that they come out the same each time."""
import random

from evals import reader_compare as C
from evals import reader_rules_sim as M
from evals.reader_scores import Record


def by_job(*net):
    """A job each, that wins (above 0) or loses so many of 5 items."""
    def side(k):
        return [[Record("rooms", f"F-{100 + j}", "g", f"R{i}", i < (k * n if k * n > 0 else 0)) for j, n in enumerate(net) for i in range(5)]]
    return {j: C.tally([i for i in C.pair(side(-1), side(1)) if i.job == j]) for j in (f"F-{100 + n}" for n in range(len(net)))}


def test_the_count_of_jobs():
    assert M.by_count(by_job(1, 5, 2, 0)) == C.BETTER and M.by_count(by_job(-1, -5, -2, 0)) == C.WORSE
    for net in ((1, 5, 0, 0), (1, 1, 1, 1, -1), (-1, -1, -1, 1), (0, 0, 0), (-2, -2, 0)):
        assert M.by_count(by_job(*net)) == C.NOT_PROVEN


def test_a_change_moves_one_clump_on_a_touched_job():
    jobs = {"F-100": [20, 30], "F-101": [15]}
    moved = [i for i in M.change(random.Random(1), jobs, 1.0, 1.0, 0.0) if i.old != i.new]
    assert {i.job for i in moved} == set(jobs) and len({(i.job, i.floor) for i in moved}) == 2
    assert all(i.won for i in moved) and len(moved) <= 2 * M.CLUMP
    assert not [i for i in M.change(random.Random(1), jobs, 0.0, 1.0, 0.0) if i.old != i.new]


def test_a_row_is_the_same_each_time():
    assert M.row("nothing", "half", "fresh", 5) == M.row("nothing", "half", "fresh", 5)


def test_the_table_has_a_line_for_each_question():
    text = M.to_text({(k, s, n): M.row(k, s, n, 1) for k in M.UP for s in M.TOUCHED for n in M.NOISE}, 1)
    assert text.count("\n| false ") == 6 and text.count("\n| good ") == 6 and text.count("\n| bad ") == 6
