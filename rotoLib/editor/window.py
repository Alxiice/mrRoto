"""Window of the editor."""
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QWindow
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle

from rotoLib.editor.backend import Backend

MAIN_FILE = Path(__file__).parent / "qml" / "Main.qml"


def openWindow(backend: Backend) -> QQmlApplicationEngine:
    """Open the window. It stays open as long as the returned engine exists."""
    QQuickStyle.setStyle("Fusion")
    engine = QQmlApplicationEngine()
    engine.addImageProvider("roto", backend.imageProvider)
    engine.setInitialProperties({"backend": backend})
    engine.load(MAIN_FILE)
    if not engine.rootObjects():
        raise RuntimeError(f"Cannot open '{MAIN_FILE}'.")
    return engine


def bringForward(window: QWindow) -> None:
    """Show the window above the others."""
    window.setWindowStates(window.windowStates() & ~Qt.WindowMinimized)
    window.raise_()
    window.requestActivate()
