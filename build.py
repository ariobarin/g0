#!/usr/bin/env python3
"""Rebuild and verify all 74 G0-300 and G0-180 printable STLs from Python source."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main() -> int:
    return subprocess.call([sys.executable, str(ROOT / "tools" / "rebuild_stls.py"), *sys.argv[1:]], cwd=ROOT)


if __name__ == "__main__":
    raise SystemExit(main())
