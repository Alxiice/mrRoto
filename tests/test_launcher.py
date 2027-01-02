"""Tests of the Meshroom side of the editor, with a fake scene and without starting a process."""
import json
import os
import sys
from types import SimpleNamespace

import pytest
from PySide6.QtGui import QUndoStack

from mrRoto.launcher import Editor


class FakeAttribute:
    """An attribute of a node. Like in Meshroom, its path can have variables."""

    def __init__(self, value):
        self.value = value

    @property
    def evalValue(self):
        return os.path.expandvars(self.value)


def makeNode(graph):
    """Return a fake Roto node."""
    values = {"input": "/a.sfm", "masksFolder": "/masks", "shapes": "old",
              "outputType": "binary", "maskInvert": False}
    attributes = {name: FakeAttribute(value) for name, value in values.items()}
    return SimpleNamespace(graph=graph, locked=False, getName=lambda: "Roto_1", **attributes)


@pytest.fixture
def editor(app, monkeypatch):
    """The editor of a node, with new shapes in its session file. Its messages are in `sent`."""
    nodes = {}
    graph = SimpleNamespace(node=nodes.get, nodes=nodes)
    nodes["Roto_1"] = makeNode(graph)
    scene = SimpleNamespace(graph=graph, undoStack=QUndoStack())
    monkeypatch.setattr(app, "activeProject", scene, raising=False)
    editor = Editor(nodes["Roto_1"])
    editor.sessionPath.write_text(json.dumps({"shapes": "new"}), "utf-8")
    editor.sent = []
    editor.write = editor.sent.append
    yield editor
    editor.folder.cleanup()


def testVariablesOfThePathsAreReplaced(editor, monkeypatch):
    monkeypatch.setenv("ASSETS", "/assets")
    node = makeNode(editor.graph)
    node.input.value, node.masksFolder.value = "${ASSETS}/a.sfm", "${ASSETS}/masks"
    node.label = "Roto"
    node.nodeDesc = SimpleNamespace(provider=SimpleNamespace(runtimeEnv={}))
    editor.graph.filepath = "/scene.mg"
    other = Editor(node)
    other.start = lambda program, arguments: None
    other.launch()
    session = json.loads(other.sessionPath.read_text("utf-8"))
    assert (session["sfmData"], session["masksFolder"]) == ("/assets/a.sfm", "/assets/masks")
    assert session["output"] == {"isSoft": False, "isInverted": False}
    other.folder.cleanup()


@pytest.mark.skipif(sys.platform == "win32", reason="Qt finds Python itself on Windows.")
def testEditorStartsWithThePythonOfThePlugin(editor, tmp_path):
    python = tmp_path / "python"
    python.touch(mode=0o755)
    provider = SimpleNamespace(runtimeEnv={"PATH": str(tmp_path)})
    editor.node.nodeDesc = SimpleNamespace(provider=provider)
    editor.node.label = "Roto"
    editor.graph.filepath = "/scene.mg"
    programs = []
    editor.start = lambda program, arguments: programs.append(program)
    editor.launch()
    python.unlink()
    editor.launch()  # Qt reports that it is missing.
    assert programs == [str(python), "python"]


def testSavePutsTheShapesInTheNodeWithoutBlocking(editor):
    assert editor._save() is None
    assert editor.node.shapes.value == "new"
    editor._checkNode()
    assert editor.sent == []


def testSaveMarksTheProjectAsModifiedWithoutAnUndoStep(app, editor):
    undoStack = app.activeProject.undoStack
    editor._save()
    assert not undoStack.isClean() and undoStack.count() == 0
    undoStack.setClean()  # Meshroom does this when it saves the project.
    editor._save()  # The shapes are the same.
    assert undoStack.isClean()


def testSaveIsRefusedWhileTheNodeComputes(editor):
    editor.node.locked = True
    assert "computing" in editor._save()
    assert editor.node.shapes.value == "old"


@pytest.mark.parametrize("name", ["input", "masksFolder"])
def testChangedInputBlocksUntilItIsBack(editor, name):
    attribute = getattr(editor.node, name)
    before, attribute.value = attribute.value, ""
    editor._checkNode()
    editor._checkNode()
    assert "have changed" in editor._save()
    assert editor.node.shapes.value == "old"
    attribute.value = before
    editor._checkNode()
    assert editor.sent == [b"blocked: The inputs of the node have changed.\n", b"unblocked\n"]


def testOutputSettingsAreSentWithoutBlocking(editor):
    editor.node.outputType.value = "soft"
    editor._checkNode()
    editor._checkNode()
    assert editor.sent == [b'output: {"isSoft": true, "isInverted": false}\n']


def testDeletedNodeBlocksUntilItIsBack(editor):
    del editor.graph.nodes["Roto_1"]
    editor._checkNode()
    assert "no longer in the scene" in editor._save()
    editor.graph.nodes["Roto_1"] = makeNode(editor.graph)  # An undo makes another object.
    editor._checkNode()
    assert editor.sent == [b"blocked: The node is no longer in the scene.\n", b"unblocked\n"]
