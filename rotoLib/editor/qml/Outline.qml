import QtQuick
import QtQuick.Shapes

/**
 * Outline of a shape, drawn over the image. Its line is as thin at any zoom.
 */

Shape {
    id: root

    required property string path
    required property color lineColor
    required property real zoom
    property bool selected: false
    property bool dashed: false

    preferredRendererType: Shape.CurveRenderer  // Curves stay smooth when they are enlarged.

    ShapePath {
        strokeColor: root.lineColor
        strokeStyle: root.dashed ? ShapePath.DashLine : ShapePath.SolidLine
        strokeWidth: (root.selected ? 2.5 : 1.25) / root.zoom
        fillColor: "transparent"

        PathSvg {
            path: root.path
        }
    }
}
