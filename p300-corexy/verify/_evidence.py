"""Evidence store shared by the verification harness: where each result file lives, what it was made from, and
whether it still describes the project on disk.

A result file is FRESH when the files it was made from have not changed since. Two ways to know that:
  hash    verify_all.py ran the producer and recorded SHA-256 of every input and of the result. Exact.
  mtime   somebody ran the producer by hand. The result must be newer than every input. Survives normal work,
          but not a copy or checkout that resets file times: then rerun verify_all.py.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

VERIFY = Path(__file__).resolve().parent
ROOT = VERIFY.parent
RESULTS = VERIFY / "results"
LIVE = RESULTS / "live"                      # suite records and isolated copies of reports, written by verify_all.py

SPECS, PARAMS = "bom/component_specs.json", "cad/params.py"
FULL_STEP = "cad/exports/P300_CoreXY_Full_Assembly.step"
STLS = "cad/exports/stl/*.stl"
CAD = [f"cad/{m}.py" for m in ("params", "hw_lib", "frame", "z_stage", "xy_gantry", "toolhead", "clash", "export_xy_toolhead", "assembly")] + [SPECS]
FW = ["software/firmware/printer.cfg", "software/firmware/macros.cfg"]
WIRES = "electronics/WIRE_SCHEDULE.csv"
METRICS = "analysis/results/metrics.json"
_FEA = ["analysis/_common.py", PARAMS, SPECS, FW[0]]


@dataclass(frozen=True)
class Source:
    """One piece of evidence. `path` may carry '#section' for a key of a JSON file that several scripts share."""
    path: str
    inputs: tuple[str, ...]
    rerun: str
    isolated: str = ""                       # copy under verify/results/live, used when it is the fresher one
    stamp: str = ""                          # file written together with a '#section'; carries that section's time


def _s(path, inputs, rerun, **k):
    return Source(path, tuple(inputs), rerun, **k)


SOURCES = {
    "assembly": _s("cad/exports/full_assembly_verification.json", [*CAD, FULL_STEP, STLS], "cad/assembly.py --verify"),
    "frame_z": _s("cad/exports/frame_z_verification.txt", [c for c in CAD if not any(m in c for m in ("xy_", "toolhead", "assembly"))] + ["cad/verify_frame_z.py"],
                  "cad/verify_frame_z.py"),
    "xy_toolhead": _s("cad/exports/xy_toolhead_verification.json", [c for c in CAD if "z_stage" not in c and "assembly" not in c] + ["cad/verify_xy_toolhead.py"],
                      "cad/verify_xy_toolhead.py"),
    "step": _s(FULL_STEP, CAD, "cad/assembly.py --export"),
    "fea": _s(f"{METRICS}#fea_structural", [*_FEA, "analysis/fea_structural.py", "analysis/printed_parts.py", "analysis/voxel_fea.py"],
              "analysis/fea_structural.py", stamp="analysis/results/fea_modal_frequencies.png"),
    "motion": _s(f"{METRICS}#motion_dynamics", [*_FEA, "analysis/motion_dynamics.py"], "analysis/motion_dynamics.py",
                 stamp="analysis/results/motion_dynamics_curves.png"),
    "thermal": _s(f"{METRICS}#thermal_power", [*_FEA, "analysis/thermal_power.py", WIRES], "analysis/thermal_power.py",
                  stamp="analysis/results/thermal_and_power.png"),
    "tolerance": _s(f"{METRICS}#tolerance_stackup", [*_FEA, "analysis/tolerance_stackup.py"], "analysis/tolerance_stackup.py"),
    "dfm": _s("docs/dfm_metrics.json", ["docs/dfm_check.py", STLS], "docs/dfm_check.py --strict", isolated="dfm_metrics.json"),
    "lint": _s("lint/lint_report.json", ["lint_hardware.py", "lint/*.py", "lint/load_cases.json", "lint/support_whitelist.json", FULL_STEP, STLS, METRICS,
                                         "cad/exports/full_assembly_verification.json", "cad/params.py", "cad/xy_gantry.py", "bom/BOM.csv", SPECS, *FW, WIRES,
                                         "electronics/harness.py", "electronics/WIRING_AND_ELECTRONICS.md", "docs/ASSEMBLY_MANUAL.md",
                                         "software/p300.yaml", "software/firmware/*profile*", "analysis/_common.py"],
               "verify/verify_all.py", isolated="lint_report.json"),
    "kinematic": _s("verify/results/kinematic_sim.json", [*CAD, *FW, WIRES, "software/p300.yaml", "software/demo_output/calibration_cube.gcode",
                                                          "software/p300_studio/*.py", "analysis/_common.py", "analysis/motion_dynamics.py",
                                                          "verify/kinematic_envelope_sim.py"], "verify/kinematic_envelope_sim.py"),
    "bom": _s("verify/results/live/suite_bom.json", ["bom/verify_bom.py", "bom/BOM.csv", "bom/BOM_BUDGET_300.csv", SPECS, PARAMS, FW[0], WIRES], "verify/verify_all.py"),
    "budget": _s("verify/results/live/suite_budget.json", ["bom/verify_budget_300.py", "bom/BOM_BUDGET_300.csv", "bom/BOM.csv", SPECS], "verify/verify_all.py"),
    "pytest": _s("verify/results/live/suite_pytest.json", ["software/p300_studio/*", "software/tests/*.py", "software/tests/data/*", *FW,
                                                           "software/firmware/*profile*", "software/p300.yaml"], "verify/verify_all.py"),
    "web": _s("web/data/site_data.json", [FULL_STEP], "web/build_web_assets.py"),
    "video_en": _s("media/P300_CoreXY_Demo_EN.mp4", [FULL_STEP], "media/compose.py"),
    "video_fa": _s("media/P300_CoreXY_Demo_FA.mp4", [FULL_STEP], "media/compose.py"),
}


@lru_cache(maxsize=None)
def _sha(path: str, size: int, mtime_ns: int) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(1 << 20):
            h.update(b)
    return h.hexdigest()


def sha(p: Path) -> str:
    s = p.stat()
    return _sha(str(p), s.st_size, s.st_mtime_ns)


def expand(patterns) -> list[Path]:
    """Files behind the patterns. A pattern that matches nothing is an error: a missing input is not 'unchanged'."""
    out: set[Path] = set()
    for g in patterns:
        hit = [p for p in ROOT.glob(g) if p.is_file()]
        if not hit:
            raise FileNotFoundError(f"input {g} not found")
        out.update(hit)
    return sorted(out)


def fingerprint(patterns) -> str:
    h = hashlib.sha256()
    for p in expand(patterns):
        h.update(f"{p.relative_to(ROOT).as_posix()}\0{sha(p)}\n".encode())
    return h.hexdigest()


def write_atomic(path: Path, text: str) -> None:
    """Readers never see half a file, even when two runs overlap."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def artefact_sha(path: str) -> str:
    """Hash of a result file, or of one section of a shared JSON file."""
    f, _, sec = path.partition("#")
    if not sec:
        return sha(ROOT / f)
    return hashlib.sha256(json.dumps(load_json(ROOT / f)[sec], sort_keys=True).encode()).hexdigest()


