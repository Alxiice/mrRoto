"""Open the editor on a session file: python -m rotoLib.editor <session file>"""
import sys

from PySide6.QtGui import QGuiApplication

from rotoLib.editor.backend import Backend
from rotoLib.editor.historyFile import findHistoryPath
from rotoLib.editor.savedCopies import SavedCopies, findCopiesFolder
from rotoLib.editor.session import Session
from rotoLib.editor.window import bringForward, openWindow
from rotoLib.sequence import checkSequence, loadViews


def main() -> int | str:
    """Open the window until the user closes it. Return the error, which Meshroom shows."""
    app = QGuiApplication(sys.argv)
    # Where the window keeps its settings.
    app.setOrganizationName("mrRoto")
    app.setApplicationName("mrRoto")
    try:
        session = Session(sys.argv[1])
        views = loadViews(session.sfmData)
        checkSequence(views)
    except (OSError, ValueError) as error:
        return str(error)
    historyPath = findHistoryPath(session.nodeName, session.scene, session.sfmData)
    backend = Backend(session, views, historyPath, SavedCopies(findCopiesFolder()))
    engine = openWindow(backend)
    session.shown.connect(lambda: bringForward(
        engine.rootObjects()[0]))  # pyright: ignore[reportArgumentType]  It is a window.
    session.listen()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
