"""Result model, project access and scorecard output shared by all lint rules."""

from __future__ import annotations

import csv
import json
import re
import traceback
from dataclasses import asdict, dataclass, field
from functools import cached_property
from pathlib import Path

CATEGORIES = {
    "LINT-DFM": "STL printability and layer direction",
    "LINT-FAST": "Fastener depth, head clearance, BOM parity",
    "LINT-ELEC": "Electrical safety and firmware/CAD parity",
    "LINT-FEA": "Structural, dynamics and thermal gate",
    "LINT-CAD": "Full-assembly BREP and STEP integrity",
}


@dataclass
class Check:
    id: str
    severity: str            # P0 blocks the release (exit 1); P1 is reported only
    ok: bool
    title: str
    file: str
    measured: object = None
    limit: str = ""
    hint: str = ""
    refs: list[str] = field(default_factory=list)

    @property
    def category(self) -> str:
        return "-".join(self.id.split("-")[:2])


class Lint:
    """Collects checks. A rule that crashes or finds no input is a P0 failure, never a silent pass."""

    def __init__(self) -> None:
        self.checks: list[Check] = []

    def add(self, id: str, severity: str, ok: bool, title: str, file: str, measured=None, limit: str = "",
            hint: str = "", refs: str = "") -> bool:
        assert severity in ("P0", "P1") and id.rsplit("-", 1)[0].startswith("LINT-")
        self.checks.append(Check(id, severity, bool(ok), title, file, measured, limit, "" if ok else hint,
                                 [r.strip() for r in refs.split(";") if r.strip()]))
        return bool(ok)

    @staticmethod
    def _reason(e: Exception, project) -> str:
        """Error text without absolute paths, so the report is the same on every machine."""
        if isinstance(e, OSError) and e.filename:
            f = Path(e.filename)
            root = getattr(project, "root", None)
            return f"{type(e).__name__}: {f.relative_to(root).as_posix() if root and f.is_relative_to(root) else f.name}"
        return f"{type(e).__name__}: {e}"

    def run(self, rule, project) -> None:
        cat = rule.category
        before = len(self.checks)
        try:
            rule(self, project)
        except Exception as e:  # noqa: BLE001  fail closed on anything
            where = traceback.extract_tb(e.__traceback__)[-1]
            self.add(f"{cat}-ERROR:{rule.__name__}", "P0", False, f"rule {rule.__name__} could not run",
                     f"{Path(where.filename).name}:{where.lineno}", self._reason(e, project), "rule must complete",
                     "An input is missing or changed shape. Restore it, or update the rule. Not a pass.")
        else:
            if len(self.checks) == before:
                self.add(f"{cat}-ERROR:{rule.__name__}", "P0", False, f"rule {rule.__name__} checked nothing", "lint",
                         0, ">= 1 check", "The rule matched no input, so nothing was verified.")


def rule(category: str):
    def deco(f):
        f.category = category
        return f
    return deco


