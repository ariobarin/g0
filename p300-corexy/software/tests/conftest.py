import sys
from pathlib import Path

import pytest

SOFTWARE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SOFTWARE))

from p300_studio.machine_config import P300Config  # noqa: E402
from p300_studio.sample_models import calibration_cube, hollow_cylinder  # noqa: E402
from p300_studio.slicer import Slicer  # noqa: E402


@pytest.fixture
def config():
    return P300Config()


@pytest.fixture(scope="session")
def cube():
    return Slicer(P300Config()).slice(calibration_cube(), "cube")


@pytest.fixture(scope="session")
def ring():
    return Slicer(P300Config()).slice(hollow_cylinder(), "ring")
