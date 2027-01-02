pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Shapes

/**
 * Curves of the selected shape, below the numbers of the frames. The values fit the height.
 * Drag a key to change its frame and its value, or the handles of the selected key if it is a
 * bezier one. Double-click a curve to add a key.
 */

FrameRuler {
    id: root

    required property var shapes
    /// Whether each curve is visible.
    required property var visibleCurves

    /// X and Y share their keys, and the feather has its own. The active ones are those that the
    /// user clicked last, or the only ones that are visible.
    readonly property bool featherActive: visibleCurves[2]
        && (featherClicked || !visibleCurves[0] && !visibleCurves[1])
    property bool featherClicked: false
    /// Column of an active curve, for the methods of shapes.
    readonly property int activeColumn: featherActive ? 2 : 0
    readonly property var keys: featherActive ? shapes.featherKeys : shapes.keys
    onFeatherActiveChanged: selectedFrame = null
    /// Active key that the user has clicked, or null.
    readonly property var selectedKey: keys.find(key => key.frame === selectedFrame) ?? null
    property var selectedFrame: null
    /// Handles of the selected key, if it is a bezier one: its curve, whether the handle is the
    /// outgoing one, its key and its end. A key without a neighbour has no handle on this side.
    /// They are hidden with their key.
    readonly property var handles: {
        if (selectedKey?.interpolation !== "bezier" || !view.contains(selectedFrame))
            return []
        const index = keys.findIndex(key => key.frame === selectedFrame)
        const found = []
        curves.forEach((curve, column) => {
            if (!visibleCurves[column] || !isActive(column))
                return
            const incoming = curve.handles[index - 1]?.[1]
            const outgoing = curve.handles[index]?.[0]
            if (incoming)
                found.push({ column: column, isOut: false, key: curve.keys[index], end: incoming })
            if (outgoing)
                found.push({ column: column, isOut: true, key: curve.keys[index], end: outgoing })
        })
        return found
    }
    /// The shape while a key or a handle is dragged, or null. See previewKeyMove.
    readonly property var preview: mouseArea.preview
    readonly property bool grabbing: mouseArea.grabbed !== null  // A key or a handle.

    /// What the graph shows. See describeCurves.
    readonly property var curves: preview?.curves ?? savedCurves
    /// The same without the current drag. Reading it from shapes computes all the curves again.
    readonly property var savedCurves: shapes.curves
    /// The curves that fit the height. The scale does not change during a drag.
    readonly property var shownCurves: savedCurves.filter((_, index) => visibleCurves[index])
    readonly property real lowest: Math.min(...shownCurves.map(curve => curve.lowest))
    readonly property real highest: Math.max(...shownCurves.map(curve => curve.highest))
    /// Empty part above and below the curves. A curve that does not move stays in the middle.
    readonly property real padding: Math.max((highest - lowest) * 0.15, 4)
    readonly property real topValue: highest + padding
    readonly property real bottomValue: lowest - padding
    readonly property real valueHeight: plot.height / (topValue - bottomValue)

    leftMargin: 46

    /// Another shape may have a key at the same frame.
    readonly property int selectedShape: shapes.selected
    onSelectedShapeChanged: selectedFrame = null

    /// Return the position of a value in the graph.
    function toY(value) {
        return (topValue - value) * valueHeight
    }

    /// Return true if the active keys are those of this curve.
    function isActive(column) {
        return (column === 2) === featherActive
    }

    /// Add a key to a curve at this frame, if there is none, and select it.
    function addKey(frame, column) {
        featherClicked = column === 2
        if (!keys.some(key => key.frame === frame))
            shapes.toggleKey(frame, column)
        selectedFrame = frame
    }

    /// Return the closest visible key or handle under the mouse, or null. It is the frame of the
    /// key and its curve, with isOut for a handle.
    function findKey(x, y) {
        let found = null
        let smallest = 8

        /// Keep the closest one. When two are at the same place, the last one is on top.
        function check(place, result) {
            const distance = Math.hypot(toX(place[0]) - x, toY(place[1]) - y)
            if (distance <= smallest) {
                smallest = distance
                found = result
            }
        }

        curves.forEach((curve, column) => {
            for (const key of visibleCurves[column] ? curve.keys : []) {
                if (view.contains(key[0]))
                    check(key, { frame: key[0], column: column })
            }
        })
        for (const handle of handles)
            check(handle.end, { frame: selectedFrame, column: handle.column, isOut: handle.isOut })
        return found
    }

    /// Return the first visible curve that passes near this position, or -1.
    function findCurve(x, y) {
        // Where a curve is steep, it can be far above the mouse, but close beside it.
        const values = [-6, -3, 0, 3, 6].map(offset =>
            shapes.getCurveValuesAt(toFrame(x + offset)))
        return visibleCurves.findIndex((visible, column) => {
            const heights = values.map(value => toY(value[column]))
            return visible && y >= Math.min(...heights) - 8 && y <= Math.max(...heights) + 8
        })
    }

    Rectangle {
        anchors.fill: parent
        anchors.topMargin: root.rulerHeight
        color: palette.base

        MouseArea {
            id: mouseArea

            /// Key or handle under the mouse when the button went down, or null. See findKey.
            property var grabbed: null
            property bool alone: false  // True to move a handle without the opposite one.
            property bool snap: false  // True to turn a handle by steps of 45 degrees.
            /// True when the mouse has moved far enough from there.
            property bool dragging: false
            property point start
            /// Distance from there, in frames and in values. It is not a binding, as a change of
            /// the shape, like an undo, also changes the scale. The key may then no longer exist.
            property point offset
            readonly property var preview: {
                if (!dragging)
                    return null
                const { frame, column, isOut } = grabbed
                if (isOut !== undefined)
                    return root.shapes.previewHandleMove(frame, isOut, column, offset, alone, snap,
                                                         root.valueHeight / root.frameWidth,
                                                         root.view.frame)
                return root.shapes.previewKeyMove(frame, frame + Math.round(offset.x), column,
                                                  offset.y, root.view.frame)
            }

            anchors.fill: parent
            onPressed: mouse => {
                forceActiveFocus()  // Takes the keyboard back from the text boxes.
                start = Qt.point(mouse.x, mouse.y)
                grabbed = root.findKey(mouse.x, mouse.y)
                const column = grabbed?.column ?? root.findCurve(mouse.x, mouse.y)
                if (column >= 0)
                    root.featherClicked = column === 2
                root.selectedFrame = grabbed?.frame ?? null
            }
            onPositionChanged: mouse => {
                offset = Qt.point((mouse.x - start.x) / root.frameWidth,
                                  (start.y - mouse.y) / root.valueHeight)
                alone = mouse.modifiers & Qt.AltModifier
                snap = mouse.modifiers & Qt.ShiftModifier
                // A click that shakes a little must not move the key.
                if (grabbed && Math.hypot(mouse.x - start.x, mouse.y - start.y) >= 3)
                    dragging = true
            }
            onReleased: {
                if (dragging)
                    moveGrabbed()
                cancel()
            }
            onCanceled: cancel()
            onDoubleClicked: mouse => {
                const frame = Math.round(root.toFrame(mouse.x))
                const column = root.findCurve(mouse.x, mouse.y)
                if (!grabbed && root.view.contains(frame) && column >= 0)
                    root.addKey(frame, column)
            }

            /// Apply the current drag to the shape.
            function moveGrabbed() {
                const { frame, column, isOut } = grabbed
                if (isOut !== undefined)
                    root.shapes.moveHandle(frame, isOut, column, offset, alone, snap,
                                           root.valueHeight / root.frameWidth)
                else
                    root.selectedFrame = root.shapes.moveKey(
                        frame, frame + Math.round(offset.x), column, offset.y)
            }

            /// Forget the current drag.
            function cancel() {
                dragging = false
                grabbed = null
            }
        }

        Connections {
            target: root.shapes

            /// The key may be deleted during a drag, or the points hidden, which de-selects them.
            function onSelectionChanged() {
                mouseArea.cancel()
            }
        }

        Shortcut {
            sequence: "Esc"
            enabled: mouseArea.dragging
            onActivated: mouseArea.cancel()
        }

        Repeater {
            id: grid

            readonly property int step: root.findLabelStep(
                24 / Math.max(root.valueHeight, 0.001))
            readonly property int first: Math.ceil(root.bottomValue / step)

            model: root.shownCurves.length > 0 ? Math.floor(root.topValue / step) - first + 1 : 0

            Rectangle {
                id: line

                required property int index
                readonly property int value: (grid.first + index) * grid.step

                x: root.leftMargin
                y: root.toY(value)
                width: plot.width
                height: 1
                color: "#3a3d41"

                Label {
                    anchors.right: parent.left
                    anchors.rightMargin: 6
                    anchors.verticalCenter: parent.verticalCenter
                    text: line.value
                    font.pixelSize: 11
                }
            }
        }

        // It hides what is before the first visible frame and after the last one.
        Item {
            id: plot
            objectName: "plot"
            x: root.leftMargin
            width: root.width - root.leftMargin - root.rightMargin
            height: parent.height
            clip: true

            Repeater {
                model: root.curves.length

                Shape {
                    id: shape

                    required property int index

                    // The path is in frames and values. Its scale does not change its line width.
                    x: -root.view.start * root.frameWidth
                    y: root.topValue * root.valueHeight
                    visible: root.visibleCurves[index]
                    preferredRendererType: Shape.CurveRenderer

                    ShapePath {
                        scale: Qt.size(root.frameWidth, -root.valueHeight)
                        strokeColor: Colors.curves[shape.index]
                        strokeWidth: 2
                        fillColor: "transparent"

                        PathSvg {
                            path: root.curves[shape.index]?.path ?? ""
                        }
                    }
                }
            }
        }

        Rectangle {
            objectName: "curvePlayhead"
            x: root.toX(root.view.frame) - 1
            width: 2
            height: parent.height
            color: "white"
            visible: root.view.contains(root.view.frame)
        }

        // It hides what is dragged out of the graph.
        Item {
            anchors.fill: parent
            clip: true

            Repeater {
                model: root.curves.length

                CurveKeys {
                    required property int index

                    visible: root.visibleCurves[index]
                    active: root.isActive(index)
                    keys: root.curves[index]?.keys ?? []
                    color: Colors.curves[index]
                }
            }

            Repeater {
                model: root.handles.length

                ControlPoint {
                    required property int index
                    readonly property var handle: root.handles[index]
                        ?? { column: 0, key: [0, 0], end: [0, 0] }

                    x: root.toX(handle.key[0])
                    y: root.toY(handle.key[1])
                    tangent: Qt.vector2d(root.toX(handle.end[0]) - x, root.toY(handle.end[1]) - y)
                    color: Colors.curves[handle.column]
                }
            }
        }
    }

    /// One diamond on each key of a curve.
    component CurveKeys: Item {
        id: curveKeys

        required property var keys
        required property bool active
        required property color color

        Repeater {
            // With a number, the diamonds are not created again when the keys change.
            model: curveKeys.keys.length

            Rectangle {
                required property int index
                readonly property var key: curveKeys.keys[index] ?? [0, 0]
                readonly property bool selected: curveKeys.active
                    && key[0] === (root.preview?.key ?? root.selectedFrame)

                x: root.toX(key[0]) - width / 2
                y: root.toY(key[1]) - height / 2
                width: selected ? 11 : 9
                height: width
                rotation: 45
                antialiasing: true
                color: selected ? "white" : curveKeys.color
                border.color: "#16181a"
                visible: root.view.contains(key[0])
            }
        }
    }
}
