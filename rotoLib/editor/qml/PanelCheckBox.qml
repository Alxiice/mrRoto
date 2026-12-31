import QtQuick
import QtQuick.Controls

/**
 * Checkbox that is easy to see on the dark panels. A click leaves the keyboard to the shortcuts.
 */

CheckBox {
    id: root

    focusPolicy: Qt.NoFocus
    spacing: 8

    indicator: Rectangle {
        x: root.leftPadding
        y: (root.height - height) / 2
        implicitWidth: 16
        implicitHeight: 16
        radius: 3
        color: root.checked ? Colors.active : "transparent"
        border.color: root.checked ? Colors.active : "#8a8d91"

        Label {
            anchors.centerIn: parent
            text: "✓"
            color: Colors.brightText
            visible: root.checked
        }
    }
}
