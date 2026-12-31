"""Undo and redo of the changes made to the shapes."""
from rotoLib.shapes import RotoData


class History:
    """The successive states of the shapes, each one a RotoData.

    A state must never be modified: a change makes a new RotoData, with a copy of the shape that
    changes and the same other shapes. So each state only takes the memory of one shape.
    """

    def __init__(self, data: RotoData) -> None:
        self._states: list[RotoData] = [data]
        self._index: int = 0  # Of the current state.

    @property
    def data(self) -> RotoData:
        """Return the current state."""
        return self._states[self._index]

    @property
    def canUndo(self) -> bool:
        return self._index > 0

    @property
    def canRedo(self) -> bool:
        return self._index < len(self._states) - 1

    def add(self, data: RotoData) -> None:
        """Add a state after the current one. The states that were undone are lost."""
        self._states[self._index + 1:] = [data]
        self._index += 1

    def undo(self) -> None:
        """Go back to the previous state, if there is one."""
        self._index = max(self._index - 1, 0)

    def redo(self) -> None:
        """Go to the next state, if there is one."""
        self._index = min(self._index + 1, len(self._states) - 1)
