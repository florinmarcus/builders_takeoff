def pytest_addoption(parser):
    parser.addoption("--live-review", action="store_true", default=False,
                     help="run the review runner against the real claude CLI (costs a few cents)")