@dataclass
class Loaded:
    name: str
    path: str
    fresh: bool
    how: str                                 # 'hash', 'mtime' or 'missing'
    reason: str                              # why it is not fresh
    rerun: str
    data: object = None


def _freshness(src: Source, rel: str) -> tuple[bool, str, str]:
    f, _, _sec = rel.partition("#")
    p = ROOT / f
    try:
        inputs = expand(src.inputs)
    except FileNotFoundError as e:
        return False, "missing", str(e)
    now = fingerprint(src.inputs)
    data = load_json(p) if p.suffix == ".json" and VERIFY in p.parents else None
    if isinstance(data, dict) and "inputs_sha256" in data:          # results of this harness carry their own hash
        return (True, "hash", "") if data["inputs_sha256"] == now else (False, "hash", "inputs changed since it was made")
    for rec in LIVE.glob("suite_*.json"):                           # producer was run by verify_all.py
        r = load_json(rec)
        if r.get("artefact") == rel and r.get("artefact_sha256") == artefact_sha(rel):
            return (True, "hash", "") if r["inputs_sha256"] == now else (False, "hash", "inputs changed since it was made")
    stamp = ROOT / src.stamp if src.stamp and (ROOT / src.stamp).exists() else p
    late = max(inputs, key=lambda q: q.stat().st_mtime_ns)
    if stamp.stat().st_mtime_ns >= late.stat().st_mtime_ns:
        return True, "mtime", ""
    return False, "mtime", f"older than {late.relative_to(ROOT).as_posix()}"


def load(name: str) -> Loaded:
    """The best available copy: a fresh one if there is any, otherwise the newest stale one, marked as such."""
    src = SOURCES[name]
    cands = [src.path] + ([f"verify/results/live/{src.isolated}"] if src.isolated else [])
    best = None
    for rel in sorted((c for c in cands if (ROOT / c.partition("#")[0]).exists()), key=lambda c: -(ROOT / c.partition("#")[0]).stat().st_mtime_ns):
        f, _, sec = rel.partition("#")
        try:
            data = load_json(ROOT / f) if f.endswith(".json") else (ROOT / f).read_text(encoding="utf-8") if f.endswith(".txt") else None
            data = data[sec] if sec else data
            fresh, how, why = _freshness(src, rel)
        except (json.JSONDecodeError, KeyError, OSError) as e:      # being rewritten, or broken: never evidence
            data, fresh, how, why = None, False, "missing", f"unreadable ({type(e).__name__})"
        got = Loaded(name, rel, fresh, how, why, src.rerun, data)
        if fresh:
            return got
        best = best or got
    return best or Loaded(name, src.path, False, "missing", "never produced", src.rerun)


def utf8_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
