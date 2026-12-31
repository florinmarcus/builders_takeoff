"""A test left out because a tool is missing is a hole nobody sees (W1.473; design: architecture/design/gates.md, "No test
is left out for a missing tool"). CI runs pytest with `--no-missing-tools`: there such a test fails. In the push gate, which
says how many it left out, and on a person's machine it still skips."""
import zlib

import pytest

# `pytest.importorskip` starts its reason with the first; a test that looks for a program itself (node) uses the second.
MISSING = ("could not import ", "missing tool: ")


def pytest_addoption(parser):
    parser.addoption("--no-missing-tools", action="store_true",
                     help="a test or a file skipped because a tool is missing fails (CI)")
    parser.addoption("--half", type=int, choices=(1, 2),
                     help="run one half of the tests; the other half runs beside it (CI). Each test is in one half, by its name")


def half_of(nodeid: str) -> int:
    return zlib.crc32(nodeid.encode()) % 2 + 1


def pytest_collection_modifyitems(config, items):
    if (half := config.getoption("--half")) is None:
        return
    config.hook.pytest_deselected(items=[i for i in items if half_of(i.nodeid) != half])
    items[:] = [i for i in items if half_of(i.nodeid) == half]


def _fail_if_a_tool_is_missing(config, report):
    if not config.getoption("--no-missing-tools") or not report.skipped or not isinstance(report.longrepr, tuple):
        return
    path, line, reason = report.longrepr
    said = reason.removeprefix("Skipped: ")
    if said.startswith(MISSING):
        report.outcome = "failed"
        report.longrepr = f"{path}:{line}: this run allows no test to be left out: {said}"


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    _fail_if_a_tool_is_missing(item.config, report)
    return report


@pytest.hookimpl(wrapper=True)
def pytest_make_collect_report(collector):
    """A whole file that skips itself while it is read."""
    report = yield
    _fail_if_a_tool_is_missing(collector.config, report)
    return report
