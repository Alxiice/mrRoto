"""Settings shared by the tests."""
import os
import sys
from pathlib import Path

import pytest

# The tests of the editor do not open windows on the screen, and do not need a graphics card.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")

# The package of the nodes, as Meshroom loads it.
sys.path.insert(0, str(Path(__file__).parents[1] / "meshroom"))


@pytest.fixture(scope="session")
def app():
    """The Qt application that the windows need."""
    from PySide6.QtGui import QGuiApplication
    return QGuiApplication.instance() or QGuiApplication([])
