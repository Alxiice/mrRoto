pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Shapes

/**
 * Curves of the selected points, below the numbers of the frames. The values fit the height.
 * Drag a key to change its frame and its value. Double-click a curve to add a key.
 */

FrameRuler {
    id: root

    required property var shapes
    /// Whether each curve is visible.
    required property var visibleCurves

    /// Key that the user has clicked, or null. It belongs to all the curves.
    readonly property var selectedKey: shapes.keys.find(key => key.frame === selectedFrame) ?? null
    property var selectedFrame: null
    /// The shape while a key is dragged, or null. See previewKeyMove.
    readonly property var preview: mouseArea.preview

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

    /// Add a key at this frame, if there is none, and select it.
    function addKey(frame) {
        if (!shapes.keys.some(key => key.frame === frame))
            shapes.toggleKey(frame)
        selectedFrame = frame
    }

    /// Return the closest visible key under the mouse, as its frame and its curve, or null.
    function findKey(x, y) {
        let found = null
        let smallest = 8
        curves.forEach((curve, column) => {
            for (const [frame, value] of visibleCurves[column] ? curve.keys : []) {
                const distance = Math.hypot(toX(frame) - x, toY(value) - y)
                // When two keys are at the same place, the last one is on top.
                if (distance <= smallest && view.contains(frame)) {
                    smallest = distance
                    found = { frame: frame, column: column }
                }
            }
        })
        return found
    }

    /// Return true if one of the visible curves passes near this position.
    function isOnCurve(x, y) {
        // Where a curve is steep, it can be far above the mouse, but close beside it.
        const positions = [-6, -3, 0, 3, 6].map(offset =>
            shapes.getAveragePositionAt(toFrame(x + offset)))
        return visibleCurves.some((visible, column) => {
            const heights = positions.map(position => toY(position[column]))
            return visible && y >= Math.min(...heights) - 8 && y <= Math.max(...heights) + 8
        })
    }

    Rectangle {
        anchors.fill: parent
        anchors.topMargin: root.rulerHeight
        color: palette.base

        MouseArea {
            id: mouseArea

            /// Key under the mouse when the button went down, or null. See findKey.
            property var grabbed: null
            /// True when the mouse has moved far enough from there.
            property bool dragging: false
            property point start
            /// Distance from there, in frames and in values. It is not a binding, as a change of
            /// the shape, like an undo, also changes the scale. The key may then no longer exist.
            property point offset
            readonly property var preview: dragging
                ? root.shapes.previewKeyMove(grabbed.frame, grabbed.frame + offset.x,
                                             grabbed.column, offset.y, root.view.frame)
                : null

            anchors.fill: parent
            onPressed: mouse => {
                forceActiveFocus()  // Takes the keyboard back from the text boxes.
                start = Qt.point(mouse.x, mouse.y)
                grabbed = root.findKey(mouse.x, mouse.y)
                root.selectedFrame = grabbed?.frame ?? null
            }
            onPositionChanged: mouse => {
                offset = Qt.point(Math.round((mouse.x - start.x) / root.frameWidth),
                                  (start.y - mouse.y) / root.valueHeight)
                // A click that shakes a little must not move the key.
                if (grabbed && Math.hypot(mouse.x - start.x, mouse.y - start.y) >= 3)
                    dragging = true
            }
            onReleased: {
                if (dragging)
                    root.selectedFrame = root.shapes.moveKey(
                        grabbed.frame, grabbed.frame + offset.x, grabbed.column, offset.y)
                cancel()
            }
            onCanceled: cancel()
            onDoubleClicked: mouse => {
                const frame = Math.round(root.toFrame(mouse.x))
                if (!grabbed && root.view.contains(frame) && root.isOnCurve(mouse.x, mouse.y))
                    root.addKey(frame)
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

        // It hides a key that is dragged out of the graph.
        Item {
            anchors.fill: parent
            clip: true

            Repeater {
                model: root.curves.length

                CurveKeys {
                    required property int index

                    visible: root.visibleCurves[index]
                    keys: root.curves[index]?.keys ?? []
                    color: Colors.curves[index]
                }
            }
        }
    }

    /// One diamond on each key of a curve.
    component CurveKeys: Item {
        id: curveKeys

        required property var keys
        required property color color

        Repeater {
            // With a number, the diamonds are not created again when the keys change.
            model: curveKeys.keys.length

            Rectangle {
                required property int index
                readonly property var key: curveKeys.keys[index] ?? [0, 0]
                readonly property bool selected:
                    key[0] === (root.preview?.key ?? root.selectedFrame)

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
