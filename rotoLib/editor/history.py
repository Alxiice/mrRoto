"""Undo and redo of the changes made to the shapes."""
from dataclasses import dataclass
from pathlib import Path

from rotoLib.editor.historyFile import HistoryFile
from rotoLib.shapes import RotoData, fromChangeJson, toChangeJson


@dataclass
class State:
    """The shapes after a change, and the name of this change."""
    name: str
    data: RotoData


class History:
    """The successive states of the shapes.

    A state must never be modified: a change makes a new RotoData, with a copy of the shape that
    changes and the same other shapes. So each state only takes the memory of one shape.

    With a path, the states are also kept in a file, for the next time the editor opens.
    """

    def __init__(self, data: RotoData, path: Path | None = None) -> None:
        """Start from this data, at its place in the states of the file.

        The other states are still there: undo goes to the older ones, and redo to the newer ones,
        which a crash can leave. If the data is not in the file, it is added after them.
        """
        self.problem: str = ""  # Why the changes are not kept in the file.
        self._path: Path | None = path
        self._file: HistoryFile | None = HistoryFile(path) if path else None
        self._states: list[State] = []
        self._readFile()
        self._index: int = len(self._states) - 1  # Of the current state.
        while self._index >= 0 and self._states[self._index].data != data:
            self._index -= 1
        if self._index < 0:
            self._index = len(self._states) - 1
            self.add(data, "Open the editor")

    @property
    def data(self) -> RotoData:
        """Return the shapes of the current state."""
        return self._states[self._index].data

    @property
    def names(self) -> list[str]:
        """Return the names of all the changes, also those that were undone."""
        return [state.name for state in self._states]

    @property
    def index(self) -> int:
        """Return the position of the current state."""
        return self._index

    @property
    def canUndo(self) -> bool:
        return self._index > 0

    @property
    def canRedo(self) -> bool:
        return self._index < len(self._states) - 1

    def getState(self, index: int) -> State:
        """Return a state by its position, also one that was undone."""
        return self._states[index]

    def add(self, data: RotoData, name: str) -> None:
        """Add a state after the current one. The states that were undone are lost."""
        kept = self._index + 1
        self._writeToFile(kept, name, data)
        self._states[kept:] = [State(name, data)]
        self._index = kept

    def undo(self) -> None:
        """Go back to the previous state, if there is one."""
        self._index = max(self._index - 1, 0)

    def redo(self) -> None:
        """Go to the next state, if there is one."""
        self._index = min(self._index + 1, len(self._states) - 1)

    def goTo(self, index: int) -> None:
        """Go to any state. The others stay in the history."""
        self._index = index

    def _readFile(self) -> None:
        """Read the states of the file. After a problem, the file is left as it is."""
        if not self._file:
            return
        try:
            for kept, name, text in self._file.read():
                data = fromChangeJson(text, self._getDataBefore(kept))
                self._states[kept:] = [State(name, data)]
        except (OSError, ValueError, IndexError) as error:
            self._stopFile(error)

    def _writeToFile(self, kept: int, name: str, data: RotoData) -> None:
        """Write a new state, which comes after the first ones that are kept."""
        if not self._file:
            return
        try:
            self._file.add(kept, name, toChangeJson(data, self._getDataBefore(kept)))
        except OSError as error:
            self._stopFile(error)

    def _getDataBefore(self, index: int) -> RotoData:
        """Return the shapes before a state. Before the first one, there are none."""
        return self._states[index - 1].data if index else RotoData()

    def _stopFile(self, error: Exception) -> None:
        """Continue in memory only, and say why, with the file that the user may have to delete."""
        self.problem = f"The history is not kept on the disk, in {self._path}. {error}"
        self._file = None
