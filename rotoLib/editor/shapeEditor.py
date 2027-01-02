"""The shapes being edited, and the changes that the user makes to them."""
# The stubs of PySide6 do not say that getCoords returns a tuple.
# pyright: reportGeneralTypeIssues=false
import re
from collections.abc import Callable, Sequence
from dataclasses import replace
from itertools import count
from math import atan2, cos, dist, hypot, pi, sin
from pathlib import Path
from typing import Any

import numpy as np
from PySide6.QtCore import Property, QObject, QPointF, QRectF, Signal, Slot

from rotoLib.curves import Curve, Key
from rotoLib.editor.curveView import describeCurves
from rotoLib.editor.display import outlineToSvg
from rotoLib.editor.history import History
from rotoLib.rasterizer import toPath
from rotoLib.shapes import (MIN_POINTS, POINT_SIZES, RotoData, Shape, averagePosition,
                            bsplineToBezier, findOnOutline, makeEllipse, makeRectangle,
                            moveControlPoint, movePoints)

# What draws each tool in a box. The result is an ordinary bezier shape.
BOX_TOOLS: dict[str, Callable[[float, float, float, float], np.ndarray]] = {
    "Rectangle": makeRectangle, "Ellipse": makeEllipse}

# The kind of the shape that each other tool draws, point by point.
POINT_TOOLS: dict[str, str] = {"Bezier": "bezier", "B-Spline": "bspline"}

# The curves of a shape are the average x (column 0) and y (column 1) of its points, then its
# feather, which has its own keys.
FEATHER_COLUMN = 2

# Length of the shortest handle of a key, in frames. Without length, it would have no slope. It is
# small enough for a handle to look vertical.
SHORTEST_HANDLE = 0.01


