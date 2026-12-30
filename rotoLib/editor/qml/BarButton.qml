import QtQuick
import QtQuick.Controls

/**
 * Button of a bar, with a shortcut that its tooltip shows.
 */

ToolButton {
    id: root

    required property string description
    required property string shortcut

    focusPolicy: Qt.NoFocus
    icon.width: 18
    icon.height: 18
    icon.color: palette.buttonText

    ToolTip.text: `${description} (${shortcut})`
    ToolTip.visible: hovered
    ToolTip.delay: 500

    Shortcut {
        sequence: root.shortcut
        onActivated: root.clicked()
    }
}
