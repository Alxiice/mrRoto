pragma ComponentBehavior: Bound

import QtQuick

/**
 * Points of a shape, drawn over the image. The selected ones are white, with their control points.
 * They have the same size at any zoom.
 */

Item {
    id: root

    /// Rows of x, y, then the two tangents, which are relative to the point.
    required property var points
    required property var selectedPoints
    required property color color
    required property real zoom

    Repeater {
        model: root.points.length

        Item {
            id: shapePoint

            required property int index
            readonly property var row: root.points[index] ?? [0, 0]
            readonly property bool selected: root.selectedPoints.includes(index)

            x: row[0]
            y: row[1]
            scale: 1 / root.zoom

            Repeater {
                model: shapePoint.selected && shapePoint.row.length > 2 ? [2, 4] : []

                ControlPoint {
                    required property int modelData

                    tangent: Qt.vector2d(shapePoint.row[modelData], shapePoint.row[modelData + 1])
                }
            }

            Rectangle {
                anchors.centerIn: parent
                width: 9
                height: 9
                color: shapePoint.selected ? "white" : root.color
                border.color: "#16181a"
            }
        }
    }

    component ControlPoint: Item {
        required property vector2d tangent

        visible: tangent.length() > 0
        rotation: Math.atan2(tangent.y, tangent.x) * 180 / Math.PI

        Rectangle {
            id: line
            y: -height / 2
            width: parent.tangent.length() * root.zoom
            height: 1.25
            antialiasing: true
            color: root.color
        }

        Rectangle {
            anchors.verticalCenter: line.verticalCenter
            x: line.width - width / 2
            width: 9
            height: 9
            radius: 4.5
            antialiasing: true
            color: "white"
            border.color: "#16181a"
        }
    }
}
