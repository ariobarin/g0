"""pytest plugin: run every n-th test in this process and report what was run. verify_all.py starts all shards and
checks that together they covered each collected test exactly once."""

import json
import os

K, N = map(int, os.environ["P300_SHARD"].split("/"))
state = {"collected": 0, "selected": [], "passed": [], "not_passed": []}


def pytest_collection_modifyitems(items):
    state["collected"] = len(items)
    items[:] = items[K::N]
    state["selected"] = [i.nodeid for i in items]


def pytest_runtest_logreport(report):
    if report.when == "call" and report.passed and not hasattr(report, "wasxfail"):
        state["passed"].append(report.nodeid)
    elif report.failed or report.skipped or hasattr(report, "wasxfail"):
        state["not_passed"].append(f"{report.nodeid} ({report.when} {report.outcome})")


def pytest_sessionfinish():
    with open(os.environ["P300_SHARD_OUT"], "w", encoding="utf-8") as f:
        json.dump(state, f)
