import QtQuick
import QtQuick.Controls

/**
 * Text box for a number. Enter rounds and applies it. Leaving the box shows
 * the current value again.
 */

TextField {
    id: root

    required property real value
    property int decimals: 0

    signal entered(real value)

    text: value.toFixed(decimals)
    horizontalAlignment: Text.AlignHCenter
    background: Rectangle {
        implicitHeight: 28
        radius: 4
        color: palette.base
        border.color: root.activeFocus ? palette.highlight : "transparent"
    }
    validator: RegularExpressionValidator {
        regularExpression: /-?\d+([.,]\d+)?/
    }
    // Losing the focus also gives the keyboard back to the shortcuts.
    onAccepted: {
        entered(Number(Number(text.replace(",", ".")).toFixed(decimals)))
        focus = false
    }
    Keys.onEscapePressed: focus = false
    onActiveFocusChanged: {
        if (activeFocus)
            Qt.callLater(selectAll)  // The click that gives the focus would undo the selection.
        else
            text = Qt.binding(() => value.toFixed(decimals))
    }
}
