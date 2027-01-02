"""Start the editor from Meshroom, and put the saved shapes in the node.

The editor is another process, so that it cannot freeze or crash Meshroom.
The messages between them are described in rotoLib/editor/session.py.
"""
# Qt always has an application here, and a node that can be saved is in the scene.
# pyright: reportOptionalMemberAccess=false
import json
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import QCoreApplication, QProcess, QProcessEnvironment, QTimer

_editors = []  # The open editors.


def openEditor(node) -> None:
    """Open the editor of a node, or bring it forward if it is already open."""
    for editor in _editors:
        if editor.findNode() is node:
            editor.bringForward()
            return
    editor = Editor(node)
    editor.launch()
    if not editor.waitForStarted():
        showError(editor.errorString())
        return
    _editors.append(editor)
    editor.finished.connect(lambda: _editors.remove(editor))


def showError(details: str) -> None:
    """Show why the editor has stopped, in Meshroom's own dialog."""
    from meshroom.ui.scene import Message
    QCoreApplication.instance().activeProject.error.emit(
        Message("mrRoto", "The editor has stopped.", details))


class Editor(QProcess):
    """The process of the editor of one node."""

    def __init__(self, node):
        super().__init__(QCoreApplication.instance())
        self.node = node
        self.graph = node.graph
        self.inputs = self._readInputs(node)
        self.output = self._readOutput(node)
        self.problem = None  # Why the editor is blocked, if it is.
        self.folder = TemporaryDirectory(prefix="mrRoto_")
        self.sessionPath = Path(self.folder.name, "session.json")
        self.readyReadStandardOutput.connect(self._readMessages)
        self.finished.connect(self._onFinished)
        # No single signal covers a changed link, a deleted node, an undo and another scene.
        timer = QTimer(self, interval=500)
        timer.timeout.connect(self._checkNode)
        self.started.connect(timer.start)

    def launch(self) -> None:
        """Write the session file and start the process."""
        sfmData, masksFolder = self.inputs
        session = {
            "nodeName": self.node.getName(),
            "nodeLabel": self.node.label,
            "scene": self.graph.filepath,
            "sfmData": sfmData,
            "masksFolder": masksFolder,
            "output": self.output,
            "shapes": self.node.shapes.value,
        }
        self.sessionPath.write_text(json.dumps(session), "utf-8")
        environment = QProcessEnvironment()
        for name, value in self.node.nodeDesc.provider.runtimeEnv.items():
            environment.insert(name, value)
        # The plugins of Meshroom, which the editor does not use. They need the same version of Qt.
        environment.remove("QT_PLUGIN_PATH")
        environment.remove("QML2_IMPORT_PATH")
        # Windows would use another encoding, and break the accents of the errors.
        environment.insert("PYTHONIOENCODING", "utf-8")
        self.setProcessEnvironment(environment)
        self.start(self._findPython(), ["-m", "rotoLib.editor", str(self.sessionPath)])

    def _findPython(self) -> str:
        """Return the Python of the plugin, or only its name if Qt must find it or report it."""
        if sys.platform == "win32":
            return "python"
        # Here, Qt would look for it in the PATH of Meshroom, not in the one of the plugin.
        return shutil.which("python", path=self.processEnvironment().value("PATH")) or "python"

    def findNode(self):
        """Return the node, or None if it is no longer in the scene.

        A deleted node comes back as another object when the deletion is undone, so the node is
        found by its name. A deleted object keeps getName(), but not the name property.
        """
        scene = QCoreApplication.instance().activeProject
        return scene.graph.node(self.node.getName()) if scene.graph is self.graph else None

    def _readInputs(self, node) -> tuple[str, str]:
        """Return the paths that the editor shows. They change with the nodes that write them.

        They can have variables, like ${ASSETS}/masks. Only Meshroom can replace them.
        """
        return node.input.evalValue, node.masksFolder.evalValue

    def _readOutput(self, node) -> dict[str, bool]:
        """Return the settings that change the values of the masks. See Output."""
        return {"isSoft": node.outputType.value == "soft", "isInverted": node.maskInvert.value}

    def _findProblem(self) -> str | None:
        """Return why the editor no longer matches its node, or None."""
        node = self.findNode()
        if node is None:
            return "The node is no longer in the scene."
        if self._readInputs(node) != self.inputs:
            return "The inputs of the node have changed."
        return None

    def _checkNode(self) -> None:
        """Block the editor when it no longer matches its node, and free it when it does again.

        The output settings do not block it, as the shapes still fit the images.
        """
        problem = self._findProblem()
        if problem != self.problem:
            self.problem = problem
            self.write(f"blocked: {problem}\n".encode() if problem else b"unblocked\n")
        if problem:
            return
        output = self._readOutput(self.findNode())
        if output != self.output:
            self.output = output
            self.write(f"output: {json.dumps(output)}\n".encode())

    def bringForward(self) -> None:
        """Show the window of the editor above the others."""
        if sys.platform == "win32":
            # Windows lets a program come forward only if the current one allows it.
            import ctypes
            ctypes.windll.user32.AllowSetForegroundWindow(self.processId())
        self.write(b"show\n")

    def _readMessages(self) -> None:
        for line in self.readAllStandardOutput().data().decode("utf-8", "replace").splitlines():
            if line == "saved":
                problem = self._save()
                self.write(f"refused: {problem}\n".encode() if problem else b"ok\n")

    def _save(self) -> str | None:
        """Put the shapes of the session file in the node. Return the problem, if any."""
        problem = self._findProblem()
        if problem:
            return problem
        node = self.findNode()
        if node.locked:
            return "the node is computing"
        shapes = json.loads(self.sessionPath.read_text("utf-8"))["shapes"]
        if shapes != node.shapes.value:
            # The editor has its own history, so this adds no undo step in Meshroom.
            # Meshroom must still know that the project has changed, to offer to save it.
            node.shapes.value = shapes
            QCoreApplication.instance().activeProject.undoStack.resetClean()
        return None

    def _onFinished(self, exitCode: int) -> None:
        self.folder.cleanup()
        if exitCode != 0:
            errors = self.readAllStandardError().data().decode("utf-8", "replace")
            showError("\n".join(errors.splitlines()[-3:]))
        self.deleteLater()
