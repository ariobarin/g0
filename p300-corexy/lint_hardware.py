#!/usr/bin/env python3
"""P300 CoreXY hardware linter: catches known mechanical, electrical, firmware and print defects in seconds.

    python lint_hardware.py                      # scorecard, writes lint/lint_report.json, exit 1 on any P0
    python lint_hardware.py --verbose            # also list passing checks
    python lint_hardware.py --only LINT-ELEC     # one category; does not write the report
    python lint_hardware.py --root ../copy       # lint another copy of the project
    python lint_hardware.py --selftest           # prove the measuring code on shapes with known answers

Exit code 0: no P0 finding. 1: at least one P0. 2: nothing was checked, because the assembly STEP is not there.
The STEP is too large for git, so a fresh clone does not have it.

Reads the exported STEP, STL, JSON, CSV and firmware files. It changes nothing except lint/lint_report.json.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from lint import rules_cad, rules_dfm, rules_elec, rules_fast, rules_fea  # noqa: E402
from lint.core import CATEGORIES, NO_STEP, STEP, Lint, Project, scorecard, to_json  # noqa: E402

RULES = [rules_dfm.printability, rules_dfm.layer_direction,
         rules_fast.blind_threads, rules_fast.psu_screws, rules_fast.t_slots, rules_fast.heads_and_pockets, rules_fast.bom_parity,
         rules_elec.touch_safety, rules_elec.retention, rules_elec.pico_keepout, rules_elec.bed_cutoff, rules_elec.bed_wire, rules_elec.firmware,
         rules_fea.open_checks, rules_fea.lead_screw, rules_fea.orthotropic, rules_fea.thermal_and_dynamics,
         rules_cad.verification, rules_cad.step_integrity, rules_cad.extruder, rules_cad.frame_and_z]


def main() -> int:
    ap = argparse.ArgumentParser(description="P300 CoreXY hardware linter")
    ap.add_argument("--root", type=Path, default=HERE, help="project folder to check")
    ap.add_argument("--only", choices=list(CATEGORIES), action="append", help="run one category, repeatable")
    ap.add_argument("--verbose", "-v", action="store_true", help="also list passing checks")
    ap.add_argument("--no-color", action="store_true")
    ap.add_argument("--no-write", action="store_true", help="do not write lint/lint_report.json")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if a.selftest:
        from lint.selftest import main as selftest
        return selftest()

    t0 = time.perf_counter()
    root = a.root.resolve()
    if not (root / STEP).is_file():              # every category measures it, so there is no partial result to give
        print(f"{NO_STEP}\nSave it as {STEP} in {root}, then run this again. Nothing was checked, and lint/lint_report.json is unchanged.")
        return 2
    lint, project = Lint(), Project(root)
    for r in RULES:
        if not a.only or r.category in a.only:
            lint.run(r, project)
    ids = [c.id for c in lint.checks]
    if len(ids) != len(set(ids)):
        raise SystemExit(f"duplicate check ids: {sorted({i for i in ids if ids.count(i) > 1})}")
    color = sys.stdout.isatty() and not a.no_color and "NO_COLOR" not in os.environ
    print(scorecard(lint.checks, color, a.verbose))
    if not (a.only or a.no_write):
        out = root / "lint" / "lint_report.json"
        out.parent.mkdir(exist_ok=True)
        out.write_text(to_json(lint.checks), encoding="utf-8", newline="\n")
        print(f"Report: {out}")
    print(f"{time.perf_counter() - t0:.1f} s")
    return int(any(not c.ok and c.severity == "P0" for c in lint.checks))


if __name__ == "__main__":
    sys.exit(main())
