pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Shapes

/**
 * Curves of the selected points, below the numbers of the frames. The values fit the height.
 */

FrameRuler {
    id: root

    /// See describeCurves.
    required property var curves
    /// Whether each curve is visible.
    required property var visibleCurves

    readonly property var shownCurves: curves.filter((_, index) => visibleCurves[index])
    readonly property real lowest: Math.min(...shownCurves.map(curve => curve.lowest))
    readonly property real highest: Math.max(...shownCurves.map(curve => curve.highest))
    /// Empty part above and below the curves. A curve that does not move stays in the middle.
    readonly property real padding: Math.max((highest - lowest) * 0.15, 4)
    readonly property real topValue: highest + padding
    readonly property real bottomValue: lowest - padding
    readonly property real valueHeight: plot.height / (topValue - bottomValue)

    leftMargin: 46

    /// Return the position of a value in the graph.
    function toY(value) {
        return (topValue - value) * valueHeight
    }

    Rectangle {
        anchors.fill: parent
        anchors.topMargin: root.rulerHeight
        color: palette.base

        MouseArea {
            anchors.fill: parent
            onPressed: forceActiveFocus()  // Takes the keyboard back from the text boxes.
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

                x: root.toX(key[0]) - width / 2
                y: root.toY(key[1]) - height / 2
                width: 9
                height: 9
                rotation: 45
                antialiasing: true
                color: curveKeys.color
                border.color: "#16181a"
                visible: root.view.contains(key[0])
            }
        }
    }
}
