import QtQuick
import QtQuick.Controls

/**
 * Button of a bar, blue when it is highlighted. Its tooltip shows its shortcut, if any.
 */

ToolButton {
    id: root

    required property string description
    property string shortcut
    readonly property color textColor: highlighted ? Colors.brightText : Colors.text

    focusPolicy: Qt.ClickFocus  // Takes the keyboard back from the text boxes.
    implicitHeight: 28
    icon.width: 18
    icon.height: 18
    icon.color: textColor
    opacity: enabled ? 1 : 0.4
    palette.buttonText: textColor
    leftPadding: text ? 10 : 6
    rightPadding: leftPadding

    background: Rectangle {
        implicitWidth: 30
        radius: 4
        color: {
            if (root.highlighted)
                return Colors.active
            if (root.down)
                return "#2a2c2f"
            if (root.hovered)
                return "#55585c"
            return root.flat ? "transparent" : "#45484c"
        }
    }

    ToolTip.text: shortcut ? `${description} (${shortcut})` : description
    ToolTip.visible: hovered
    ToolTip.delay: 500

    Shortcut {
        sequence: root.shortcut
        enabled: root.enabled
        onActivated: root.clicked()
    }
}
