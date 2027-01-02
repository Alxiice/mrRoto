import QtQuick
import QtQuick.Controls

/**
 * Slider of a bar. A blue line goes from its center, or another origin, to the value.
 */

Slider {
    id: root

    property real origin: 0.5  // Position from 0 to 1.

    focusPolicy: Qt.ClickFocus  // Takes the keyboard back from the text boxes.
    implicitWidth: 140
    implicitHeight: 28

    background: Rectangle {
        x: root.leftPadding
        y: (root.height - height) / 2
        width: root.availableWidth
        height: 4
        radius: 2
        color: palette.base

        Rectangle {
            readonly property real start: root.origin * parent.width
            readonly property real end: root.visualPosition * parent.width

            x: Math.min(start, end)
            width: Math.abs(end - start)
            height: parent.height
            color: palette.highlight
        }
    }

    handle: Rectangle {
        x: root.leftPadding + root.visualPosition * (root.availableWidth - width)
        y: (root.height - height) / 2
        width: 12
        height: 12
        radius: 6
        color: root.pressed || root.hovered ? Colors.brightText : Colors.text
    }
}