@dataclass
class BomRow:
    id: str
    category: str
    name: str
    spec: str
    qty: int
    sku: str
    notes: str

    @property
    def text(self) -> str:
        """What is being bought. Notes are commentary and never count as evidence."""
        return f"{self.name} | {self.spec} | {self.sku}".replace("×", "x")

    @property
    def pack(self) -> int:
        m = re.search(r"(\d+)\s*-?\s*(?:pack|pcs?\b|piece)|(?:pack|set) of (\d+)", f"{self.name} | {self.spec}", re.I)
        return int(m.group(1) or m.group(2)) if m else 1

    @property
    def total(self) -> int:
        return self.qty * self.pack

    @property
    def assortment(self) -> bool:
        return bool(re.search(r"assort|\bkit\b", self.text, re.I))

    def screw_lengths(self) -> dict[tuple[float, float], int]:
        """{(thread, length): pieces}. An assortment only counts the lengths its spec column names."""
        src = f"{self.name} | {self.spec}".replace("×", "x")
        found: dict[tuple[float, float], int] = {}
        for m in re.finditer(r"\bM(\d(?:\.\d)?)\s*x\s*(\d+(?:\.\d+)?)(?!\s*x\s*\d)(?:\s*\((\d+)\s*packs?\))?", src, re.I):
            k = (float(m.group(1)), float(m.group(2)))
            found[k] = max(found.get(k, -1), int(m.group(3)) * self.pack if m.group(3) else -1)
        n = sum(v == -1 for v in found.values())
        return {k: v if v >= 0 else self.total // n for k, v in found.items()}


class Project:
    """Lazy, read-only access to the project files."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def path(self, rel: str) -> Path:
        return self.root / rel

    def text(self, rel: str) -> str:
        return self.path(rel).read_text(encoding="utf-8")

    @cached_property
    def specs(self) -> dict:
        return json.loads(self.text("bom/component_specs.json"))

    @cached_property
    def metrics(self) -> dict:
        return json.loads(self.text("analysis/results/metrics.json"))

    @cached_property
    def verification(self) -> dict:
        return json.loads(self.text("cad/exports/full_assembly_verification.json"))

    @cached_property
    def bom(self) -> list[BomRow]:
        with self.path("bom/BOM.csv").open(encoding="utf-8-sig", newline="") as f:
            return [BomRow(r["Item_ID"], r["Category"], r["Part_Name"], r["Spec_Dimensions"], int(r["Qty"]),
                           r["SKU_or_Search_Term"], r["Notes"]) for r in csv.DictReader(f) if r["Item_ID"]]

    @cached_property
    def wires(self) -> dict[str, dict]:
        with self.path("electronics/WIRE_SCHEDULE.csv").open(encoding="utf-8-sig", newline="") as f:
            return {r["Wire_ID"]: r for r in csv.DictReader(f)}

    @cached_property
    def cfg(self) -> dict[str, dict[str, str]]:
        """printer.cfg as {section: {key: value}}. SAVE_CONFIG lines (#*#) override, as in Klipper."""
        out: dict[str, dict[str, str]] = {}
        for saved in (False, True):
            sec = None
            for line in self.text("software/firmware/printer.cfg").splitlines():
                if line.startswith("#*#") != saved:
                    continue
                line = line[3:].strip() if saved else line
                line = re.split(r"\s[#;]|^[#;]", line)[0].rstrip()
                if m := re.match(r"\[([^\]]+)\]", line):
                    sec = out.setdefault(" ".join(m.group(1).split()), {})
                elif sec is not None and (m := re.match(r"([A-Za-z]\w*)\s*[:=]\s*(.*)$", line)):
                    sec[m.group(1).lower()] = m.group(2).strip()
        return out

    @cached_property
    def step(self):
        from .geometry import read_step
        return read_step(self.path(STEP))

    @cached_property
    def stls(self) -> dict:
        from .geometry import load_stls
        return load_stls(self.path("cad/exports/stl"))

    @cached_property
    def placed(self) -> dict:
        """{stl stem: Placement}: every STL located in the assembly by matching it to its STEP solid."""
        from .geometry import register
        return {s: p for s, m in self.stls.items() if (p := register(s, m, self.step))}

    def bom_match(self, pattern: str, exclude: str = "") -> list[BomRow]:
        return [r for r in self.bom if re.search(pattern, r.text, re.I) and not (exclude and re.search(exclude, r.text, re.I))]


STEP = "cad/exports/P300_CoreXY_Full_Assembly.step"
RELEASE_URL = "https://github.com/ariobarin/g0/releases/tag/v1.0"
NO_STEP = f"STEP file missing: run python cad/assembly.py or download from {RELEASE_URL}"


def summary(checks: list[Check]) -> dict:
    cats = {}
    for c in CATEGORIES:
        k = [x for x in checks if x.category == c]
        cats[c] = {"checks": len(k), "pass": sum(x.ok for x in k),
                   "p0_fail": sum(not x.ok and x.severity == "P0" for x in k),
                   "p1_fail": sum(not x.ok and x.severity == "P1" for x in k)}
    tot = {k: sum(v[k] for v in cats.values()) for k in ("checks", "pass", "p0_fail", "p1_fail")}
    return {"verdict": "FAIL" if tot["p0_fail"] else "PASS", **tot, "categories": cats}


def to_json(checks: list[Check]) -> str:
    """No timestamps or absolute paths: the same inputs give the same bytes."""
    rows = [{"status": "PASS" if c.ok else "FAIL", "category": c.category, **{k: v for k, v in asdict(c).items() if k != "ok"}}
            for c in checks]
    return json.dumps({"summary": summary(checks), "checks": rows}, indent=1, ensure_ascii=False) + "\n"


def scorecard(checks: list[Check], color: bool, verbose: bool) -> str:
    def c(code, s):
        return f"\x1b[{code}m{s}\x1b[0m" if color else s

    s, out = summary(checks), []
    for cat, title in CATEGORIES.items():
        k, n = [x for x in checks if x.category == cat], s["categories"][cat]
        if not k:
            continue
        state = c("1;31", "FAIL") if n["p0_fail"] else c("1;32", "PASS")
        out.append(f"\n{state} {c('1', cat)}  {title}: {n['pass']}/{n['checks']} pass, {n['p0_fail']} P0, {n['p1_fail']} P1")
        for x in sorted(k, key=lambda x: (x.ok, x.severity)):
            if x.ok and not verbose:
                continue
            tag = c("32", "ok  ") if x.ok else c("31" if x.severity == "P0" else "33", f"{x.severity}  ")
            val = f" = {x.measured}" if x.measured is not None else ""
            out.append(f"  {tag}{x.id}: {x.title}{val}" + (f" (need {x.limit})" if x.limit else ""))
            if not x.ok:
                out.append(c("2", f"        {x.file}" + (f"  [{'; '.join(x.refs)}]" if x.refs else "")))
                out.append(c("2", f"        fix: {x.hint}"))
    v = c("1;31", "RELEASE BLOCKED") if s["p0_fail"] else c("1;32", "RELEASE GATE PASSED")
    out.append(f"\n{v}: {s['pass']}/{s['checks']} checks pass, {s['p0_fail']} P0 fail, {s['p1_fail']} P1 fail")
    return "\n".join(out)
