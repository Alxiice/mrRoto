"""Settings shared by the tests."""
import os

import pytest

# The tests of the editor do not open windows on the screen, and do not need a graphics card.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")


@pytest.fixture(scope="session")
def app():
    """The Qt application that the windows need."""
    from PySide6.QtGui import QGuiApplication
    return QGuiApplication.instance() or QGuiApplication([])
