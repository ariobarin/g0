#!/usr/bin/env python3
"""P300 CoreXY - run every verification suite in parallel and give one answer.

    python verify/verify_all.py             # --fast: lint, BOMs, tests, kinematics, traceability
    python verify/verify_all.py --full      # also DFM, all analyses, all CAD verifiers and the self-tests of the checkers
    python verify/verify_all.py --list      # what would run, and in what order

Exit code 0 only if EVERY suite passes. Traceability is a suite: it fails while any requirement is not PASS.

What gets written: --fast writes only to verify/. --full also runs the analysis and CAD verifiers, which rewrite their
own reports: analysis/results/*, cad/exports/*_verification.*. Do not run --full while someone edits those folders.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone

sys.dont_write_bytecode = True
import _evidence as ev  # noqa: E402

ROOT, LIVE = ev.ROOT, ev.LIVE
CPUS = os.cpu_count() or 4
SHARDS = max(2, min(6, CPUS - 2))
ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "MPLBACKEND": "Agg"}


@dataclass
class Suite:
    name: str
    title: str
    args: list[str]
    after: tuple[str, ...] = ()              # suites that must finish first, because this one reads their result
    full: bool = False
    source: str = ""                         # evidence this suite produces (name in _evidence.SOURCES)
    artefact: str = ""                       # the result file, for the evidence record
    summary: str = ""                        # regex for the summary line; default is the last line
    slots: int = 1                           # processes it keeps busy
    result: dict = field(default_factory=dict)


def _analysis(name, title, after):
    return Suite(name, title, [f"analysis/{title}.py"], after, True, name, ev.SOURCES[name].path, r"\d+/\d+ pass.*")


SUITES = [
    Suite("bom", "P300-Pro BOM", ["bom/verify_bom.py"], source="bom", summary=r"\d+/\d+ checks passed"),
    Suite("budget", "P300-Eco budget", ["bom/verify_budget_300.py"], source="budget", summary=r"\d+/\d+ checks passed"),
    Suite("pytest", "Software tests, warnings are errors", [], source="pytest", slots=SHARDS),
    # the four analysis scripts merge into one metrics.json, so they must run one after another
    _analysis("fea", "fea_structural", ()),
    _analysis("motion", "motion_dynamics", ("fea",)),
    _analysis("thermal", "thermal_power", ("motion",)),
    _analysis("tolerance", "tolerance_stackup", ("thermal",)),
    Suite("dfm", "Printability, strict", ["docs/dfm_check.py", "--strict", "--out", str(LIVE / "dfm_metrics.json")], (), True, "dfm",
          "verify/results/live/dfm_metrics.json", r"\d+ STLs: .*", slots=4),
    Suite("frame_z", "Frame and Z stage geometry", ["cad/verify_frame_z.py"], (), True, "frame_z", ev.SOURCES["frame_z"].path, r"RESULT: .*"),
    Suite("xy_toolhead", "Gantry and toolhead geometry", ["cad/verify_xy_toolhead.py"], (), True, "xy_toolhead", ev.SOURCES["xy_toolhead"].path, r"\d+/\d+ .*"),
    Suite("assembly", "Full assembly, 12 poses", ["cad/assembly.py", "--verify"], (), True, "assembly", ev.SOURCES["assembly"].path, r"\d+/\d+ checks passed"),
    Suite("lint_selftest", "Linter measures known shapes", ["lint_hardware.py", "--selftest"], (), True),
    Suite("dfm_selftest", "DFM slicer measures known shapes", ["docs/dfm_check.py", "--selftest"], (), True),
    Suite("lint", "Hardware linter", ["verify/_run_lint.py"], ("tolerance", "assembly"), source="lint", artefact="verify/results/live/lint_report.json", summary=r"\d+/\d+ checks pass, .*remarks"),
    Suite("kinematic", "Kinematic envelope", ["verify/kinematic_envelope_sim.py"], ("tolerance",), source="kinematic", artefact="verify/results/kinematic_sim.json",
          summary=r"\d+/\d+ gates pass[^(]*"),
]
SUITES.append(Suite("traceability", "Requirements traceability", ["verify/traceability_matrix.py"], tuple(s.name for s in SUITES), summary=r"\d+/\d+ requirements pass.*"))
SUITES.append(Suite("matrix_selftest", "Matrix rejects spoiled evidence", ["verify/traceability_matrix.py", "--selftest"], ("traceability",), True))


class Slots:
    """Processor slots. A suite takes all it needs in one go, so two big ones never hold half each and wait forever."""

    def __init__(self, n: int):
        self.free, self.grant = threading.Semaphore(n), threading.Lock()

    def take(self, n: int) -> None:
        with self.grant:
            for _ in range(n):
                self.free.acquire()

    def give(self, n: int) -> None:
        self.free.release(n)


def _run(args, timeout, env=ENV) -> tuple[int, str]:
    p = subprocess.Popen([sys.executable, *args], cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True,
                         encoding="utf-8", errors="replace")
    try:
        out, _ = p.communicate(timeout=timeout)
        return p.returncode, out
    except subprocess.TimeoutExpired:
        if os.name == "nt":                  # also stops worker processes, which would keep the pipe open
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
        p.kill()
        out, _ = p.communicate()
        return 124, out + f"\nstopped after {timeout} s"


def run_pytest(timeout) -> tuple[int, str, dict]:
    outs = [LIVE / f".pytest_shard_{k}.json" for k in range(SHARDS)]
    for o in outs:
        o.unlink(missing_ok=True)

    def shard(k):
        env = {**ENV, "P300_SHARD": f"{k}/{SHARDS}", "P300_SHARD_OUT": str(outs[k]), "PYTHONPATH": os.pathsep.join([str(ev.VERIFY), ENV.get("PYTHONPATH", "")]).rstrip(os.pathsep)}
        return _run(["-m", "pytest", "software/tests", "-W", "error", "-q", "-p", "no:cacheprovider", "-p", "_pytest_shard"], timeout, env)
    with ThreadPoolExecutor(SHARDS) as pool:
        res = list(pool.map(shard, range(SHARDS)))
    log = "\n".join(f"--- shard {k + 1}/{SHARDS}, exit {c}\n{o}" for k, (c, o) in enumerate(res))
    parts = [ev.load_json(o) for o in outs if o.exists()]
    for o in outs:
        o.unlink(missing_ok=True)
    ran = [t for p in parts for t in p["selected"]]
    total = {p["collected"] for p in parts}
    passed, other = [t for p in parts for t in p["passed"]], [t for p in parts for t in p["not_passed"]]
    whole = len(parts) == SHARDS and len(total) == 1 and len(ran) == len(set(ran)) == next(iter(total)) > 0
    tests = {"collected": max(total, default=0), "passed": len(set(passed)), "not_passed": other}
    ok = whole and all(c == 0 for c, _ in res) and tests["passed"] == tests["collected"]
    return int(not ok), log, {"tests": tests, "summary": f"{tests['passed']}/{tests['collected']} tests passed" + (f", not passed: {', '.join(other[:4])}" if other else "")
                              + ("" if whole else ", some tests were never run")}


def execute(s: Suite, done: dict, slots: Slots, timeout: int, say) -> None:
    for d in s.after:
        if d in done:
            done[d].wait()
    n = min(s.slots, CPUS)
    slots.take(n)
    t0, began = time.perf_counter(), time.time_ns()
    rec = {"suite": s.name, "title": s.title, "exit_code": 1, "summary": "", "seconds": 0.0}
    try:
        inputs = ev.SOURCES[s.source].inputs if s.source else ()
        before = ev.fingerprint(inputs) if inputs else ""
        if s.name == "pytest":
            code, log, extra = run_pytest(timeout)
        else:
            code, log = _run(s.args, timeout)
            lines = [x.strip() for x in log.splitlines() if x.strip()]
            hits = [h.group(0) for x in lines if (h := re.search(s.summary, x))] if s.summary else []
            extra = {"summary": (hits or lines or ["no output"])[-1]}
            if code > 255 or code < 0:       # Windows and POSIX codes of a process that did not end by itself
                extra["summary"] = f"crashed or was stopped from outside (exit {code:#x}), last line: {extra['summary']}"
            # the analysis scripts print failed checks but still exit 0
            if code == 0 and s.args[0].startswith("analysis/") and not (hits and re.match(r"(\d+)/\1 pass", hits[-1])):
                code = 1
        rec.update(exit_code=code, **extra)
        ev.write_atomic(LIVE / f"{s.name}.log", log)
        if inputs:                           # evidence record: what was read, what came out
            same = ev.fingerprint(inputs) == before
            rec["inputs_sha256"] = before if same else "inputs changed during the run"
            if not same:
                rec["summary"] += " (inputs changed during the run: not usable as evidence)"
            if s.artefact:                   # vouch only for a file this run wrote: a killed suite leaves the old one behind
                f = ROOT / s.artefact.partition("#")[0]
                rec["artefact"] = s.artefact
                rec["artefact_sha256"] = ev.artefact_sha(s.artefact) if f.exists() and f.stat().st_mtime_ns >= began else None
    except Exception as e:  # noqa: BLE001  a suite that cannot run has failed
        rec.update(exit_code=rec["exit_code"] or 1, summary=f"could not run: {type(e).__name__}: {e}")
    finally:
        rec["seconds"] = round(time.perf_counter() - t0, 1)
        rec["finished_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        s.result = rec
        ev.write_atomic(LIVE / f"suite_{s.name}.json", json.dumps(rec, indent=1, ensure_ascii=False) + "\n")
        slots.give(n)
        say(f"  {'pass' if rec['exit_code'] == 0 else 'FAIL'}  {s.title} ({rec['seconds']:.1f} s)")
        done[s.name].set()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--fast", action="store_true", help="default")
    g.add_argument("--full", action="store_true")
    ap.add_argument("--list", action="store_true", help="show the suites and stop")
    ap.add_argument("--timeout", type=int, default=3600, help="seconds per suite")
    a = ap.parse_args()
    ev.utf8_stdout()
    suites = [s for s in SUITES if a.full or not s.full]
    names = {s.name for s in suites}
    if a.list:
        for s in suites:
            print(f"{s.name:16} {s.title:40} after: {', '.join(d for d in s.after if d in names) or '-'}")
        return 0
    LIVE.mkdir(parents=True, exist_ok=True)
    print(f"{'Full' if a.full else 'Fast'} run: {len(suites)} suites, {CPUS} processors", flush=True)
    t0, lock = time.perf_counter(), threading.Lock()
    done, slots = {s.name: threading.Event() for s in suites}, Slots(CPUS)

    def say(t):
        with lock:
            print(t, flush=True)

    with ThreadPoolExecutor(len(suites)) as pool:
        list(pool.map(lambda s: execute(s, done, slots, a.timeout, say), suites))
    wall = time.perf_counter() - t0
    bad = [s for s in suites if s.result["exit_code"] != 0]
    w = max(len(s.title) for s in suites)
    print(f"\n{'Suite':{w}}  Result  Seconds  Detail\n{'-' * (w + 70)}")
    for s in suites:
        r = s.result
        print(f"{s.title:{w}}  {'PASS' if r['exit_code'] == 0 else 'FAIL':6}  {r['seconds']:7.1f}  {r['summary'][:150]}")
    print("-" * (w + 70))
    print(f"{'PASS' if not bad else 'FAIL'}: {len(suites) - len(bad)}/{len(suites)} suites pass in {wall:.1f} s" + (f". Failing: {', '.join(s.name for s in bad)}" if bad else ""))
    if bad:
        print(f"Logs: {LIVE}")
    ev.write_atomic(ev.RESULTS / "ci_run.json", json.dumps({
        "mode": "full" if a.full else "fast", "verdict": "FAIL" if bad else "PASS", "passed": len(suites) - len(bad), "total": len(suites), "wall_seconds": round(wall, 1),
        "finished_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "python": sys.version.split()[0], "suites": [s.result for s in suites]}, indent=1, ensure_ascii=False) + "\n")
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
