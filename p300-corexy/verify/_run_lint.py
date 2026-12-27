"""Run lint_hardware.py's rules, but write the report to verify/results/live so a CI run never touches lint/."""

import sys

sys.dont_write_bytecode = True
import _evidence as ev  # noqa: E402

sys.path.insert(0, str(ev.ROOT))
import lint_hardware as H  # noqa: E402
from lint.core import summary  # noqa: E402

ev.utf8_stdout()
if not (ev.ROOT / H.STEP).is_file():
    print(H.NO_STEP)
    sys.exit(2)
lint, project = H.Lint(), H.Project(ev.ROOT)
for r in H.RULES:
    lint.run(r, project)
ids = [c.id for c in lint.checks]
if len(ids) != len(set(ids)):
    sys.exit("duplicate check ids")
print(H.scorecard(lint.checks, False, False))
ev.write_atomic(ev.LIVE / "lint_report.json", H.to_json(lint.checks))
s = summary(lint.checks)
print(f"SUMMARY {s['pass']}/{s['checks']} checks pass, {s['p0_fail']} P0 fail, {s['p1_fail']} P1 remarks")
sys.exit(int(s["p0_fail"] > 0))
