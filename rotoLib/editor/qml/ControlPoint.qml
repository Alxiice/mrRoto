import QtQuick

/**
 * End of a control point or of the handle of a key, with the line that goes to it from the origin.
 */

Item {
    id: root

    required property vector2d tangent  // Position of the end, in pixels of the screen.
    required property color color
    property bool highlighted: false

    visible: tangent.length() > 0
    rotation: Math.atan2(tangent.y, tangent.x) * 180 / Math.PI

    Rectangle {
        id: line
        y: -height / 2
        width: root.tangent.length()
        height: 1.25
        antialiasing: true
        color: root.color
    }

    Rectangle {
        anchors.verticalCenter: line.verticalCenter
        x: line.width - width / 2
        width: root.highlighted ? 13 : 9
        height: width
        radius: width / 2
        antialiasing: true
        color: "white"
        border.color: "#16181a"
    }
}
