"""Settings shared by the tests."""
import os
import sys
from pathlib import Path

import pytest

# The tests of the editor do not open windows on the screen, and do not need a graphics card.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")

# The libraries of an installed Meshroom. Without them, many tests are skipped.
if "MESHROOM_INSTALL_DIR" in os.environ:
    meshroomFolder = Path(os.environ["MESHROOM_INSTALL_DIR"])
    os.environ["ALICEVISION_ROOT"] = str(meshroomFolder / "aliceVision")
    libFolder = "lib" if sys.platform == "win32" else "lib64"
    sys.path.insert(0, str(meshroomFolder / "aliceVision" / libFolder / "python"))
    # Last, because it also has incomplete copies of standard modules.
    sys.path.append(str(meshroomFolder / "lib"))
    import pyalicevision  # noqa: F401  OpenImageIO only finds its DLLs after this import.

# The package of the nodes, as Meshroom loads it.
sys.path.insert(0, str(Path(__file__).parents[1] / "meshroom"))


@pytest.fixture(scope="session")
def app():
    """The Qt application that the windows need."""
    from PySide6.QtGui import QGuiApplication
    app = QGuiApplication.instance() or QGuiApplication([])
    app.setOrganizationName("mrRoto")
    app.setApplicationName("test")
    return app
