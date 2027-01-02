pragma ComponentBehavior: Bound

import QtQuick

/**
 * Points of a shape, drawn over the image. The selected ones are white, with their control points.
 * They have the same size at any zoom.
 */

Item {
    id: root

    /// Rows of x, y, then the two tangents, which are relative to the point. Those of a B-spline
    /// have no tangents.
    required property var points
    required property var selectedPoints
    required property color color
    required property real zoom
    /// The point or the control point to draw larger, or nothing. See findControlPoint.
    property var highlighted: []
    property bool closed: true  // False while the shape is drawn.

    // The outline of a B-spline does not go through its points, so straight lines join them.
    Outline {
        objectName: "pointLines"
        path: root.points[0]?.length === 2
            ? "M" + root.points.map(row => row.join(" ")).join("L") + (root.closed ? "Z" : "") : ""
        lineColor: root.color
        dashed: true
        zoom: root.zoom
    }

    Repeater {
        model: root.points.length

        Item {
            id: shapePoint

            required property int index
            readonly property var row: root.points[index] ?? [0, 0]
            readonly property bool selected: root.selectedPoints.includes(index)
            readonly property bool highlighted: root.highlighted[0] === index

            x: row[0]
            y: row[1]
            scale: 1 / root.zoom

            Repeater {
                model: shapePoint.selected && shapePoint.row.length > 2 ? [2, 4] : []

                ControlPoint {
                    required property int modelData

                    tangent: Qt.vector2d(shapePoint.row[modelData], shapePoint.row[modelData + 1])
                        .times(root.zoom)
                    color: root.color
                    highlighted: shapePoint.highlighted && root.highlighted[1] === modelData
                }
            }

            Rectangle {
                readonly property bool highlighted: shapePoint.highlighted
                    && root.highlighted[1] === 0

                objectName: "shapePoint"
                anchors.centerIn: parent
                width: highlighted ? 13 : 9
                height: width
                color: shapePoint.selected ? "white" : root.color
                border.color: "#16181a"
            }
        }
    }
}
