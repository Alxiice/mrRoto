"""Undo and redo of the changes made to the shapes."""


class History:
    """The successive states of the shapes, each one a RotoData.

    A state must never be modified: a change makes a new RotoData, with a copy of the shape that
    changes and the same other shapes. So each state only takes the memory of one shape.
    """

    def __init__(self, data):
        self._states = [data]
        self._index = 0

    @property
    def data(self):
        """Return the current state."""
        return self._states[self._index]

    @property
    def canUndo(self):
        return self._index > 0

    @property
    def canRedo(self):
        return self._index < len(self._states) - 1

    def add(self, data):
        """Add a state after the current one. The states that were undone are lost."""
        self._states[self._index + 1:] = [data]
        self._index += 1

    def undo(self):
        """Go back to the previous state, if there is one."""
        self._index = max(self._index - 1, 0)

    def redo(self):
        """Go to the next state, if there is one."""
        self._index = min(self._index + 1, len(self._states) - 1)
