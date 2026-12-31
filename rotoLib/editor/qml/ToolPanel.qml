pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls

/**
 * Column of buttons, on the left of the image. One tool is always active.
 */

Pane {
    id: root

    property string tool: "Select"
    property bool historyVisible: false
    required property bool fullScreen

    signal fullScreenToggled()

    focusPolicy: Qt.ClickFocus  // Takes the keyboard back from the text boxes.
    padding: 6
    background: Rectangle {
        color: palette.window
    }

    Column {
        spacing: 4

        Repeater {
            model: [
                { tool: "Select", shortcut: "Q", description: "Move the shapes and their points" },
                { tool: "Bezier", shortcut: "B", description: "Draw a shape point by point" },
                { tool: "Rectangle", shortcut: "R", description: "Draw a rectangle" },
                { tool: "Ellipse", shortcut: "E", description: "Draw an ellipse" }
            ]

            BarButton {
                required property var modelData

                icon.source: `icons/${modelData.tool.toLowerCase()}.svg`
                description: modelData.description
                shortcut: modelData.shortcut
                highlighted: root.tool === modelData.tool
                onClicked: root.tool = modelData.tool
            }
        }

        Rectangle {
            width: parent.width
            height: 1
            color: "#55585c"
        }

        BarButton {
            objectName: "historyButton"
            icon.source: "icons/history.svg"
            description: "History of the changes"
            highlighted: root.historyVisible
            onClicked: root.historyVisible = !root.historyVisible
        }

        BarButton {
            icon.source: "icons/fullScreen.svg"
            description: "Full screen"
            shortcut: "F11"
            highlighted: root.fullScreen
            onClicked: root.fullScreenToggled()
        }
    }
}
