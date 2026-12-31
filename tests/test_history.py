"""Tests of the undo history."""
# Simple texts replace the RotoData.
# pyright: reportArgumentType=false
from rotoLib.editor.history import History


def testUndoAndRedoGoThroughTheStates():
    history = History("a")
    history.add("b")
    history.add("c")
    undo, redo, shown = history.undo, history.redo, []
    for move in (undo, undo, undo, redo, redo, redo):
        move()
        shown.append(history.data)
    assert shown == ["b", "a", "a", "b", "c", "c"]


def testButtonsFollowThePosition():
    history = History("a")
    assert (history.canUndo, history.canRedo) == (False, False)
    history.add("b")
    assert (history.canUndo, history.canRedo) == (True, False)
    history.undo()
    assert (history.canUndo, history.canRedo) == (False, True)


def testAChangeAfterAnUndoReplacesWhatWasUndone():
    history = History("a")
    history.add("b")
    history.add("c")
    history.undo()
    history.undo()
    history.add("d")
    assert (history.data, history.canRedo) == ("d", False)
    history.undo()
    assert history.data == "a"
