"""The shapes being edited, and the changes that the user makes to them."""
# The stubs of PySide6 do not say that getCoords returns a tuple.
# pyright: reportGeneralTypeIssues=false
from collections.abc import Callable
from dataclasses import replace
from itertools import count
from typing import Any

import numpy as np
from PySide6.QtCore import Property, QObject, QPointF, QRectF, Signal, Slot

from rotoLib.curves import Curve, Key
from rotoLib.editor.display import outlineToSvg
from rotoLib.editor.history import History
from rotoLib.rasterizer import toPath
from rotoLib.shapes import RotoData, Shape, makeEllipse, makeRectangle, movePoints

# What draws each tool in a box. The result is an ordinary bezier shape.
BOX_TOOLS: dict[str, Callable[[float, float, float, float], np.ndarray]] = {
    "Rectangle": makeRectangle, "Ellipse": makeEllipse}


class ShapeEditor(QObject):
    """Gives the shapes to QML, with the selected one, and keeps each change in the history."""

    dataChanged = Signal()
    selectionChanged = Signal()

    def __init__(self, data: RotoData, frames: list[int]) -> None:
        super().__init__()
        self._history: History = History(data)
        self._sequenceRange: tuple[int, int] = (min(frames), max(frames))
        self._selected: int = -1  # No shape.

    @property
    def data(self) -> RotoData:
        """Return the RotoData to show and to save."""
        return self._history.data

    @Slot(int)
    def select(self, index: int) -> None:
        """Select a shape by its position in the list, or none with -1."""
        if index != self._selected:
            self._selected = index
            self.selectionChanged.emit()

    @Slot(QPointF, int)
    def selectAt(self, position: QPointF, frame: int) -> None:
        """Select the shape under a position of the image, or none. The last shape is on top."""
        under = self._findUnder(position, frame)
        self.select(under[-1] if under else -1)

    @Slot(QPointF, int, result=bool)
    def isSelectedUnder(self, position: QPointF, frame: int) -> bool:
        """Return True if the selected shape is under a position, even below other shapes."""
        return self._selected in self._findUnder(position, frame)

    @Slot(QPointF, int, result=str)
    def previewMove(self, offset: QPointF, frame: int) -> str:
        """Return the outline of the selected shape after a move, as an SVG path."""
        return outlineToSvg(self._getMovedShape(offset, frame).getOutlineAt(frame))

    @Slot(QPointF, int)
    def moveSelected(self, offset: QPointF, frame: int) -> None:
        """Move the selected shape at this frame, which sets a key."""
        self._replaceShape(self._selected, self._getMovedShape(offset, frame))

    @Slot(int)
    def toggleKey(self, frame: int) -> None:
        """Delete the key of the selected shape at this frame, or set one with its current outline.

        The only key of a shape stays.
        """
        if self._selected < 0:
            return
        shape = self.data.shapes[self._selected]
        if frame not in shape.path.keys:
            points = shape.path.getValueAt(frame)
            self._replaceShape(self._selected, shape.copyAndSetKey(frame, points))
        elif len(shape.path.keys) > 1:
            self._replaceShape(self._selected, shape.copyAndDeleteKey(frame))

    @Slot(int, str)
    def setInterpolation(self, frame: int, interpolation: str) -> None:
        """Choose how the selected shape passes through its key at this frame."""
        shape = self.data.shapes[self._selected]
        if shape.path.keys[frame].interpolation != interpolation:
            self._replaceShape(self._selected, shape.copyAndSetInterpolation(frame, interpolation))

    @Slot(str, QRectF, result=str)
    def previewShape(self, tool: str, box: QRectF) -> str:
        """Return the outline that a tool draws in a box, as an SVG path."""
        return outlineToSvg(BOX_TOOLS[tool](*box.getCoords()))

    @Slot(str, QRectF, int)
    def addShape(self, tool: str, box: QRectF, frame: int) -> None:
        """Add the shape that a tool draws in a box, with a key at this frame, and select it."""
        path = Curve({frame: Key(BOX_TOOLS[tool](*box.getCoords()))})
        self._selected = len(self.data.shapes)
        shapes = [*self.data.shapes, Shape(self._findName(tool), path)]
        self._change(replace(self.data, shapes=shapes))

    @Slot(bool)
    def setUseIncomingMask(self, used: bool) -> None:
        self._change(replace(self.data, useIncomingMask=used))

    @Slot(int, bool)
    def setEnabled(self, index: int, enabled: bool) -> None:
        self._changeShape(index, enabled=enabled)

    @Slot(str)
    def rename(self, name: str) -> None:
        """Rename the selected shape. An empty name is ignored."""
        if name.strip():
            self._changeShape(self._selected, name=name.strip())

    @Slot(str)
    def setOperation(self, operation: str) -> None:
        self._changeShape(self._selected, operation=operation)

    @Slot(bool)
    def setAllFrames(self, allFrames: bool) -> None:
        """Use the selected shape on all the frames, or on a range that the user can change."""
        self._changeShape(self._selected, range=None if allFrames else self._sequenceRange)

    @Slot(int)
    def setFirstFrame(self, frame: int) -> None:
        """Start the range of the selected shape at a frame."""
        self._changeShape(self._selected, range=(frame, max(frame, self._getSelectedRange()[1])))

    @Slot(int)
    def setLastFrame(self, frame: int) -> None:
        """End the range of the selected shape at a frame."""
        self._changeShape(self._selected, range=(min(frame, self._getSelectedRange()[0]), frame))

    @Slot()
    def deleteSelected(self) -> None:
        """Delete the selected shape."""
        if self._selected >= 0:
            shapes = list(self.data.shapes)
            del shapes[self._selected]
            self._selected = -1
            self._change(replace(self.data, shapes=shapes))

    @Slot()
    def undo(self) -> None:
        self._move(self._history.undo)

    @Slot()
    def redo(self) -> None:
        self._move(self._history.redo)

    def _findUnder(self, position: QPointF, frame: int) -> list[int]:
        """Return the indices of the shapes under a position of the image."""
        return [index for index, shape in enumerate(self.data.shapes)
                if shape.isActive(frame) and toPath(shape.getOutlineAt(frame)).contains(position)]

    def _getMovedShape(self, offset: QPointF, frame: int) -> Shape:
        """Return a copy of the selected shape, moved at this frame."""
        shape = self.data.shapes[self._selected]
        points = movePoints(shape.path.getValueAt(frame), *offset.toTuple())
        return shape.copyAndSetKey(frame, points)

    def _findName(self, tool: str) -> str:
        """Return the first name that is free: Rectangle 1, Rectangle 2..."""
        names = {shape.name for shape in self.data.shapes}
        return next(name for number in count(1) if (name := f"{tool} {number}") not in names)

    def _getSelectedRange(self) -> tuple[int, int]:
        """Return the range of the selected shape. All the frames is the range of the sequence."""
        if self._selected < 0:
            return self._sequenceRange
        return self.data.shapes[self._selected].range or self._sequenceRange

    def _changeShape(self, index: int, **settings: Any) -> None:
        """Replace a shape by a copy with other settings. Without a shape, do nothing."""
        if index < 0:
            return
        shape = self.data.shapes[index]
        if any(getattr(shape, name) != value for name, value in settings.items()):
            self._replaceShape(index, replace(shape, **settings))

    def _replaceShape(self, index: int, shape: Shape) -> None:
        """Put another shape at this position of the list."""
        shapes = list(self.data.shapes)
        shapes[index] = shape
        self._change(replace(self.data, shapes=shapes))

    def _change(self, data: RotoData) -> None:
        """Show new data, and add it to the history."""
        self._history.add(data)
        self._emitAll()

    def _move(self, move: Callable[[], None]) -> None:
        """Undo or redo, and select the shape that comes back or changes."""
        before = self.data.shapes
        move()
        after = self.data.shapes
        # The shapes that are the same in both states are the same objects.
        changed = [index for index, shape in enumerate(after)
                   if not any(shape is old for old in before)]
        if changed:
            self._selected = changed[0]
        elif len(after) < len(before):
            self._selected = -1
        self._emitAll()

    def _emitAll(self) -> None:
        self.dataChanged.emit()
        self.selectionChanged.emit()

    def _describeShapes(self) -> list[dict[str, Any]]:
        """Return what the list and the settings show, for each shape."""
        return [{"name": shape.name, "operation": shape.operation, "enabled": shape.enabled,
                 "allFrames": shape.range is None,
                 "firstFrame": (shape.range or self._sequenceRange)[0],
                 "lastFrame": (shape.range or self._sequenceRange)[1]}
                for shape in self.data.shapes]

    def _describeKeys(self) -> list[dict[str, Any]]:
        """Return the frame and the interpolation of the keys of the selected shape, in order."""
        if self._selected < 0:
            return []
        keys = self.data.shapes[self._selected].path.keys
        return [{"frame": frame, "interpolation": keys[frame].interpolation}
                for frame in sorted(keys)]

    items = Property(list, _describeShapes, notify=dataChanged)
    useIncomingMask = Property(bool, lambda self: self.data.useIncomingMask, notify=dataChanged)
    canUndo = Property(bool, lambda self: self._history.canUndo, notify=dataChanged)
    canRedo = Property(bool, lambda self: self._history.canRedo, notify=dataChanged)
    selected = Property(int, lambda self: self._selected, notify=selectionChanged)
    keys = Property(list, _describeKeys, notify=selectionChanged)