class ShapeEditor(QObject):
    """Gives the shapes to QML, with the selected one, and keeps each change in the history."""

    dataChanged = Signal()
    selectionChanged = Signal()
    drawingChanged = Signal()
    historyChanged = Signal()  # What undo and redo can do.
    toolNeeded = Signal(str)   # Undo and redo need this tool.

    def __init__(self, data: RotoData, frames: list[int], historyPath: Path | None = None) -> None:
        super().__init__()
        self._history: History = History(data, historyPath)
        self._sequenceRange: tuple[int, int] = (min(frames), max(frames))
        self._selected: int = -1  # No shape.
        self._selectedPoints: list[int] = []  # In the selected shape.
        self._drawn: list[list[float]] = []  # Points of the shape being drawn.
        self._drawingTool: str = "Bezier"  # What draws them, in POINT_TOOLS.

    @property
    def data(self) -> RotoData:
        """Return the RotoData to show and to save."""
        return self._history.data

    def copyDataAndSetValues(self, points: list[list[float]], feather: float) -> RotoData:
        """Return a copy of the data, where the selected shape has these values at all frames."""
        shapes = list(self.data.shapes)
        shapes[self._selected] = replace(shapes[self._selected],
                                         path=Curve({0: Key(np.array(points))}),
                                         feather=_makeFeather(0, feather))
        return replace(self.data, shapes=shapes)

    @Slot(int)
    def select(self, index: int) -> None:
        """Select a shape by its position in the list, or none with -1, without its points."""
        if index != self._selected or self._selectedPoints:
            self._setSelected(index)
            self._selectedPoints = []
            self.selectionChanged.emit()

    @Slot(list, bool)
    def selectPoints(self, indices: list[int], extend: bool) -> None:
        """Select only these points of the selected shape.

        To extend the selection, add them to the others, or remove them if they are all there.
        """
        points = set(indices)
        if extend:
            selected = set(self._selectedPoints)
            points = selected - points if points <= selected else selected | points
        self._selectedPoints = sorted(points)
        self.selectionChanged.emit()

    @Slot(QPointF, float, int, result=list)
    def findControlPoint(self, position: QPointF, radius: float, frame: int) -> list[int]:
        """Return the control point that the mouse can grab, or the point itself, or an empty list.

        It is the index of a point, then 0 for the point itself, or the column of a control point:
        2 for the incoming one, 4 for the outgoing one. Only selected points show theirs.
        """
        found: list[tuple[float, int, int]] = []  # Distance, column and index.
        for index, (x, y, *tangents) in enumerate(self.getPointsAt(frame)):
            offsets: dict[int, Sequence[float]] = {0: (0, 0)}
            if index in self._selectedPoints and tangents:
                offsets |= {2: tangents[:2], 4: tangents[2:]}
            for column, (alongX, alongY) in offsets.items():
                distance = dist(position.toTuple(), (x + alongX, y + alongY))
                if distance <= radius:
                    # At the same distance, the point goes before its control points.
                    found.append((distance, column, index))
        if not found:
            return []
        _, column, index = min(found)
        return [index, column]

    @Slot(QPointF, int)
    def selectAt(self, position: QPointF, frame: int) -> None:
        """Select the shape under a position of the image, or none. The last shape is on top."""
        under = self._findUnder(position, frame)
        self.select(under[-1] if under else -1)

    @Slot(QPointF, int, result=bool)
    def isSelectedUnder(self, position: QPointF, frame: int) -> bool:
        """Return True if the selected shape is under a position, even below other shapes."""
        return self._selected in self._findUnder(position, frame)

    @Slot(QPointF, float, int, result="QVariantMap")
    def findEdge(self, position: QPointF, radius: float, frame: int) -> dict[str, Any]:
        """Return the edge of the selected shape that passes near a position, or nothing.

        It has the indices of the points at its two ends, and its SVG path.
        """
        found = self._findOnSelectedOutline(position, radius, frame)
        if not found:
            return {}
        outline = self.data.shapes[self._selected].getOutlineAt(frame)
        ends = [found[0], (found[0] + 1) % len(outline)]
        return {"points": ends, "path": outlineToSvg(outline[ends], closed=False)}

    @Slot(list, QPointF, int, bool, result="QVariantMap")
    def previewMove(self, controlPoint: list[int], offset: QPointF, frame: int,
                    alone: bool) -> dict[str, Any]:
        """Return the selected shape after a move. See _describeShapeAt."""
        return _describeShapeAt(self._getMovedShape(controlPoint, offset, frame, alone), frame)

    @Slot(list, QPointF, int, bool)
    def move(self, controlPoint: list[int], offset: QPointF, frame: int, alone: bool) -> None:
        """Move the selected shape at this frame, which sets a key.

        With a result of findControlPoint, only move the selected points, or one control point. It
        can move alone, without the opposite one.
        """
        if not controlPoint:
            moved = "move"
        else:
            moved = "move points" if controlPoint[1] == 0 else "curve a point"
        self._replaceShape(self._selected, self._getMovedShape(controlPoint, offset, frame, alone),
                           f"{moved} at {frame}")

    @Slot(QPointF, float, int)
    def addPointAt(self, position: QPointF, radius: float, frame: int) -> None:
        """Add a point to the selected shape, where its outline passes near a position."""
        found = self._findOnSelectedOutline(position, radius, frame)
        if found:
            index, along = found
            shape = self.data.shapes[self._selected]
            self._selectedPoints = [index + 1]
            self._replaceShape(self._selected, shape.copyAndAddPoint(index, along), "add a point")

    @Slot(int, result="QVariantMap")
    def describePoints(self, frame: int) -> dict[str, bool]:
        """Return whether some of the selected points are corners, and whether some are smooth."""
        return {"hasCorners": self._findPoints(frame, smooth=False) != [],
                "hasSmooth": self._findPoints(frame, smooth=True) != []}

    @Slot(int)
    def addControlPoints(self, frame: int) -> None:
        """Turn the selected points that are corners into smooth points."""
        corners = self._findPoints(frame, smooth=False)
        shape = self.data.shapes[self._selected]
        self._replaceShape(self._selected, shape.copyAndAddControlPoints(corners),
                           "add control points")

    @Slot()
    def removeControlPoints(self) -> None:
        """Turn the selected points into corners."""
        shape = self.data.shapes[self._selected]
        self._replaceShape(self._selected, shape.copyAndRemoveControlPoints(self._selectedPoints),
                           "remove control points")

    @Slot(float, int, result="QVariantMap")
    def previewFeather(self, feather: float, frame: int) -> dict[str, Any]:
        """Return the selected shape after setFeather. See _describeShapeAt."""
        return _describeShapeAt(self._getShapeWithFeather(feather, frame), frame)

    @Slot(float, int)
    def setFeather(self, feather: float, frame: int) -> None:
        """Change the feather of the selected shape at this frame, which sets a key."""
        if feather != self.getFeatherAt(frame):
            self._replaceShape(self._selected, self._getShapeWithFeather(feather, frame),
                               f"feather {feather:g} at {frame}")

    @Slot(int)
    @Slot(int, int)
    def toggleKey(self, frame: int, column: int = 0) -> None:
        """Delete the key of the selected shape at this frame, or set one with its current values.

        It is a key of the feather for its column, and otherwise one of the outline. The only key
        of a curve stays.
        """
        if self._selected < 0:
            return
        shape = self.data.shapes[self._selected]
        track, prefix = _getTrack(column)
        curve: Curve = getattr(shape, track)
        if frame not in curve.keys:
            self._replaceShape(self._selected,
                               shape.copyAndSetKey(frame, curve.getValueAt(frame), track),
                               f"set a {prefix}key at {frame}")
        elif len(curve.keys) > 1:
            self._replaceShape(self._selected, shape.copyAndDeleteKey(frame, track),
                               f"delete the {prefix}key at {frame}")

    @Slot(int, int, int, float, int, result="QVariantMap")
    def previewKeyMove(self, key: int, newKey: int, column: int, offset: float,
                       frame: int) -> dict[str, Any]:
        """Return the frame of the key after moveKey, and the shape at the current frame."""
        newKey = self._fitKeyFrame(key, newKey, column)
        shape = self._getShapeWithMovedKey(key, newKey, column, offset)
        return {"key": newKey} | self._describePreview(shape, frame)

    @Slot(int, int, int, float, result=int)
    def moveKey(self, key: int, newKey: int, column: int, offset: float) -> int:
        """Move a key of the selected shape, given by its frame, to the closest frame it can go to.

        Also add the offset to the x (column 0) or the y (column 1) of the selected points, or of
        the whole shape, or to the feather (column 2). Return the new frame of the key.
        """
        newKey = self._fitKeyFrame(key, newKey, column)
        _, prefix = _getTrack(column)
        self._replaceShape(self._selected,
                           self._getShapeWithMovedKey(key, newKey, column, offset),
                           f"change the {prefix}key at {key}" if newKey == key
                           else f"move the {prefix}key at {key} to {newKey}")
        return newKey

    @Slot(int, bool, int, QPointF, bool, bool, float, int, result="QVariantMap")
    def previewHandleMove(self, key: int, isOut: bool, column: int, offset: QPointF, alone: bool,
                          snap: bool, ratio: float, frame: int) -> dict[str, Any]:
        """Return the shape at the current frame after moveHandle."""
        shape = self._getShapeWithMovedHandle(key, isOut, column, offset, alone, snap, ratio)
        return self._describePreview(shape, frame)

    @Slot(int, bool, int, QPointF, bool, bool, float)
    def moveHandle(self, key: int, isOut: bool, column: int, offset: QPointF, alone: bool,
                   snap: bool, ratio: float) -> None:
        """Move the end of a handle of a bezier key, by a distance in frames and in values.

        The handle is the one of the average x (column 0) or y (column 1) of the selected points,
        or of the whole shape, or the one of the feather (column 2). Each of these points gets the
        same change of slope. The opposite handle turns too if they are aligned, unless the handle
        must move alone. With snap, the angle on the screen is a multiple of 45 degrees. The ratio
        is the height of one value on the screen, divided by the width of one frame.
        """
        shape = self._getShapeWithMovedHandle(key, isOut, column, offset, alone, snap, ratio)
        _, prefix = _getTrack(column)
        self._replaceShape(self._selected, shape, f"move a {prefix}handle at {key}")

    @Slot(int, str)
    @Slot(int, str, int)
    def setInterpolation(self, frame: int, interpolation: str, column: int = 0) -> None:
        """Choose how the selected shape passes through its key at this frame. See toggleKey."""
        shape = self.data.shapes[self._selected]
        track, prefix = _getTrack(column)
        if getattr(shape, track).keys[frame].interpolation != interpolation:
            self._replaceShape(self._selected,
                               shape.copyAndSetInterpolation(frame, interpolation, track),
                               f"{interpolation} {prefix}key at {frame}")

    @Slot(str, QRectF, result=str)
    def previewShape(self, tool: str, box: QRectF) -> str:
        """Return the outline that a tool draws in a box, as an SVG path."""
        return outlineToSvg(BOX_TOOLS[tool](*box.getCoords()))

    @Slot(str, QRectF, int)
    def addShape(self, tool: str, box: QRectF, frame: int) -> None:
        """Add the shape that a tool draws in a box, with a key at this frame, and select it."""
        self._addShape(tool, BOX_TOOLS[tool](*box.getCoords()), frame)

    @Slot(QPointF, float, result=bool)
    def isOnFirstPoint(self, position: QPointF, radius: float) -> bool:
        """Return True if a position is on the first point of the shape being drawn.

        The only point of a shape does not count, as it can still be curved.
        """
        return len(self._drawn) > 1 and dist(position.toTuple(), self._drawn[0][:2]) <= radius

    @Slot(QPointF, float)
    @Slot(QPointF, float, str)
    def drawPoint(self, position: QPointF, radius: float, tool: str = "Bezier") -> None:
        """Add a point to the shape that a tool draws. On a bezier shape, it is a corner.

        Nothing is added on the last point, so that it can still be curved.
        """
        if not self._drawn:
            self.select(-1)
            self._drawingTool = tool
        if not self._drawn or dist(position.toTuple(), self._drawn[-1][:2]) > radius:
            tangents = [0] * (POINT_SIZES[POINT_TOOLS[tool]] - 2)
            self._setDrawn([*self._drawn, [*position.toTuple(), *tangents]])

    @Slot(QPointF)
    def curveDrawnPoint(self, tangent: QPointF) -> None:
        """Turn the last point of the bezier shape being drawn into a smooth one."""
        x, y = tangent.toTuple()
        self._setDrawn([*self._drawn[:-1], [*self._drawn[-1][:2], -x, -y, x, y]])

    @Slot(int, result=bool)
    def closeDrawing(self, frame: int) -> bool:
        """Add the shape being drawn, with a key at this frame. Return False if it is too small."""
        if len(self._drawn) < MIN_POINTS:
            return False
        points = np.array(self._drawn)
        self._setDrawn([])
        self._addShape(self._drawingTool, points, frame)
        return True

    @Slot()
    def cancelDrawing(self) -> None:
        self._setDrawn([])

    @Slot(bool)
    def setUseIncomingMask(self, used: bool) -> None:
        self._change(replace(self.data, useIncomingMask=used),
                     f"Incoming mask: turn {'on' if used else 'off'}")

    @Slot(int, bool)
    def setEnabled(self, index: int, enabled: bool) -> None:
        self._changeShape(index, f"turn {'on' if enabled else 'off'}", enabled=enabled)

    @Slot(str)
    def rename(self, name: str) -> None:
        """Rename the selected shape. An empty name is ignored."""
        if name.strip():
            self._changeShape(self._selected, f"rename to {name.strip()}", name=name.strip())

    @Slot(str)
    def setOperation(self, operation: str) -> None:
        self._changeShape(self._selected, f"set to {operation}", operation=operation)

    @Slot(bool)
    def setAllFrames(self, allFrames: bool) -> None:
        """Use the selected shape on all the frames, or on a range that the user can change."""
        if allFrames:
            self._changeShape(self._selected, "all frames", range=None)
        else:
            self._setRange(*self._sequenceRange)

    @Slot(int)
    def setFirstFrame(self, frame: int) -> None:
        """Start the range of the selected shape at a frame."""
        self._setRange(frame, max(frame, self._getSelectedRange()[1]))

    @Slot(int)
    def setLastFrame(self, frame: int) -> None:
        """End the range of the selected shape at a frame."""
        self._setRange(min(frame, self._getSelectedRange()[0]), frame)

    @Slot(int, int)
    def moveInList(self, index: int, newIndex: int) -> None:
        """Move a shape to another position of the list, and select it."""
        if newIndex == index:
            return
        shapes = list(self.data.shapes)
        shape = shapes.pop(index)
        shapes.insert(newIndex, shape)
        self._setSelected(newIndex)
        self._change(replace(self.data, shapes=shapes),
                     f"{shape.name}: move {'up' if newIndex > index else 'down'} in the list")

    @Slot()
    def duplicateSelected(self) -> None:
        """Copy the selected shape just above it, and select the copy."""
        if self._selected < 0:
            return
        shape = self.data.shapes[self._selected]
        baseName = re.sub(r" \d+$", "", shape.name)  # Rectangle 1 gives Rectangle 2.
        shapes = list(self.data.shapes)
        self._setSelected(self._selected + 1)
        shapes.insert(self._selected, replace(shape, name=self._findName(baseName)))
        self._change(replace(self.data, shapes=shapes), f"{shape.name}: duplicate")

    @Slot()
    def deleteSelected(self) -> None:
        """Delete the selected points, or the whole shape if too few remain or none is selected."""
        if self._selected < 0:
            return
        shape = self.data.shapes[self._selected]
        points, self._selectedPoints = self._selectedPoints, []
        if points and shape.pointCount - len(points) >= MIN_POINTS:
            self._replaceShape(self._selected, shape.copyAndDeletePoints(points), "delete points")
        else:
            shapes = list(self.data.shapes)
            del shapes[self._selected]
            self._setSelected(-1)
            self._change(replace(self.data, shapes=shapes), f"{shape.name}: delete")

    @Slot()
    def undo(self) -> None:
        """Undo the last change, or the last point of the shape being drawn.

        If this change closed a shape drawn point by point, it is open again, with all its points.
        """
        if self._drawn:
            self._setDrawn(self._drawn[:-1])
            return
        tool, points = self._getClosedDrawing(self._history.index)
        self._moveInHistory(self._history.undo)
        if points:
            self.toolNeeded.emit(tool)  # First, as a change of tool cancels the drawing.
            self._drawingTool = tool
            self._setDrawn(points)

    @Slot()
    def redo(self) -> None:
        """Redo the last change that was undone. This closes again a shape that undo reopened."""
        if self._drawn:
            self._setDrawn([])
            self.toolNeeded.emit("Select")
        self._moveInHistory(self._history.redo)

    @Slot(int)
    def goToChange(self, index: int) -> None:
        """Go to the shapes as they were just after a change of the history."""
        self._setDrawn([])
        self._selectedPoints = []  # A jump can replace the selected shape by another one.
        self._moveInHistory(lambda: self._history.goTo(index))

    def _setDrawn(self, points: list[list[float]]) -> None:
        """Change the points of the shape being drawn. Without points, nothing is drawn."""
        self._drawn = points
        self.drawingChanged.emit()
        self.historyChanged.emit()

    def _getClosedDrawing(self, index: int) -> tuple[str, list[list[float]]]:
        """Return the tool and the points of the drawing closed by a change of the history.

        They are empty if the change is another one.
        """
        state = self._history.getState(index)
        # The history on the disk only has names. No other change can have this one.
        found = re.fullmatch(rf"({'|'.join(POINT_TOOLS)}) \d+: draw", state.name)
        if not found:
            return "", []
        key, = state.data.shapes[-1].path.keys.values()
        return found[1], key.values.tolist()

    def _canRedo(self) -> bool:
        """Return True if there is a change to redo, and no drawing that redo would lose."""
        return self._history.canRedo and (
            not self._drawn or self._drawn == self._getClosedDrawing(self._history.index + 1)[1])

    def _addShape(self, tool: str, points: np.ndarray, frame: int) -> None:
        """Add a shape with a key at this frame, and select it."""
        self._setSelected(len(self.data.shapes))
        shape = Shape(self._findName(tool), Curve({frame: Key(points)}),
                      kind=POINT_TOOLS.get(tool, "bezier"))
        self._change(replace(self.data, shapes=[*self.data.shapes, shape]), f"{shape.name}: draw")

    def getPointsAt(self, frame: int) -> list[list[float]]:
        """Return the points of the selected shape at a frame, if it changes the mask there."""
        if self._selected < 0:
            return []
        shape = self.data.shapes[self._selected]
        return shape.path.getValueAt(frame).tolist() if shape.isActive(frame) else []

    def getFeatherAt(self, frame: int) -> float:
        """Return the feather of the selected shape at a frame, or 0 without a shape."""
        return self.data.shapes[self._selected].getFeatherAt(frame) if self._selected >= 0 else 0

    @Slot(float, result=list)
    def getCurveValuesAt(self, frame: float) -> list[float]:
        """Return the value of each curve of the selected shape at a frame."""
        if self._selected < 0:
            return []
        return self._getCurveValuesOf(self.data.shapes[self._selected], frame)

    def _getCurveValuesOf(self, shape: Shape, frame: float) -> list[float]:
        """Return the average x and y of the selected points of a shape, and its feather.

        Like in the graph, the feather can be below 0 between two keys.
        """
        points = shape.path.getValueAt(frame)
        return [*averagePosition(points, self._selectedPoints).tolist(),
                shape.feather.getValueAt(frame).item()]

    def _findPoints(self, frame: int, smooth: bool) -> list[int]:
        """Return the selected points of a bezier shape that are smooth, or those that are corners.

        The points of a B-spline have no tangents, so they are neither.
        """
        points = self.getPointsAt(frame)
        return [index for index in self._selectedPoints
                if (tangents := points[index][2:]) and any(tangents) == smooth]

    def _setSelected(self, index: int) -> None:
        """Change the selected shape. The selected points stay only if it is the same shape."""
        if index != self._selected:
            self._selected = index
            self._selectedPoints = []

    def _findUnder(self, position: QPointF, frame: int) -> list[int]:
        """Return the indices of the shapes under a position of the image."""
        return [index for index, shape in enumerate(self.data.shapes)
                if shape.isActive(frame) and toPath(shape.getOutlineAt(frame)).contains(position)]

    def _findOnSelectedOutline(self, position: QPointF, radius: float,
                               frame: int) -> tuple[int, float] | None:
        """Return where the outline of the selected shape passes near a position, or None.

        It is the index of the point before, and the position from there (0) to the next one (1).
        """
        if not self.getPointsAt(frame):
            return None
        outline = self.data.shapes[self._selected].getOutlineAt(frame)
        index, along, distance = findOnOutline(outline, *position.toTuple())
        return (index, along) if distance <= radius else None

    def _getMovedShape(self, controlPoint: list[int], offset: QPointF, frame: int,
                       alone: bool) -> Shape:
        """Return a copy of the selected shape, moved like in the method "move"."""
        shape = self.data.shapes[self._selected]
        points = shape.path.getValueAt(frame)
        if not controlPoint:
            points = movePoints(points, *offset.toTuple())
        elif controlPoint[1] == 0:
            points = movePoints(points, *offset.toTuple(), self._selectedPoints)
        else:
            index, column = controlPoint
            points = moveControlPoint(points, index, column, *offset.toTuple(), alone)
        return shape.copyAndSetKey(frame, points)

    def _getShapeWithFeather(self, feather: float, frame: int) -> Shape:
        """Return a copy of the selected shape, with another feather at this frame."""
        shape = self.data.shapes[self._selected]
        if len(shape.feather.keys) == 1 and not shape.getFeatherAt(frame):
            # The first feather is the same on all the frames, and does not grow from 0.
            return replace(shape, feather=_makeFeather(frame, feather))
        return shape.copyAndSetKey(frame, np.array([[feather]]), "feather")

    def _fitKeyFrame(self, key: int, frame: int, column: int) -> int:
        """Return the closest frame where a key can go, between its neighbours and in the sequence.

        A key that is already outside the sequence can stay there.
        """
        first, last = self._sequenceRange
        track, _ = _getTrack(column)
        others = getattr(self.data.shapes[self._selected], track).keys
        lowest = max([min(first, key), *(other + 1 for other in others if other < key)])
        highest = min([max(last, key), *(other - 1 for other in others if other > key)])
        return max(lowest, min(frame, highest))

    def _getShapeWithMovedKey(self, key: int, newKey: int, column: int, offset: float) -> Shape:
        """Return a copy of the selected shape, with a key moved like in the method moveKey."""
        shape = self.data.shapes[self._selected]
        track, _ = _getTrack(column)
        values = self._moveValues(getattr(shape, track).keys[key].values, column, offset)
        if column == FEATHER_COLUMN:
            values = np.maximum(values, 0)
        return shape.copyAndMoveKey(key, newKey, values, track)

    def _moveValues(self, values: np.ndarray, column: int, offset: float) -> np.ndarray:
        """Return the values of a key after its curve has moved up or down by an offset."""
        if column == FEATHER_COLUMN:
            return values + offset
        x, y = (offset, 0) if column == 0 else (0, offset)
        return movePoints(values, x, y, self._selectedPoints or slice(None))

    def _getShapeWithMovedHandle(self, key: int, isOut: bool, column: int, offset: QPointF,
                                 alone: bool, snap: bool, ratio: float) -> Shape:
        """Return a copy of the selected shape, with a handle moved like in moveHandle."""
        shape = self.data.shapes[self._selected]
        track, _ = _getTrack(column)
        keys: dict[int, Key] = getattr(shape, track).keys
        isFeather = column == FEATHER_COLUMN
        curve = shape.feather if isFeather else shape.getAverageCurve(self._selectedPoints)
        slopeIndex = 0 if isFeather else column
        handles = curve.getHandles(key)
        moved, opposite = handles[isOut], handles[not isOut]
        assert moved is not None  # The curves only show the handles that exist.
        # The length goes away from the key, and stops at the next one.
        side = 1 if isOut else -1
        gap = min(abs(other - key) for other in keys if (other - key) * side > 0)
        slope = float(moved.slopes.flat[slopeIndex])  # QML cannot read the numbers of NumPy.
        x, y = side * offset.x(), side * offset.y()
        if snap:
            endX, endY = _snapHandle(moved.length + x, moved.length * slope + y, gap, ratio)
            x, y = endX - moved.length, endY - moved.length * slope
        length = min(max(moved.length + x, SHORTEST_HANDLE), gap)
        # Exactly 0 when the end does not move.
        change = y / length + slope * (moved.length / length - 1)

        oppositeLength = None
        # The slopes are saved with four decimals.
        if (opposite and not alone
                and np.isclose(slope, opposite.slopes.flat[slopeIndex], atol=0.001)):
            stored = keys[key].handleIn if isOut else keys[key].handleOut
            # It keeps its size on the screen. With the same length, a steep one would be huge.
            scale = hypot(1, slope * ratio) / hypot(1, (slope + change) * ratio)
            oppositeLength = max((stored or opposite).length * scale, SHORTEST_HANDLE)
        changes = self._moveValues(np.zeros_like(keys[key].values), column, change)
        return shape.copyAndMoveHandle(key, isOut, length, changes, oppositeLength, track)

    def _describePreview(self, shape: Shape, frame: int) -> dict[str, Any]:
        """Return what a change of the curves shows before it is done, at the current frame.

        It is the shape, as in _describeShapeAt, then the values of its curves, and the curves.
        """
        return _describeShapeAt(shape, frame) | {"values": self._getCurveValuesOf(shape, frame),
                                                 "curves": self._describeCurvesOf(shape)}

    def _findName(self, baseName: str) -> str:
        """Return the first name that is free: Rectangle 1, Rectangle 2..."""
        names = {shape.name for shape in self.data.shapes}
        return next(name for number in count(1) if (name := f"{baseName} {number}") not in names)

    def _getSelectedRange(self) -> tuple[int, int]:
        """Return the range of the selected shape. All the frames is the range of the sequence."""
        if self._selected < 0:
            return self._sequenceRange
        return self.data.shapes[self._selected].range or self._sequenceRange

    def _setRange(self, first: int, last: int) -> None:
        """Use the selected shape from a frame to another one."""
        self._changeShape(self._selected, f"frames {first} to {last}", range=(first, last))

    def _changeShape(self, index: int, action: str, **settings: Any) -> None:
        """Replace a shape by a copy with other settings. Without a shape, do nothing."""
        if index < 0:
            return
        self._replaceShape(index, replace(self.data.shapes[index], **settings), action)

    def _replaceShape(self, index: int, shape: Shape, action: str) -> None:
        """Put another shape at this position of the list. The action is for the history.

        Do nothing if the shape is the same, like after a drag that is already at its limit.
        """
        shapes = list(self.data.shapes)
        if shape == shapes[index]:
            return
        name = f"{shapes[index].name}: {action}"
        shapes[index] = shape
        self._change(replace(self.data, shapes=shapes), name)

    def _change(self, data: RotoData, name: str) -> None:
        """Show new data, and add it to the history with the name of the change."""
        self._history.add(data, name)
        self._emitAll()

    def _moveInHistory(self, move: Callable[[], None]) -> None:
        """Undo or redo, and select the shape that comes back or changes."""
        before = self.data.shapes
        move()
        after = self.data.shapes
        if [shape.pointCount for shape in before] != [shape.pointCount for shape in after]:
            self._selectedPoints = []  # Their indices may now be those of other points.
        # The shapes that are the same in both states are the same objects.
        changed = [index for index, shape in enumerate(after)
                   if not any(shape is old for old in before)]
        if changed:
            self._setSelected(changed[0])
        elif len(after) < len(before):
            self._setSelected(-1)
        elif self._selected >= 0:  # The order may change, but not the selected shape.
            selected = before[self._selected]
            self._setSelected([shape is selected for shape in after].index(True))
        self._emitAll()

    def _emitAll(self) -> None:
        self.dataChanged.emit()
        self.selectionChanged.emit()
        self.historyChanged.emit()

    def _describeDrawing(self) -> dict[str, Any]:
        """Return the shape being drawn and whether it has enough points to close, or nothing."""
        if not self._drawn:
            return {}
        points, canClose = np.array(self._drawn), len(self._drawn) >= MIN_POINTS
        if self._drawingTool == "Bezier":
            path = outlineToSvg(points, closed=False)
        else:  # Its curve is the one of the closed shape, as it has no ends.
            path = outlineToSvg(bsplineToBezier(points)) if canClose else ""
        return {"path": path, "points": self._drawn, "canClose": canClose}

    def _describeShapes(self) -> list[dict[str, Any]]:
        """Return what the list and the settings show, for each shape."""
        return [{"name": shape.name, "operation": shape.operation, "enabled": shape.enabled,
                 "allFrames": shape.range is None,
                 "firstFrame": (shape.range or self._sequenceRange)[0],
                 "lastFrame": (shape.range or self._sequenceRange)[1]}
                for shape in self.data.shapes]

    def _describeKeys(self, track: str) -> list[dict[str, Any]]:
        """Return the frame and the interpolation of the keys of the selected shape, in order."""
        if self._selected < 0:
            return []
        keys = getattr(self.data.shapes[self._selected], track).keys
        return [{"frame": frame, "interpolation": keys[frame].interpolation}
                for frame in sorted(keys)]

    def _describeCurves(self) -> list[dict[str, Any]]:
        """Return the curves of the selected shape. See _describeCurvesOf."""
        if self._selected < 0:
            return []
        return self._describeCurvesOf(self.data.shapes[self._selected])

    def _describeCurvesOf(self, shape: Shape) -> list[dict[str, Any]]:
        """Return the curves of the average x and y of the selected points, then of the feather.

        See describeCurves.
        """
        return [line for curve in (shape.getAverageCurve(self._selectedPoints), shape.feather)
                for line in describeCurves(curve, *self._sequenceRange)]

    items = Property(list, _describeShapes, notify=dataChanged)
    useIncomingMask = Property(bool, lambda self: self.data.useIncomingMask, notify=dataChanged)
    canUndo = Property(bool, lambda self: bool(self._drawn) or self._history.canUndo,
                       notify=historyChanged)
    canRedo = Property(bool, _canRedo, notify=historyChanged)
    historyNames = Property(list, lambda self: self._history.names, notify=historyChanged)
    historyIndex = Property(int, lambda self: self._history.index, notify=historyChanged)
    historyProblem = Property(str, lambda self: self._history.problem, notify=historyChanged)
    selected = Property(int, lambda self: self._selected, notify=selectionChanged)
    selectedPoints = Property(list, lambda self: self._selectedPoints, notify=selectionChanged)
    drawing = Property("QVariantMap",  # pyright: ignore[reportArgumentType]
                       _describeDrawing, notify=drawingChanged)
    keys = Property(list, lambda self: self._describeKeys("path"), notify=selectionChanged)
    featherKeys = Property(list, lambda self: self._describeKeys("feather"),
                           notify=selectionChanged)
    curves = Property(list, _describeCurves, notify=selectionChanged)


