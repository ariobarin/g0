"""One-step demo: slice, validate, simulate and preview the built-in models.

    python demo_calibration_cube.py [any option of 'p300_studio.cli demo']
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from p300_studio.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main(["demo", "--output", str(HERE / "demo_output"), *sys.argv[1:]]))
