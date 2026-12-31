import QtQuick
import QtQuick.Controls

/**
 * Row of the shape list: a checkbox, then the operation, the name and the frames of the shape.
 */

Rectangle {
    id: root

    required property var shape
    property bool selected: false

    signal clicked()
    signal toggled(bool checked)

    implicitHeight: 32
    color: selected ? "#2a4a6b" : "transparent"

    TapHandler {
        onPressedChanged: {
            if (pressed) {
                root.forceActiveFocus()  // Takes the keyboard back from the text boxes.
                root.clicked()
            }
        }
    }

    PanelCheckBox {
        id: checkBox
        objectName: "checkBox"
        checked: root.shape.enabled
        anchors.verticalCenter: parent.verticalCenter
        x: 4
        onToggled: root.toggled(checked)
        ToolTip.text: "Use it in the mask"
        ToolTip.visible: hovered
        ToolTip.delay: 500
    }

    Rectangle {
        id: badge
        anchors.verticalCenter: parent.verticalCenter
        anchors.left: checkBox.right
        width: 18
        height: 18
        radius: 3
        color: Colors.shapeColor(root.shape.operation)

        Label {
            anchors.centerIn: parent
            text: root.shape.operation === "add" ? "+" : "-"
            color: "#16181a"
            font.bold: true
        }
    }

    Label {
        anchors.verticalCenter: parent.verticalCenter
        anchors.left: badge.right
        anchors.right: frames.left
        anchors.margins: 8
        text: root.shape.name
        textFormat: Text.PlainText
        elide: Text.ElideRight
        opacity: root.shape.enabled ? 1 : 0.5
    }

    Label {
        id: frames
        anchors.verticalCenter: parent.verticalCenter
        anchors.right: parent.right
        anchors.rightMargin: 10
        text: root.shape.allFrames ? "" : `${root.shape.firstFrame}-${root.shape.lastFrame}`
        opacity: 0.7
    }
}
