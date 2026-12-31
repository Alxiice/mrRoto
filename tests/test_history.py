"""Tests of the undo history, in memory and in its file."""
# Simple texts replace the RotoData in the first tests.
# pyright: reportArgumentType=false
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from rotoLib.editor.history import History
from rotoLib.editor.historyFile import findHistoryPath
from rotoLib.shapes import RotoData, fromJson, toJson
from test_rasterizer import makeBox


def testUndoAndRedoGoThroughTheStates():
    history = History("a")
    history.add("b", "Change")
    history.add("c", "Change")
    undo, redo, shown = history.undo, history.redo, []
    for move in (undo, undo, undo, redo, redo, redo):
        move()
        shown.append(history.data)
    assert shown == ["b", "a", "a", "b", "c", "c"]


def testButtonsFollowThePosition():
    history = History("a")
    assert (history.canUndo, history.canRedo) == (False, False)
    history.add("b", "Change")
    assert (history.canUndo, history.canRedo) == (True, False)
    history.undo()
    assert (history.canUndo, history.canRedo) == (False, True)


def testGoingToAnyState():
    history = History("a")
    history.add("b", "First")
    history.add("c", "Second")
    assert (history.names, history.index) == (["Open the editor", "First", "Second"], 2)
    history.goTo(0)
    assert (history.data, history.index, len(history.names)) == ("a", 0, 3)
    history.goTo(2)
    assert history.data == "c"


def testAChangeAfterAnUndoReplacesWhatWasUndone():
    history = History("a")
    history.add("b", "Change")
    history.add("c", "Change")
    history.undo()
    history.undo()
    history.add("d", "Change")
    assert (history.data, history.canRedo) == ("d", False)
    history.undo()
    assert history.data == "a"


@pytest.fixture
def path(tmp_path):
    """The file of a history, in a folder that does not exist yet."""
    return tmp_path / "history" / "Roto_1.txt"


def makeStates():
    """Return four states: no shape, a, a and b, then a moved with b."""
    a, b = (replace(makeBox(0, 0, 9, 9), name=name) for name in "ab")
    moved = a.copyAndSetKey(5, a.path.getValueAt(1) + 1 / 3)
    return [RotoData(shapes=shapes) for shapes in ([], [a], [a, b], [moved, b])]


def writeStates(path, states):
    """Write a history where each state comes after the previous one."""
    history = History(states[0], path)
    for state in states[1:]:
        history.add(state, "Change")
    return history


def readBack(data):
    """Return the data as the node gives it, with rounded positions."""
    return fromJson(toJson(data))


def listStates(history):
    """Return the JSON texts of all the states, from the first one."""
    while history.canUndo:
        history.undo()
    texts = [toJson(history.data)]
    while history.canRedo:
        history.redo()
        texts.append(toJson(history.data))
    return texts


@pytest.mark.parametrize("current", range(4))
def testHistoryOpensAtTheShapesOfTheNode(path, current):
    states = makeStates()
    writeStates(path, states)
    history = History(readBack(states[current]), path)
    assert toJson(history.data) == toJson(states[current])
    assert (history.canUndo, history.canRedo) == (current > 0, current < 3)
    assert listStates(history) == [toJson(state) for state in states]
    assert history.names == ["Open the editor"] + ["Change"] * 3


def testOnlyTheShapeThatChangesIsWritten(path):
    writeStates(path, makeStates())
    lines = path.read_text().splitlines()
    assert [line.count('"name"') for line in lines] == [0, 1, 1, 1]
    history = History(readBack(makeStates()[3]), path)
    moved, b = history.data.shapes
    history.undo()
    assert history.data.shapes[1] is b and history.data.shapes[0] is not moved


def testUndoneStatesAreAlsoReplacedInTheFile(path):
    states = makeStates()
    history = writeStates(path, states[:3])
    history.undo()
    history.undo()
    history.add(states[3], "Change")
    del history  # Closes the file.
    assert listStates(History(readBack(states[3]), path)) == [toJson(states[0]),
                                                              toJson(states[3])]


def testUnknownShapesAreAddedAfterTheOthers(path):
    states = makeStates()
    writeStates(path, states[:3])
    assert listStates(History(readBack(states[3]), path)) == [toJson(state) for state in states]


def testLineCutByACrashIsIgnored(path):
    states = makeStates()
    writeStates(path, states)
    path.write_bytes(path.read_bytes()[:-20])
    history = History(readBack(states[2]), path)
    assert not history.canRedo and not history.problem
    history.add(states[3], "Change")
    del history  # Closes the file.
    assert listStates(History(readBack(states[3]), path)) == [toJson(state) for state in states]


@pytest.mark.parametrize("line", ["hello", '1\t""\t{}', '9\t""\t{}', "é"])
def testDamagedFileIsLeftAsItIs(path, line):
    states = makeStates()
    writeStates(path, states[:2])
    with path.open("a", encoding="utf-8") as file:
        file.write(line + "\n")
    before = path.read_bytes()
    history = History(states[1], path)
    assert f"not kept on the disk, in {path}" in history.problem
    history.add(states[2], "Change")  # The history still works in memory.
    history.undo()
    assert toJson(history.data) == toJson(states[1])
    assert path.read_bytes() == before


def testOnlyOneEditorUsesTheFile(path):
    states = makeStates()
    first = writeStates(path, states[:2])
    second = History(states[0], path)
    assert "Another editor" in second.problem and f"{path}.lock" in second.problem
    second.add(states[3], "Change")  # In memory only.
    first.add(states[2], "Change")
    del first
    third = History(readBack(states[2]), path)
    assert not third.problem
    assert listStates(third) == [toJson(state) for state in states[:3]]


def testLockOfACrashedEditorIsIgnored(path):
    code = ("import os, sys; from pathlib import Path; from rotoLib.shapes import RotoData;"
            "from rotoLib.editor.history import History;"
            "history = History(RotoData(), Path(sys.argv[1])); os._exit(1)")
    subprocess.run([sys.executable, "-c", code, str(path)], cwd=Path(__file__).parents[1])
    assert Path(f"{path}.lock").exists()
    history = History(RotoData(), path)
    assert not history.problem and history.data == RotoData()


def testFileThatCannotBeWrittenIsReported(path):
    path.parent.write_text("A file with the name of the folder.")
    history = writeStates(path, makeStates())
    assert "not kept on the disk" in history.problem
    assert len(listStates(history)) == 4


def testNamesInTheFileCanHaveAnyCharacter(path):
    history = writeStates(path, makeStates()[:1])
    history.add(makeStates()[1], "tab\t, line\n, é")
    del history  # Closes the file.
    assert History(RotoData(), path).names[1] == "tab\t, line\n, é"


def testEachNodeSceneAndInputHasItsOwnFile():
    paths = {findHistoryPath(node, scene, sfmData) for node in ("Roto_1", "Roto_2")
             for scene in ("/v1.mg", "/v2.mg") for sfmData in ("/a.sfm", "/b.sfm")}
    assert len(paths) == 8
    assert findHistoryPath("Roto_1", "/v1.mg", "/a.sfm") in paths