def _getTrack(column: int) -> tuple[str, str]:
    """Return the track of a shape that has the keys of a curve, and what the history calls it."""
    return ("feather", "feather ") if column == FEATHER_COLUMN else ("path", "")


def _makeFeather(frame: int, feather: float) -> Curve:
    """Return the curve of a feather that is the same on all the frames, with its only key."""
    return Curve({frame: Key(np.array([[feather]]))})


def _describeShapeAt(shape: Shape, frame: int) -> dict[str, Any]:
    """Return the outline of a shape at a frame, its points, and its feather.

    The outline and the points are empty if the shape does not change the mask there.
    """
    isActive = shape.isActive(frame)
    return {"path": outlineToSvg(shape.getOutlineAt(frame)) if isActive else "",
            "points": shape.path.getValueAt(frame).tolist() if isActive else [],
            "feather": shape.getFeatherAt(frame)}


def _snapHandle(x: float, y: float, gap: float, ratio: float) -> tuple[float, float]:
    """Return the end of a handle, turned to the closest multiple of 45 degrees on the screen.

    The end is relative to the key: x in frames, away from the key and up to the gap, and y in
    values. The ratio is the one of moveHandle.
    """
    x, y = max(x, 0), y * ratio
    angle = round(atan2(y, x) / (pi / 4)) * pi / 4
    size = min(x * cos(angle) + y * sin(angle), gap / cos(angle))
    return size * cos(angle), size * sin(angle) / ratio
